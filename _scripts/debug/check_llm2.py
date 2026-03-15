"""Check LLM is actually working via /chat on Pi."""
import paramiko

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

SCRIPT = '''
import urllib.request, json

def post(path, body, timeout=20):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000"+path, data=data,
          headers={"Content-Type":"application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

def get(path, timeout=5):
    r = urllib.request.urlopen("http://127.0.0.1:8000"+path, timeout=timeout)
    return json.loads(r.read())

print("=== /health ===")
h = get("/health")
print(f"  llm={h.get('llm')}  routes={h.get('routes_loaded')}")

print()
print("=== /chat — real AI test ===")
d = post("/chat", {"message": "What is 2+2? Answer in exactly 3 words."})
print(f"  provider: {d.get('provider')}")
print(f"  real_ai:  {d.get('real_ai')}")
print(f"  model:    {d.get('model')}")
print(f"  response: {d.get('response','')[:120]}")

print()
print("=== /chat — robot task ===")
d2 = post("/chat", {"message": "I need to pick up a red cube. What arm positions should I use?"})
print(f"  provider: {d2.get('provider')}")
print(f"  intent:   {d2.get('intent')}")
print(f"  response: {str(d2.get('response',''))[:200]}")

print()
print("=== /demo/run sim=True — with AI reasoning ===")
d3 = post("/demo/run", {"task": "pick up the red cube", "execute_arm": False, "simulation": True}, timeout=30)
print(f"  plan_source: {d3.get('plan_source')}")
print(f"  action_plan: {d3.get('action_plan')}")
'''

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=20, allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()
with sftp.open("/tmp/chk2.py", "w") as f:
    f.write(SCRIPT)
sftp.close()
_, o, e = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/chk2.py", timeout=40)
print(o.read().decode())
c.close()
