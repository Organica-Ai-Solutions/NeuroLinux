"""
1. Check Pi NIS env vars for H100 URLs
2. Fix them to point to PC relay 192.168.1.160:8101-8104
3. Test Predict2 correct schema
4. Run full pipeline status
"""
import paramiko, time, json, urllib.request

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect(retries=8, delay=10):
    for i in range(retries):
        try:
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
                      timeout=20, allow_agent=False, look_for_keys=False)
            return c
        except Exception as e:
            print(f"  [{i+1}] {type(e).__name__} — wait {delay}s")
            time.sleep(delay)
    raise RuntimeError("Pi SSH unavailable")

def run(c, cmd, timeout=15):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip()

# ── 1. Check Pi NIS env ───────────────────────────────────────────
print("[0] Connecting to Pi...")
c = connect()

print("[1] Current H100 env vars on Pi:")
out = run(c, "grep -r 'H100_\\|AGENT_URL\\|VLA_XARM' /opt/nis-protocol/.env "
             "/opt/nis-protocol/env /etc/environment "
             "/opt/neurolinux/neurolinux.env 2>/dev/null || echo 'no env file found'")
print(f"  {out}")

# Check systemd service env
out = run(c, "systemctl show nis-protocol --property=Environment 2>/dev/null | head -5")
print(f"  systemd env: {out[:300]}")

# Check what NIS actually uses at runtime
out = run(c, "python3 -c \""
             "import os, sys; sys.path.insert(0,'/opt/nis-protocol'); "
             "import importlib.util; "
             "spec=importlib.util.spec_from_file_location('cookoff','/opt/nis-protocol/routes/cookoff.py'); "
             "m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); "
             "print('REASON:', m.H100_REASON_URL); "
             "print('PREDICT:', m.H100_PREDICT_URL); "
             "print('TRANSFER:', m.H100_TRANSFER_URL); "
             "print('AGENT:', m.AGENT_URL)\" 2>&1", 15)
print(f"[2] NIS runtime URLs:\n{out}")

# ── 2. Fix env vars if needed ─────────────────────────────────────
PC_IP = "192.168.1.160"
CORRECT_ENV = f"""H100_REASON_URL=http://{PC_IP}:8101
H100_PREDICT_URL=http://{PC_IP}:8102
H100_TRANSFER_URL=http://{PC_IP}:8103
AGENT_URL=http://localhost:8085
VLA_XARM_URL=http://localhost:8085
"""

# Write env file
sftp = c.open_sftp()
with sftp.open("/opt/nis-protocol/.env", "w") as f:
    f.write(CORRECT_ENV)
sftp.close()
print(f"[3] .env written with correct PC relay URLs")

# Check if NIS loads .env (look for dotenv or env loading in main_pi.py)
out = run(c, "grep -n 'dotenv\\|load_dotenv\\|\\.env\\|environ' "
             "/opt/nis-protocol/main_pi.py 2>/dev/null | head -10")
print(f"[4] main_pi.py env loading:\n{out}")

# If NIS doesn't load .env, patch the env vars into the systemd override
out = run(c, "cat /etc/systemd/system/nis-protocol.service 2>/dev/null || "
             "find /etc/systemd -name 'nis-protocol*' 2>/dev/null | head -3")
print(f"[5] systemd service:\n{out[:400]}")

c.close()

# ── 3. Test Predict2 correct schema ──────────────────────────────
print("\n[6] Testing Predict2 correct schema...")

def post(url, body, t=90):
    try:
        req = urllib.request.Request(url,
            data=json.dumps(body).encode(),
            headers={"Content-Type":"application/json"}, method="POST")
        r = urllib.request.urlopen(req, timeout=t)
        return r.status, json.loads(r.read())
    except Exception as e:
        return 0, {"error": str(e)[:200]}

def get(url, t=8):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return r.status, json.loads(r.read())
    except Exception as e:
        return 0, {"error": str(e)[:100]}

# Get Predict2 openapi to find correct schema
st, d = get("http://localhost:8102/openapi.json", t=8)
if st == 200:
    paths = list(d.get("paths", {}).keys())
    print(f"  Predict2 paths: {paths}")
    # Find text2image schema
    t2i = d.get("paths", {}).get("/text2image", {})
    schema = t2i.get("post", {}).get("requestBody", {})
    print(f"  /text2image schema: {json.dumps(schema, indent=2)[:500]}")
else:
    print(f"  openapi: {st} {d}")

# Try different schemas
print("\n  Trying schema variants...")
for body in [
    {"prompt": "robot arm picking red cube", "num_inference_steps": 5},
    {"text": "robot arm picking red cube"},
    {"query": "robot arm picking red cube"},
    {"prompt": "robot arm picking red cube"},
]:
    st, d = post("http://localhost:8102/text2image", body, t=30)
    has_img = bool(d.get("image_base64") or d.get("image") or d.get("output"))
    print(f"  {list(body.keys())} → {st}  img={has_img}  {str(d)[:100]}")
    if has_img:
        break

print("\n=== DONE ===")
