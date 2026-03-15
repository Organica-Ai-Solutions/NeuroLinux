import paramiko, json, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)

def run(cmd):
    _, out, err = ssh.exec_command(cmd)
    return out.read().decode().strip() + err.read().decode().strip()

def get(path):
    _, out, _ = ssh.exec_command(f'curl -s http://localhost:8085{path}')
    return out.read().decode().strip()

print("=" * 60)
print("NEUROLINUX FULL DIAGNOSTIC")
print("=" * 60)

print("\n── SERVICES ──")
svcs = ['neurolinux-agent','neurolinux-camera','neurolinux-core','redis-server','docker','ollama','can0']
for s in svcs:
    status = run(f'systemctl is-active {s} 2>/dev/null || echo inactive')
    print(f"  {s:30s} {status}")

print("\n── CAMERA ──")
print("  port 8009:", run('curl -s --max-time 2 http://localhost:8009/health || echo FAIL'))
print("  snapshot:  ", run('curl -s --max-time 3 http://localhost:8009/snapshot | wc -c'), "bytes")
print("  /dev/video:", run('ls /dev/video* 2>/dev/null || echo none'))
print("  libcamera: ", run('rpicam-hello --list-cameras 2>&1 | head -3'))

print("\n── CAN BUS ──")
print("  interfaces:", run('ip link show type can 2>/dev/null || echo none'))
print("  can0 state:", run('ip link show can0 2>/dev/null || echo not found'))
print("  candump:   ", run('which candump 2>/dev/null || echo not installed'))
print("  slcan:     ", run('which slcand 2>/dev/null || echo not installed'))

print("\n── REDIS ──")
print("  installed: ", run('which redis-server 2>/dev/null || echo not installed'))
print("  running:   ", run('redis-cli ping 2>/dev/null || echo FAIL'))
print("  port 6379: ", run('ss -tlnp | grep 6379 || echo not listening'))

print("\n── NIS PROTOCOL ──")
print("  reachable: ", run('curl -s --max-time 3 http://192.168.1.160:8000/health | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get(\'status\'), d.get(\'version\'))" 2>/dev/null || echo FAIL'))
print("  env var:   ", run('grep NIS /etc/neurolinux/config.env 2>/dev/null || systemctl show neurolinux-agent --property=Environment | grep NIS || echo not set'))

print("\n── DOCKER ──")
print("  installed: ", run('which docker 2>/dev/null || echo not installed'))
print("  service:   ", run('systemctl status docker 2>&1 | head -3'))

print("\n── OLLAMA / AI CHAT ──")
print("  installed: ", run('which ollama 2>/dev/null || echo not installed'))
print("  running:   ", run('curl -s --max-time 2 http://localhost:11434/api/tags | python3 -c "import sys,json; d=json.load(sys.stdin); print([m[\'name\'] for m in d.get(\'models\',[])])" 2>/dev/null || echo FAIL'))
print("  agent chat:", get('/agent/chat') or 'no GET (POST only)')

print("\n── AGENT CHAT TEST ──")
_, out, _ = ssh.exec_command("curl -s -X POST http://localhost:8085/agent/chat -H 'Content-Type: application/json' -d '{\"message\":\"hello\"}'")
r = out.read().decode().strip()
try:
    d = json.loads(r)
    print(f"  response: {d.get('response','')[:100]}")
    print(f"  action:   {d.get('action','')}")
    print(f"  source:   {d.get('source','')}")
except:
    print(f"  raw: {r[:200]}")

print("\n── XARM ──")
print("  hidraw:    ", run('ls /dev/hidraw* 2>/dev/null || echo none'))
print("  xarm_hid:  ", run('/opt/neurolinux/venv/bin/python3 -c "import xarm_hid; print(\'ok\')" 2>/dev/null || echo not found'))

print("\n── PYTHON IMPORTS ──")
imports = ['httpx','fastapi','uvicorn','picamera2','redis','can']
for imp in imports:
    r = run(f'/opt/neurolinux/venv/bin/python3 -c "import {imp}; print(\'ok\')" 2>/dev/null || echo MISSING')
    print(f"  {imp:20s} {r}")

print("\n── AGENTIC MODULES ──")
mods = ['agentic_can_controller','agentic_control','nis_integration','cosmos_cookoff']
for m in mods:
    r = run(f'cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 -c "import {m}; print(\'ok\')" 2>/dev/null || echo MISSING/ERROR')
    print(f"  {m:30s} {r}")

print("\n── AGENT SKILLS ──")
print(run('ls /opt/neurolinux/skills/ 2>/dev/null || echo empty'))

print("\n── SYSTEMD UNIT FILES ──")
for svc in ['neurolinux-agent','neurolinux-camera','neurolinux-core']:
    f = run(f'cat /etc/systemd/system/{svc}.service 2>/dev/null | head -10 || echo not found')
    print(f"  [{svc}]")
    print(f"  {f[:200]}")

ssh.close()
print("\nDiagnostic complete.")
