#!/usr/bin/env python3
"""Push updated cosmos.py to Pi with correct H100 relay URL, restart NIS, test."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
PC_IP = "192.168.1.160"
RELAY_PORT = 8101

COSMOS_LOCAL = r"C:\Users\DiegoTorres\Desktop\NIS_Protocol\routes\cosmos.py"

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

# ── Read local cosmos.py and patch H100 URL ───────────────────────────────────
print("[1] Patching cosmos.py with relay URL...")
with open(COSMOS_LOCAL, "r") as f:
    content = f.read()

# Replace the hardcoded H100 URL with the relay
old = 'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://172.16.1.83:8100")'
new = f'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")'
patched = content.replace(old, new)

if old in content:
    print(f"  Patched: {old[:60]}")
    print(f"       -> {new[:60]}")
else:
    print("  WARNING: pattern not found — pushing as-is")

# ── Push patched cosmos.py to Pi ──────────────────────────────────────────────
print("[2] Pushing cosmos.py to Pi...")
import io
sftp.putfo(io.BytesIO(patched.encode()), "/opt/nis-protocol/routes/cosmos.py")
print("  pushed /opt/nis-protocol/routes/cosmos.py")

# ── Also install httpx (needed for H100 proxy call) ───────────────────────────
print("[3] Checking httpx...")
check = run("/opt/neurolinux/venv/bin/python3 -c 'import httpx; print(httpx.__version__)' 2>&1")
if "No module" in check:
    print("  Installing httpx...")
    out = run("/opt/neurolinux/venv/bin/pip install httpx -q 2>&1 | tail -3", timeout=120)
    print(f"  {out}")
else:
    print(f"  httpx: {check}")

# ── Restart NIS ───────────────────────────────────────────────────────────────
print("[4] Restarting nis-protocol...")
sudo("systemctl restart nis-protocol")
time.sleep(8)
print(f"  nis-protocol: {run('systemctl is-active nis-protocol')}")

# ── Test Cosmos reason with H100 ──────────────────────────────────────────────
print("[5] Testing Cosmos reason → H100...")
cosmos_req = '{"task": "Robot arm ready. What movement should it perform to demonstrate capability?"}'
out = run(f"wget -qO- --timeout=30 --post-data='{cosmos_req}' --header='Content-Type: application/json' http://localhost:8000/cosmos/reason 2>/dev/null", timeout=35)
print(f"  {out[:400]}")

import json
try:
    d = json.loads(out)
    source = d.get("source", "unknown")
    scene = d.get("scene_description", "")[:100]
    plan = d.get("plan", [])
    print(f"\n  source: {source}")
    print(f"  scene:  {scene}")
    print(f"  plan:   {plan[:2]}")
    if "h100" in source.lower():
        print("\n  H100 Cosmos reasoning WORKING!")
    else:
        print(f"\n  Still using fallback: {source}")
except Exception as e:
    print(f"  parse error: {e}")

sftp.close()
c.close()
print("\nDone")
