#!/usr/bin/env python3
"""Fix cosmos route: force HTTP/1.1 in httpx to avoid ReadError with relay."""
import paramiko, io, time, json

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

# ── Read cosmos.py from Pi ────────────────────────────────────────────────────
print("[1] Reading cosmos.py...")
with sftp.open("/opt/nis-protocol/routes/cosmos.py", "r") as f:
    content = f.read().decode(errors="replace")
print(f"  {len(content)} chars")

# ── Apply fix: force HTTP/1.1 ─────────────────────────────────────────────────
fixed = content.replace(
    "async with httpx.AsyncClient(timeout=60.0) as client:",
    "async with httpx.AsyncClient(timeout=60.0, http2=False) as client:"
)

changed = fixed != content
print(f"  http2=False fix applied: {changed}")

if not changed:
    # The line already has http2=False or different format — check
    print("  Current httpx lines:")
    for i, line in enumerate(content.split("\n")):
        if "AsyncClient" in line:
            print(f"    {i}: {line.strip()}")

# ── Push fixed cosmos.py ──────────────────────────────────────────────────────
print("[2] Pushing cosmos.py...")
sftp.putfo(io.BytesIO(fixed.encode()), "/opt/nis-protocol/routes/cosmos.py")
print("  pushed")

# ── Restart NIS ───────────────────────────────────────────────────────────────
print("[3] Restarting NIS...")
sudo("systemctl restart nis-protocol")
time.sleep(10)
print(f"  status: {run('systemctl is-active nis-protocol')}")

# ── Test Cosmos 3 times to confirm consistent H100 ────────────────────────────
print("[4] Testing Cosmos (3 calls)...")
for i in range(3):
    test_script = """
import urllib.request, json
data = json.dumps({"task": "Robot arm ready. Suggest one specific movement."}).encode()
req = urllib.request.Request("http://localhost:8000/cosmos/reason", data=data,
                             headers={"Content-Type": "application/json"})
r = urllib.request.urlopen(req, timeout=25)
d = json.loads(r.read())
print(d.get("source","?"), "|", str(d.get("scene_description",""))[:80])
"""
    sftp.putfo(io.BytesIO(test_script.encode()), "/tmp/test_c.py")
    out = run("/opt/neurolinux/venv/bin/python3 /tmp/test_c.py 2>&1", timeout=30)
    print(f"  [{i+1}] {out}")
    time.sleep(2)

# ── Check NIS logs for H100 calls ────────────────────────────────────────────
print("[5] NIS cosmos logs:")
print(run("journalctl -u nis-protocol -n 20 --no-pager 2>/dev/null | grep -i 'h100\\|cosmos\\|reason\\|proxy\\|ReadError\\|httpx' | tail -10"))

sftp.close()
c.close()
print("\nDone")
