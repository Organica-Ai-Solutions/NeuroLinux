"""Full audit of Pi system — find gaps, errors, and improvement opportunities."""
import paramiko, json

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, allow_agent=False, look_for_keys=False)

SCRIPT = """
import urllib.request, json, subprocess, time

def get(url, t=5):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return json.loads(r.read()), None
    except Exception as e:
        return None, str(e)

def post(url, body, t=30):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"})
        r = urllib.request.urlopen(req, timeout=t)
        return json.loads(r.read()), None
    except Exception as e:
        return None, str(e)

def sh(cmd, t=5):
    r = subprocess.run(["bash","-c",cmd], capture_output=True, text=True, timeout=t)
    return (r.stdout+r.stderr).strip()

print("=== 1. Service status ===")
for svc in ["neurolinux-agent","nis-protocol","neurohub-ui","neurostore"]:
    st = sh(f"systemctl is-active {svc}")
    mem = sh(f"systemctl show {svc} --property=MemoryCurrent 2>/dev/null | cut -d= -f2")
    try:
        mem_mb = int(mem)//1048576
        print(f"  {st:8} {svc} ({mem_mb}MB)")
    except:
        print(f"  {st:8} {svc}")

print()
print("=== 2. /health endpoint detail ===")
d, _ = get("http://localhost:8000/health")
if d:
    print(f"  status:   {d.get('status')}")
    print(f"  provider: {d.get('provider')}")
    print(f"  routes:   {d.get('routes_loaded')}")
    print(f"  version:  {d.get('version')}")

print()
print("=== 3. Agent capabilities ===")
d2, _ = get("http://localhost:8085/health")
if d2:
    print(f"  xarm_sim:      {d2.get('xarm_simulation')}")
    print(f"  xarm_port:     {d2.get('xarm_port')}")
    print(f"  xarm_detected: {d2.get('xarm_detected')}")
    print(f"  picamera2:     {d2.get('picamera2')}")
    print(f"  opencv:        {d2.get('opencv')}")

print()
print("=== 4. /demo/run response shape (sim) ===")
d3, e3 = post("http://localhost:8000/demo/run",
    {"task":"test","execute_arm":False,"simulation":True}, t=60)
if d3:
    keys = list(d3.keys())
    exec_keys = list(d3.get("execution",{}).keys())
    results_keys = [list(r.keys()) for r in d3.get("execution",{}).get("results",[])[:1]]
    print(f"  top-level keys: {keys}")
    print(f"  execution keys: {exec_keys}")
    print(f"  result[0] keys: {results_keys}")
    print(f"  latency_ms:     {d3.get('latency_ms')}")
    print(f"  camera_used:    {d3.get('camera_used')}")
    print(f"  plan_source:    {d3.get('plan_source')}")
    if results_keys:
        print(f"  result has latency_ms: {'latency_ms' in (results_keys[0] if results_keys else [])}")
else:
    print(f"  ERROR: {e3}")

print()
print("=== 5. cookoff/status ===")
d4, _ = get("http://localhost:8000/cookoff/status", t=8)
if d4:
    ok = d4.get("ok", d4.get("status") == "operational")
    r2 = d4.get("h100_services",{}).get("reason2",{})
    print(f"  status: {d4.get('status')}  ok={ok}")
    print(f"  reason2 healthy: {r2.get('healthy')}")
else:
    print("  no response")

print()
print("=== 6. NIS error log (last 3 errors) ===")
errs = sh("journalctl -u nis-protocol --since '30 min ago' --no-pager 2>/dev/null | grep -i 'error\\|warn\\|traceback' | tail -5")
print(errs or "  no errors")

print()
print("=== 7. System resources ===")
d5, _ = get("http://localhost:8085/system", t=5)
if d5:
    print(f"  CPU: {d5.get('cpu_pct')}%  MEM: {d5.get('mem_pct')}%  TEMP: {d5.get('temp')}  DISK: {d5.get('disk_pct')}%")

print()
print("=== 8. NIS routes count ===")
d6, _ = get("http://localhost:8000/routes", t=5)
if d6:
    print(f"  total routes: {d6.get('count')}")
    # Find any VLA/demo-specific routes
    demo_routes = [r for r in d6.get("routes",[]) if any(k in r for k in ["demo","cookoff","cosmos","vla"])]
    print(f"  demo routes: {demo_routes}")
"""

sftp = c.open_sftp()
with sftp.open("/tmp/audit_pi.py","w") as f:
    f.write(SCRIPT)
sftp.close()
_, o, _ = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/audit_pi.py", timeout=120)
print(o.read().decode())
c.close()
