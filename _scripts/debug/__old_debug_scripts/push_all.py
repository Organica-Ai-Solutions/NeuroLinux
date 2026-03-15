"""
Push everything to the live Pi:
- New neurolinux_agent.py (OpenClaw-style gateway)
- New dashboard HTML (WebSocket + skill browser)
- SKILL.md files for all skills
- Fix MOTD
"""
import paramiko, time, pathlib, os

PI_IP = "192.168.1.163"
LOCAL_OVERLAY = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

def ensure_dir(remote_path):
    parts = remote_path.split('/')
    cur = ''
    for p in parts:
        if not p: continue
        cur += '/' + p
        try: sftp.stat(cur)
        except: 
            try: sftp.mkdir(cur)
            except: pass

def push_file(local_path, remote_path):
    ensure_dir('/'.join(remote_path.split('/')[:-1]))
    sftp.put(str(local_path), remote_path)
    print(f"  OK: {remote_path.split('/')[-1]}")

# ── Create skill directories on Pi ────────────────────────────────────────
print("Creating skill directories...")
for skill in ['xarm-control', 'camera-cosmos', 'nis-protocol', 'system-monitor', 'docker-sandbox']:
    run(f'mkdir -p /opt/neurolinux/skills/{skill}')
run('mkdir -p /opt/neurolinux/static /opt/neurolinux/sessions')
print("  Created: skills/, static/, sessions/")

# ── Push files ────────────────────────────────────────────────────────────
files = [
    # Agent (main gateway)
    (LOCAL_OVERLAY + r"\neurolinux_agent.py", "/opt/neurolinux/neurolinux_agent.py"),
    # Dashboard UI
    (LOCAL_OVERLAY + r"\static\index.html", "/opt/neurolinux/static/index.html"),
    # Skills
    (LOCAL_OVERLAY + r"\skills\xarm-control\SKILL.md", "/opt/neurolinux/skills/xarm-control/SKILL.md"),
    (LOCAL_OVERLAY + r"\skills\camera-cosmos\SKILL.md", "/opt/neurolinux/skills/camera-cosmos/SKILL.md"),
    (LOCAL_OVERLAY + r"\skills\nis-protocol\SKILL.md", "/opt/neurolinux/skills/nis-protocol/SKILL.md"),
    (LOCAL_OVERLAY + r"\skills\system-monitor\SKILL.md", "/opt/neurolinux/skills/system-monitor/SKILL.md"),
    (LOCAL_OVERLAY + r"\skills\docker-sandbox\SKILL.md", "/opt/neurolinux/skills/docker-sandbox/SKILL.md"),
]

print("\nPushing files...")
for local, remote in files:
    local_p = pathlib.Path(local)
    if local_p.exists():
        push_file(local_p, remote)
    else:
        print(f"  SKIP (not found): {local}")

sftp.close()

# ── Compile check ─────────────────────────────────────────────────────────
print("\nCompile check...")
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK')
print("  Result:", r[:100])

if 'COMPILE_OK' not in r:
    print("COMPILE FAILED:", r[:400])
    ssh.close()
    exit(1)

# ── Install missing Python deps ───────────────────────────────────────────
print("\nChecking Python deps...")
for pkg in ['fastapi', 'uvicorn', 'httpx', 'websockets']:
    pkg_name = pkg.split('[')[0]
    r = run(f'/opt/neurolinux/venv/bin/python3 -c "import {pkg_name}" 2>&1 && echo OK')
    if 'OK' not in r:
        print(f"  Installing {pkg}...")
        run(f'/opt/neurolinux/venv/bin/pip install {pkg} -q 2>&1 | tail -1')

# ── Restart neurolinux-agent ──────────────────────────────────────────────
print("\nRestarting neurolinux-agent...")
run('sudo systemctl restart neurolinux-agent')
time.sleep(5)
status = run('systemctl is-active neurolinux-agent')
print("  Status:", status)

if status != 'active':
    print("  Getting logs...")
    logs = run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat 2>/dev/null')
    print(logs[:600])

# ── Test endpoints ────────────────────────────────────────────────────────
print("\nTesting endpoints...")
tests = [
    ('curl -s --max-time 6 http://127.0.0.1:8085/health', 'Health'),
    ('curl -s --max-time 6 http://127.0.0.1:8085/skills', 'Skills'),
    ('curl -s --max-time 6 http://127.0.0.1:8085/sessions', 'Sessions'),
    ("curl -s --max-time 8 -X POST http://127.0.0.1:8085/agent/chat -H 'Content-Type: application/json' -d '{\"message\":\"system status\"}'", 'Chat'),
]
for cmd, label in tests:
    r = run(cmd, timeout=15)
    if r:
        import json
        try:
            d = json.loads(r)
            if label == 'Health':
                print(f"  {label}: v{d.get('version')} skills={d.get('skills_loaded')} ws={d.get('ws_clients')} docker={d.get('docker')}")
            elif label == 'Skills':
                print(f"  {label}: {d.get('count')} skills: {[s['name'] for s in d.get('skills',[])]}")
            elif label == 'Sessions':
                print(f"  {label}: {len(d.get('sessions',[]))} sessions")
            elif label == 'Chat':
                print(f"  {label}: action={d.get('action')} skill={d.get('skill')}")
                print(f"    response: {d.get('response','')[:100]}")
        except:
            print(f"  {label}: {r[:100]}")
    else:
        print(f"  {label}: NO RESPONSE")

# ── Fix MOTD on live Pi ───────────────────────────────────────────────────
print("\nUpdating MOTD...")
motd = """
NeuroLinux Pi 5 -- Edge AI Runtime v0.7
----------------------------------------
  Agent UI:  http://NeuroLinux.local:8085/
  Dashboard: http://NeuroLinux.local:3000
  Skills:    http://NeuroLinux.local:8085/skills
  Sessions:  http://NeuroLinux.local:8085/sessions
  WS Gateway: ws://NeuroLinux.local:8085/ws
  Core API:  http://NeuroLinux.local:8080/health
  SSH:       pi@NeuroLinux.local (pw: neurolinux)
----------------------------------------
  journalctl -u neurolinux-agent -f   (agent)
  journalctl -u neurolinux-core -f    (core)
  curl localhost:8085/skills           (skills)
  docker ps                            (containers)
"""
run(f'echo "{motd}" | sudo tee /etc/motd > /dev/null')

ssh.close()
print("\nAll done! Access the new Agent Gateway at http://192.168.1.163:8085/")
