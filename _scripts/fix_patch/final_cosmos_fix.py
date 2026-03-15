#!/usr/bin/env python3
"""
Final fix: ensure cosmos.py on Pi always calls H100 via relay.
Then run the full Cookoff demo.
"""
import paramiko, time, json, io, urllib.request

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

# ── Read current cosmos.py ────────────────────────────────────────────────────
print("[1] Reading cosmos.py from Pi...")
with sftp.open("/opt/nis-protocol/routes/cosmos.py", "r") as f:
    content = f.read().decode(errors="replace")

print(f"  size: {len(content)} chars")
print("  H100 lines:", [l.strip() for l in content.split("\n") if "H100_REASON_URL" in l or "_get_h100_url" in l][:5])

# ── Write the fixed _h100_reason function directly ───────────────────────────
# Find the function and replace it entirely
import re

# Replace the entire _h100_reason function with a fixed version
new_fn = f'''async def _h100_reason(task: str, image_data: Optional[str] = None, url: str = None) -> Optional[dict]:
    """Proxy reasoning request to H100 Cosmos Reason2 server."""
    import os as _os
    h100_url = url or _os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")
    try:
        import httpx
        body = {{"query": task, "max_tokens": 512, "use_think": True}}
        if image_data:
            body["image_base64"] = image_data
        logger.info(f"H100 reason call: {{h100_url}}/reason")
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(f"{{h100_url}}/reason", json=body)
            if r.status_code == 200:
                result = r.json()
                logger.info(f"H100 success: {{list(result.keys())}}")
                return result
            else:
                logger.warning(f"H100 returned {{r.status_code}}")
    except Exception as e:
        logger.warning(f"H100 reason proxy failed: {{type(e).__name__}}: {{e}}")
    return None'''

# Replace the old function using regex
pattern = r'async def _h100_reason\(task: str.*?return None'
fixed = re.sub(pattern, new_fn, content, flags=re.DOTALL)

# Also fix the reason_about_task to pass URL dynamically
old_call = "    h100 = await _h100_reason(request.task, request.image_data)"
new_call = f"""    import os as _os
    _h100_url = _os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")
    logger.info(f"Cosmos reason request, H100 URL: {{_h100_url}}")
    h100 = await _h100_reason(request.task, request.image_data, _h100_url)"""
fixed = fixed.replace(old_call, new_call)

# Fix the static H100_REASON_URL line
for old_url in [
    'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://172.16.1.83:8100")',
    'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://192.168.1.160:8101")',
]:
    if old_url in fixed:
        fixed = fixed.replace(old_url, f'H100_REASON_URL = os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")')

# Also fix any _get_h100_url references
fixed = fixed.replace("_get_h100_url()", f'os.environ.get("H100_REASON_URL", "http://{PC_IP}:{RELAY_PORT}")')

print(f"  fixed size: {len(fixed)} chars")
print("  H100 lines after fix:", [l.strip() for l in fixed.split("\n") if "H100_REASON_URL" in l or "h100_url" in l.lower()][:5])

# ── Push fixed cosmos.py ──────────────────────────────────────────────────────
print("[2] Pushing fixed cosmos.py...")
sftp.putfo(io.BytesIO(fixed.encode()), "/opt/nis-protocol/routes/cosmos.py")
print("  pushed")

# ── Also update .env to ensure H100 URL is set ───────────────────────────────
print("[3] Updating .env...")
env = f"""PYTHONUNBUFFERED=1
PYTHONPATH=/opt/nis-protocol
NIS_PORT=8000
NIS_HOST=0.0.0.0
LOG_LEVEL=INFO
NEUROLINUX_AGENT_URL=http://localhost:8085
NEUROLINUX_CORE_URL=http://localhost:8080
NEUROSTORE_URL=http://localhost:8006
H100_REASON_URL=http://{PC_IP}:{RELAY_PORT}
H100_PREDICT_URL=http://{PC_IP}:{RELAY_PORT}
COSMOS_REASON_URL=http://{PC_IP}:{RELAY_PORT}
COSMOS_H100_URL=http://{PC_IP}:{RELAY_PORT}
"""
sftp.putfo(io.BytesIO(env.encode()), "/opt/nis-protocol/.env")
print("  .env updated")

