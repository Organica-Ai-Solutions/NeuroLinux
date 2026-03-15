import paramiko, sys, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

# ── Quick diagnostic mode if called with --diag ──────────────────────────────
if '--diag' in sys.argv:
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(PI, username=USER, password=PASS, timeout=10)
    def run(cmd, timeout=15):
        _, out, err = ssh.exec_command(cmd, timeout=timeout)
        out.channel.recv_exit_status()
        return (out.read().decode().strip() + '\n' + err.read().decode().strip()).strip()
    print("=== AGENT JOURNAL ===")
    print(run('journalctl -u neurolinux-agent -n 50 --no-pager 2>/dev/null'))
    print("\n=== PORT 8085 ===")
    print(run('ss -tlnp | grep 8085 || echo NOT LISTENING'))
    print("\n=== AGENT STATUS ===")
    print(run('systemctl status neurolinux-agent --no-pager 2>/dev/null | tail -15'))
    print("\n=== CAMERA JOURNAL ===")
    print(run('journalctl -u neurolinux-camera -n 15 --no-pager 2>/dev/null'))
    print("\n=== CAMERA PORT ===")
    print(run('ss -tlnp | grep 8009 || echo NOT LISTENING'))
    print("\n=== CAMERA SNAPSHOT ===")
    print(run('curl -sv --max-time 5 http://localhost:8009/snapshot 2>&1 | head -20'))
    ssh.close()
    sys.exit(0)

FILES = [
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\static\index.html',
     '/opt/neurolinux/static/index.html'),
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\neurolinux_agent.py',
     '/opt/neurolinux/neurolinux_agent.py'),
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\cosmos_cookoff.py',
     '/opt/neurolinux/cosmos_cookoff.py'),
    (r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\camera_cosmos_pipeline.py',
     '/opt/neurolinux/camera_cosmos_pipeline.py'),
]

def run(ssh, cmd, timeout=60):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    out.channel.recv_exit_status()
    o = out.read().decode().strip()
    e = err.read().decode().strip()
    return (o + ('\n' + e if e else '')).strip()

try:
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(PI, username=USER, password=PASS, timeout=10)
    print(f"Connected to {PI}")

    # ── 1. Deploy files ──────────────────────────────────────────────────────
    sftp = ssh.open_sftp()
    for src, dst in FILES:
        sftp.put(src, dst)
        print(f"  deployed: {dst}")
    sftp.close()

    # ── 2. Install missing Python packages ──────────────────────────────────
    print("\nInstalling Python packages...")
    pkgs = ['redis', 'python-can', 'pyserial']
    for pkg in pkgs:
        r = run(ssh, f'/opt/neurolinux/venv/bin/pip install {pkg} -q 2>&1 | tail -1')
        print(f"  {pkg}: {r}")

    # ── 3. Install can-utils if missing ─────────────────────────────────────
    print("\nChecking can-utils...")
    has_candump = run(ssh, 'which candump 2>/dev/null || echo missing')
    if 'missing' in has_candump:
        print("  installing can-utils...")
        print(run(ssh, 'sudo apt-get install -y can-utils 2>&1 | tail -2'))
    else:
        print(f"  candump already at: {has_candump}")

    # ── 4. Setup vcan0 for CAN bus testing ──────────────────────────────────
    print("\nSetting up vcan0...")
    run(ssh, 'sudo modprobe vcan 2>/dev/null')
    run(ssh, 'sudo ip link add dev vcan0 type vcan 2>/dev/null || true')
    run(ssh, 'sudo ip link set up vcan0 2>/dev/null || true')
    vcan = run(ssh, 'ip link show vcan0 2>/dev/null | head -1 || echo not available')
    print(f"  vcan0: {vcan}")

    # ── 5. Verify redis python package ──────────────────────────────────────
    print("\nVerifying Redis...")
    r = run(ssh, '/opt/neurolinux/venv/bin/python3 -c "import redis; c=redis.Redis(); print(c.ping())" 2>&1')
    print(f"  redis ping: {r}")

    # ── 6. Verify python-can ────────────────────────────────────────────────
    print("\nVerifying python-can...")
    r = run(ssh, '/opt/neurolinux/venv/bin/python3 -c "import can; print(can.__version__)" 2>&1')
    print(f"  python-can: {r}")

    # ── 7. Verify xarm_hid importable ───────────────────────────────────────
    print("\nVerifying xarm_hid...")
    r = run(ssh, 'PYTHONPATH=/opt/neurolinux/drivers /opt/neurolinux/venv/bin/python3 -c "import xarm_hid; print(\'ok\')" 2>&1')
    print(f"  xarm_hid: {r}")

    # ── 8. Restart camera service (was frozen after hardware timeout) ────────
    print("\nRestarting neurolinux-camera (was frozen)...")
    run(ssh, 'sudo systemctl restart neurolinux-camera 2>&1')
    time.sleep(6)
    cam_status = run(ssh, 'systemctl is-active neurolinux-camera')
    print(f"  camera status: {cam_status}")
    snap_size = run(ssh, 'curl -s --max-time 5 http://localhost:8009/snapshot 2>/dev/null | wc -c')
    print(f"  snapshot bytes after restart: {snap_size}")

    # ── 9. Restart neurolinux-agent ──────────────────────────────────────────
    print("\nRestarting neurolinux-agent...")
    run(ssh, 'sudo systemctl restart neurolinux-agent 2>&1')
    time.sleep(5)
    status = run(ssh, 'systemctl is-active neurolinux-agent')
    print(f"  agent status: {status}")

    # ── 9. Health check ─────────────────────────────────────────────────────
    print("\nHealth check...")
    health = run(ssh, 'curl -s --max-time 5 http://localhost:8085/health 2>/dev/null')
    print(f"  /health: {health[:200]}")

    # ── 10. System check ────────────────────────────────────────────────────
    print("\nSystem check...")
    syscheck = run(ssh, 'curl -s --max-time 5 http://localhost:8085/system 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(\'NIS:\', d.get(\'nis_reachable\'), \'| Redis:\', d.get(\'redis\',{}).get(\'available\'), \'| CAN:\', d.get(\'can_bus\',{}).get(\'available\'), \'| Docker:\', d[\'services\'].get(\'docker\',\'?\'))" 2>&1')
    print(f"  {syscheck}")

    # ── 11. Test AI chat ────────────────────────────────────────────────────
    print("\nTesting AI chat...")
    chat = run(ssh, 'curl -s --max-time 10 -X POST http://localhost:8085/agent/chat -H "Content-Type: application/json" -d \'{"message":"hello what can you do"}\' 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get(\'response\',\'\')[:150])" 2>&1')
    print(f"  chat: {chat}")

    # ── 12. Test camera ─────────────────────────────────────────────────────
    print("\nTesting camera...")
    cam = run(ssh, 'curl -s --max-time 5 http://localhost:8009/health 2>/dev/null')
    print(f"  camera /health: {cam[:200]}")
    snap_size = run(ssh, 'curl -s --max-time 5 http://localhost:8009/snapshot 2>/dev/null | wc -c')
    print(f"  snapshot bytes: {snap_size}")

    ssh.close()
    print("\n=== DEPLOY + FIX COMPLETE ===")

except Exception as e:
    print(f"FAILED: {e}")
    sys.exit(1)
