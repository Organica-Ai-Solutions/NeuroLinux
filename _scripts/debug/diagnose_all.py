"""Full system diagnostic + fix in one shot."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

DIAG = """
import urllib.request, json, subprocess, os

def sh(cmd, t=15):
    r = subprocess.run(["bash","-c",cmd], capture_output=True, text=True, timeout=t)
    return (r.stdout+r.stderr).strip()

def post(url, body, t=20):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"})
    r = urllib.request.urlopen(req, timeout=t)
    return json.loads(r.read())

def get(url, t=5):
    r = urllib.request.urlopen(url, timeout=t)
    return json.loads(r.read())

print("=== NIS /health ===")
try:
    d = get("http://127.0.0.1:8000/health")
    print(d)
except Exception as e:
    print(f"NIS DOWN: {e}")

print()
print("=== H100 relay reachable? ===")
for port,name in [(8101,"Reason2"),(8102,"Predict2"),(8103,"Transfer25")]:
    try:
        r = urllib.request.urlopen(f"http://192.168.1.160:{port}/health", timeout=5)
        d = json.loads(r.read())
        print(f"  :{port} {name}: OK {d.get('status',d.get('model','?'))[:40]}")
    except Exception as e:
        print(f"  :{port} {name}: FAIL {str(e)[:60]}")

print()
print("=== /demo/run sim=True ===")
try:
    d = post("http://127.0.0.1:8000/demo/run",
             {"task":"pick up the red cube","simulation":True,"execute_arm":False}, t=45)
    print(f"ok={d.get('ok')} plan_source={d.get('plan_source')}")
    print(f"action_plan={d.get('action_plan')}")
    print(f"camera_used={d.get('camera_used')}")
    print(f"steps={d.get('steps_ok')}/{d.get('steps_total')}")
except Exception as e:
    print(f"FAIL: {e}")

print()
print("=== NIS journal (last 10 lines) ===")
print(sh("journalctl -u nis-protocol -n 10 --no-pager 2>/dev/null | tail -10"))
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
          timeout=20, allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()
with sftp.open("/tmp/diag_all.py","w") as f:
    f.write(DIAG)
sftp.close()
_, o, _ = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/diag_all.py 2>&1", timeout=60)
print(o.read().decode())
c.close()
