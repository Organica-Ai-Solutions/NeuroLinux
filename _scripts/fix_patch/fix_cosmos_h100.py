#!/usr/bin/env python3
"""Debug and fix Cosmos H100 connection from Pi."""
import paramiko, time, json, io

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
PC_IP = "192.168.1.160"
RELAY_PORT = 8101

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()

def run(cmd, timeout=60):
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return (out + "\n" + err).strip() if err else out

def sudo(cmd, timeout=60):
    stdin, stdout, stderr = c.exec_command("sudo -S bash -c " + repr(cmd), timeout=timeout)
    stdin.write(PASS + "\n"); stdin.flush()
    return stdout.read().decode(errors="replace").strip()

# ── Test relay from Pi ────────────────────────────────────────────────────────
print("[1] Testing relay from Pi...")
health = run(f"wget -qO- --timeout=8 http://{PC_IP}:{RELAY_PORT}/health 2>/dev/null || echo FAIL", timeout=12)
print(f"  health: {health[:100]}")

# Test /reason endpoint through relay
print("[2] Testing /reason through relay from Pi...")
test_script = f"""
import urllib.request, json
data = json.dumps({{"query": "what should robot arm do", "max_tokens": 128, "use_think": False}}).encode()
req = urllib.request.Request("http://{PC_IP}:{RELAY_PORT}/reason", data=data, headers={{"Content-Type":"application/json"}})
try:
    r = urllib.request.urlopen(req, timeout=20)
    print("SUCCESS:", r.read().decode()[:200])
except Exception as e:
    print("FAIL:", e)
"""
sftp.putfo(io.BytesIO(test_script.encode()), "/tmp/test_relay.py")
out = run("/opt/neurolinux/venv/bin/python3 /tmp/test_relay.py 2>&1", timeout=25)
print(f"  {out[:300]}")

# ── Check what URL cosmos.py has ─────────────────────────────────────────────
print("[3] Cosmos route H100 URL:")
print(run("grep -n 'H100_REASON_URL' /opt/nis-protocol/routes/cosmos.py | head -5"))

# ── If relay works, the issue is httpx vs urllib in cosmos route ──────────────
# cosmos.py uses httpx — check if it's installed in venv
print("[4] httpx check:")
print(run("/opt/neurolinux/venv/bin/python3 -c 'import httpx; print(httpx.__version__)' 2>&1"))

# ── Write a minimal cosmos reason test directly on Pi ────────────────────────
print("[5] Direct cosmos reason test from Pi venv...")
cosmos_test = f"""
import asyncio, httpx, json

async def test():
    url = "http://{PC_IP}:{RELAY_PORT}"
    body = {{"query": "what should robot arm do", "max_tokens": 128, "use_think": False}}
    try:
        async with httpx.AsyncClient(timeout=20.0) as c:
            r = await c.post(f"{{url}}/reason", json=body)
            print("STATUS:", r.status_code)
            print("BODY:", r.text[:300])
    except Exception as e:
        print("ERROR:", e)

asyncio.run(test())
"""
sftp.putfo(io.BytesIO(cosmos_test.encode()), "/tmp/test_cosmos.py")
out = run("/opt/neurolinux/venv/bin/python3 /tmp/test_cosmos.py 2>&1", timeout=25)
print(f"  {out[:400]}")

# ── If that works, the issue is the env var not being picked up ───────────────
# Force it by writing a wrapper that sets the env var before importing
print("[6] Checking NIS env vars at runtime...")
env_check = """
import os, sys
sys.path.insert(0, '/opt/nis-protocol')
# Load env file
with open('/opt/nis-protocol/.env') as f:
    for line in f:
        line = line.strip()
        if '=' in line and not line.startswith('#'):
            k, v = line.split('=', 1)
            os.environ[k] = v
print("H100_REASON_URL:", os.environ.get("H100_REASON_URL", "NOT SET"))
print("COSMOS_REASON_URL:", os.environ.get("COSMOS_REASON_URL", "NOT SET"))
"""
sftp.putfo(io.BytesIO(env_check.encode()), "/tmp/check_env.py")
out = run("/opt/neurolinux/venv/bin/python3 /tmp/check_env.py 2>&1")
print(f"  {out}")

# ── The fix: patch cosmos.py to load env at call time, not import time ────────
print("[7] Patching cosmos.py to load H100 URL dynamically...")
with open(r"C:\Users\DiegoTorres\Desktop\NIS_Protocol\routes\cosmos.py", "r") as f:
    content = f.read()

# Replace static URL with dynamic lookup
old = f'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")'
if old not in content:
    # Try original
    old = 'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://172.16.1.83:8100")'

new = f'''def _get_h100_url():
    """Get H100 URL dynamically — supports runtime env changes."""
    return os.environ.get("H100_REASON_URL",
           os.environ.get("COSMOS_REASON_URL",
           os.environ.get("COSMOS_H100_URL",
           "http://{PC_IP}:{RELAY_PORT}")))
H100_REASON_URL = _get_h100_url()'''

patched = content.replace(old, new)

# Also patch _h100_reason to use dynamic URL
old2 = 'async with httpx.AsyncClient(timeout=60.0) as c:\n            r = await c.post(f"{H100_REASON_URL}/reason", json=body)'
new2 = 'async with httpx.AsyncClient(timeout=60.0) as c:\n            r = await c.post(f"{_get_h100_url()}/reason", json=body)'
patched = patched.replace(old2, new2)

sftp.putfo(io.BytesIO(patched.encode()), "/opt/nis-protocol/routes/cosmos.py")
print("  cosmos.py patched with dynamic URL lookup")

# ── Restart NIS ───────────────────────────────────────────────────────────────
print("[8] Restarting nis-protocol...")
sudo("systemctl restart nis-protocol")
time.sleep(8)
print(f"  status: {run('systemctl is-active nis-protocol')}")

# ── Final test ────────────────────────────────────────────────────────────────
print("[9] Final Cosmos reason test...")
cosmos_req = json.dumps({"task": "Robot arm in ready position. What action should it perform?"})
out = run(f"wget -qO- --timeout=30 --post-data='{cosmos_req}' --header='Content-Type: application/json' http://localhost:8000/cosmos/reason 2>/dev/null", timeout=35)
print(f"  {out[:400]}")

try:
    d = json.loads(out)
    source = d.get("source", "unknown")
    print(f"\n  source: {source}")
    if "h100" in source.lower():
        print("  H100 COSMOS WORKING!")
        scene = d.get("scene_description", "")[:150]
        plan = d.get("plan", [])[:2]
        print(f"  scene: {scene}")
        print(f"  plan:  {plan}")
    else:
        print(f"  Still fallback — check relay logs")
except Exception as e:
    print(f"  parse error: {e}")

sftp.close()
c.close()
print("\nDone")