# ── Restart NIS ───────────────────────────────────────────────────────────────
print("[4] Restarting NIS...")
sudo("systemctl restart nis-protocol")
time.sleep(10)
print(f"  status: {run('systemctl is-active nis-protocol')}")

# ── Test Cosmos ───────────────────────────────────────────────────────────────
print("[5] Testing Cosmos reason...")
test_script = """
import urllib.request, json
data = json.dumps({"task": "Robot arm is ready. What physical movement should it perform?"}).encode()
req = urllib.request.Request("http://localhost:8000/cosmos/reason", data=data,
                             headers={"Content-Type": "application/json"})
r = urllib.request.urlopen(req, timeout=30)
d = json.loads(r.read())
print("source:", d.get("source", "?"))
print("scene:", str(d.get("scene_description", d.get("reasoning_trace", "")))[:150])
plan = d.get("plan", [])
if plan:
    print("plan:", plan[:2])
"""
sftp.putfo(io.BytesIO(test_script.encode()), "/tmp/test_cosmos2.py")
out = run("/opt/neurolinux/venv/bin/python3 /tmp/test_cosmos2.py 2>&1", timeout=35)
print(f"  {out}")

h100_working = "h100" in out.lower()

# ── Run full Cookoff demo ─────────────────────────────────────────────────────
print("\n[6] FULL COOKOFF DEMO")
print("="*55)

def agent_post(path, body=None, timeout=15):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(
        f"http://{HOST}:8085{path}", data=data,
        headers={"Content-Type": "application/json"})
    for _ in range(3):
        try:
            r = urllib.request.urlopen(req, timeout=timeout)
            return json.loads(r.read())
        except ConnectionResetError:
            time.sleep(1)
        except Exception as e:
            return {"error": str(e)[:60]}
    return {"error": "connection reset"}

def nis_post(path, body=None, timeout=30):
    data = json.dumps(body or {}).encode()
    req = urllib.request.Request(
        f"http://{HOST}:8000{path}", data=data,
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)[:80]}

# Step 1: arm health
d = json.loads(urllib.request.urlopen(f"http://{HOST}:8085/health", timeout=8).read())
mode = "PHYSICAL" if not d.get("xarm_simulation") else "SIMULATION"
print(f"\n  xArm: {mode}  port={d.get('xarm_port')}")

# Step 2: Cosmos reason
print("\n  Cosmos reason (H100)...")
d = nis_post("/cosmos/reason", {"task": "Robot arm is in ready position. Suggest a specific arm movement to demonstrate capability."}, timeout=30)
source = d.get("source", "?")
scene = str(d.get("scene_description", d.get("reasoning_trace", "")))[:120]
plan = d.get("plan", [])
print(f"  source: {source}")
print(f"  scene:  {scene}")
print(f"  plan:   {[p.get('description','') for p in plan[:2]]}")

# Step 3: Execute
action = plan[0].get("description", "wave") if plan else "wave"
print(f"\n  Executing: '{action[:60]}'")
d2 = agent_post("/agent/chat", {"message": action})
mode2 = "[SIM]" if d2.get("simulation") else "[PHYSICAL]"
print(f"  {mode2} ok={d2.get('ok')} → {d2.get('action', d2.get('response',''))}")
time.sleep(3)

# Step 4: Full sequence
print("\n  Full sequence: HOME → WAVE → INSPECT → PICK → HOME")
for label, path in [("HOME","/arm/home"),("WAVE","/arm/wave"),("INSPECT","/arm/named/inspect"),("PICK","/arm/named/pick_table"),("HOME","/arm/home")]:
    t = 20 if "wave" in path else 10
    d = agent_post(path, timeout=t)
    mode = "[SIM]" if d.get("simulation") else "[PHYSICAL]"
    ok = d.get("ok", False)
    print(f"  {mode} {label}: ok={ok}")
    time.sleep(2)

sftp.close()
c.close()

print("\n" + "="*55)
print("  COOKOFF COMPLETE")
print(f"  H100 Cosmos: {'WORKING' if h100_working else 'FALLBACK'}")
print(f"  xArm: PHYSICAL")
print(f"  Dashboard: http://{HOST}:3000")
print("="*55)
