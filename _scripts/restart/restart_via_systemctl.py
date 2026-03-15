"""Restart NIS via systemctl (proper way), verify LLM is live."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

VERIFY = '''
import urllib.request, json

def post(path, body, timeout=20):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000" + path, data=data,
          headers={"Content-Type": "application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

def get(path, timeout=5):
    r = urllib.request.urlopen("http://127.0.0.1:8000" + path, timeout=timeout)
    return json.loads(r.read())

print("=== /health ===")
h = get("/health")
print(f"  llm={h.get('llm')}  routes={h.get('routes_loaded')}")

print()
print("=== /chat — is this real Claude/GPT? ===")
d = post("/chat", {"message": "Reply with ONLY the word: ONLINE"})
print(f"  provider: {d.get('provider')}")
print(f"  real_ai:  {d.get('real_ai')}")
print(f"  model:    {d.get('model')}")
print(f"  response: {str(d.get('response', ''))[:120]}")

print()
print("=== /chat — robot context test ===")
d2 = post("/chat", {
    "message": "I have a robot arm. What 3 steps should I do to pick up an object?"
})
print(f"  provider: {d2.get('provider')}")
print(f"  response: {str(d2.get('response',''))[:200]}")
'''

def connect():
    for i in range(6):
        try:
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
                      timeout=20, allow_agent=False, look_for_keys=False)
            return c
        except Exception as e:
            print(f"  ssh {i+1}: {str(e)[:50]}")
            time.sleep(4)
    raise RuntimeError("Cannot connect")

def run(c, cmd, timeout=20):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip()

print("[1] Connecting...")
c = connect()

# Push latest main_pi.py (with _load_dotenv fix)
print("[2] Pushing main_pi.py...")
sftp = c.open_sftp()
sftp.put(r"C:\Users\DiegoTorres\Desktop\NIS_Protocol\main_pi.py",
         "/opt/nis-protocol/main_pi.py")
sz = sftp.stat("/opt/nis-protocol/main_pi.py").st_size
print(f"  ✓ main_pi.py ({sz}b)")
sftp.close()

# Clear pycache
run(c, "find /opt/nis-protocol -name '*.pyc' -delete; "
       "find /opt/nis-protocol -type d -name '__pycache__' | xargs rm -rf 2>/dev/null; echo ok")

# Restart via systemctl — it reads EnvironmentFile=-/opt/nis-protocol/.env automatically
print("[3] Restarting via systemctl...")
out = run(c, f"echo '{PI_PASS}' | sudo -S systemctl restart nis-protocol 2>&1", timeout=20)
print(f"  {out or 'ok'}")
time.sleep(5)

# Check status
status = run(c, f"echo '{PI_PASS}' | sudo -S systemctl is-active nis-protocol 2>/dev/null")
print(f"  systemctl status: {status}")

# Check log for LLM ready message
log = run(c, f"echo '{PI_PASS}' | sudo -S journalctl -u nis-protocol -n 15 --no-pager 2>/dev/null | grep -E 'LLM|ready|Error|live|openai|anthropic|REAL'")
print(f"  log:\n{log}")

c.close()

print("\n[4] Waiting for :8000 to be stable...")
time.sleep(5)

print("[5] Verifying LLM...")
c = connect()
sftp = c.open_sftp()
with sftp.open("/tmp/verify_llm.py", "w") as f:
    f.write(VERIFY)
sftp.close()
_, o, _ = c.exec_command(
    "/opt/neurolinux/venv/bin/python3 /tmp/verify_llm.py", timeout=30)
print(o.read().decode())
c.close()
print("=== DONE ===")
