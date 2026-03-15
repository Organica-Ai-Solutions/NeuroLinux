import paramiko, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)

def run(cmd, timeout=30):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    out.channel.recv_exit_status()
    return (out.read().decode().strip() + '\n' + err.read().decode().strip()).strip()

print("=" * 60)
print("NEUROLINUX FIX SCRIPT 2")
print("=" * 60)

# ── 1. Check camera_cosmos_pipeline endpoints ──
print("\n── CAMERA PIPELINE ENDPOINTS ──")
print(run('curl -s http://localhost:8009/ 2>/dev/null || echo no root'))
print(run('curl -s http://localhost:8009/health 2>/dev/null || echo fail'))
print(run('curl -s http://localhost:8009/snapshot 2>/dev/null | head -c 50 || echo fail'))
print(run('curl -s http://localhost:8009/snapshot.json 2>/dev/null | head -c 200 || echo fail'))
print("endpoints in pipeline:", run('grep -E "^@app\." /opt/neurolinux/camera_cosmos_pipeline.py | head -20'))

# ── 2. Restart camera service (it had a timeout) ──
print("\n── RESTARTING CAMERA SERVICE ──")
print(run('sudo systemctl restart neurolinux-camera 2>&1'))
time.sleep(5)
print("status:", run('systemctl is-active neurolinux-camera'))
print("port:", run('ss -tlnp | grep 8009'))
print("snapshot:", run('curl -s --max-time 5 http://localhost:8009/snapshot | wc -c'))

# ── 3. Fix sys.path for xarm_hid ──
print("\n── XARM HID SYS PATH FIX ──")
# Check if drivers dir is in PYTHONPATH
print("current PYTHONPATH:", run('systemctl show neurolinux-agent --property=Environment | grep PYTHON'))
# The agent already has sys.path.insert(0, "/opt/neurolinux/drivers") in neurolinux_agent.py
# But the venv python doesn't have it — test directly
print("xarm_hid import:", run('PYTHONPATH=/opt/neurolinux/drivers /opt/neurolinux/venv/bin/python3 -c "import xarm_hid; print(\'ok\')" 2>&1'))
print("hiwonder import:", run('PYTHONPATH=/opt/neurolinux/drivers /opt/neurolinux/venv/bin/python3 -c "import hiwonder_xarm; print(\'ok\')" 2>&1'))

# ── 4. Verify redis python package ──
print("\n── REDIS PYTHON PACKAGE ──")
print(run('/opt/neurolinux/venv/bin/pip install redis -q 2>&1 | tail -3'))
print(run('/opt/neurolinux/venv/bin/python3 -c "import redis; r=redis.Redis(); print(r.ping())" 2>&1'))

# ── 5. Verify python-can ──
print("\n── PYTHON-CAN ──")
print(run('/opt/neurolinux/venv/bin/pip install python-can -q 2>&1 | tail -3'))
print(run('/opt/neurolinux/venv/bin/python3 -c "import can; print(can.__version__)" 2>&1'))

# ── 6. Setup vcan for CAN bus testing ──
print("\n── VCAN SETUP ──")
print(run('sudo modprobe vcan 2>&1'))
print(run('sudo ip link add dev vcan0 type vcan 2>/dev/null || echo already exists'))
print(run('sudo ip link set up vcan0 2>&1'))
print(run('ip link show vcan0 2>/dev/null || echo failed'))

# ── 7. Check what camera_cosmos_pipeline.py actually serves ──
print("\n── CAMERA PIPELINE FULL ROUTES ──")
print(run('grep -E "@app\.(get|post|put)" /opt/neurolinux/camera_cosmos_pipeline.py'))

ssh.close()
print("\nDone.")
