"""Absolutely force kill NIS, verify new code loads, run physical demo."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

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

def run(c, cmd, timeout=15):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip(), e.read().decode().strip()

def fire_detached(c, cmd):
    """Run command completely detached from SSH session."""
    t = c.get_transport().open_session()
    t.exec_command(f"nohup bash -c '{cmd}' > /dev/null 2>&1 &")
    time.sleep(0.5)
    t.close()

print("[1] Connecting...")
c = connect()

print("[2] Find ALL python processes running main_pi...")
out, _ = run(c, "ps aux | grep -E 'main_pi|uvicorn.*8000|python.*8000' | grep -v grep")
print(f"  {out}")

# Extract PIDs and kill them all
out2, _ = run(c, "ps aux | grep -E 'main_pi|uvicorn.*8000' | grep -v grep | awk '{print $2}' | tr '\\n' ' '")
pids = out2.strip()
print(f"  PIDs to kill: {pids}")

if pids:
    kill_out, _ = run(c, f"kill -9 {pids} 2>/dev/null; echo killed")
    print(f"  {kill_out}")
    time.sleep(1)

# Also kill by port
run(c, "fuser -k 8000/tcp 2>/dev/null; echo done")
time.sleep(2)

# Verify port is free
port_check, _ = run(c, "ss -tlnp 2>/dev/null | grep ':8000' || echo FREE")
print(f"  Port 8000: {port_check}")

print("[3] Nuke ALL pycache...")
run(c, "find /opt/nis-protocol -name '*.pyc' -delete; find /opt/nis-protocol -type d -name '__pycache__' | xargs rm -rf; echo done")

print("[4] Verify new code on disk...")
out, _ = run(c, "grep -n 'pick_and_place\\|exact match\\|action_lower in ACTION' /opt/nis-protocol/routes/cookoff.py | head -5")
print(f"  {out}")

print("[5] Starting NIS (completely detached)...")
# Write a launcher script to avoid SSH session dependency
sftp = c.open_sftp()
with sftp.open("/tmp/start_nis.sh", "w") as f:
    f.write("#!/bin/bash\n")
    f.write("cd /opt/nis-protocol\n")
    f.write("exec /opt/neurolinux/venv/bin/python3 main_pi.py >> /tmp/nis_new.log 2>&1\n")
sftp.close()
run(c, "chmod +x /tmp/start_nis.sh")

# Use setsid to completely detach
run(c, "setsid /tmp/start_nis.sh &", timeout=3)
c.close()

print("[6] Waiting 20s for NIS startup...")
time.sleep(20)

c = connect()
port_check, _ = run(c, "ss -tlnp 2>/dev/null | grep ':8000'")
print(f"  Port 8000: {port_check}")

# Quick verify the running process has new code
out, _ = run(c, "tail -5 /tmp/nis_new.log 2>/dev/null")
print(f"  Log: {out}")

# Run simulation test to verify exact match works
VERIFY = '''
import urllib.request, json

def post(path, body, timeout=10):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000"+path, data=data,
          headers={"Content-Type":"application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

# Simulation test — no arm movement
d = post("/cookoff/execute", {
    "action_plan": ["wave","inspect","pick_and_place","home"],
    "execute_arm": True,
    "simulation": True
})
print("Simulation route test:")
for r in d.get("results", []):
    ep = r.get("endpoint","MISSING")
    print(f"  {r['action']:<18} -> {ep}")
'''

sftp = c.open_sftp()
with sftp.open("/tmp/verify_routes.py", "w") as f:
    f.write(VERIFY)
sftp.close()

out, _ = run(c, "/opt/neurolinux/venv/bin/python3 /tmp/verify_routes.py", timeout=12)
print(f"\n[7] Route verification:\n{out}")

c.close()

# If routes are correct, run physical demo
if "/arm/pick_and_place" in out:
    print("\n[8] Routes correct! Running PHYSICAL demo...")
    
    DEMO = '''
import urllib.request, json, time

def post(path, body, timeout=90):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000"+path, data=data,
          headers={"Content-Type":"application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

t0 = time.time()
d = post("/cookoff/demo", {
    "task": "Wave hello then pick and place the cube",
    "execute_arm": True, "simulation": False
}, timeout=90)
e = d.get("execution", {})
print(f"ok={d.get('ok')} steps={e.get('steps_ok')}/{e.get('steps_total')} time={time.time()-t0:.1f}s")
print(f"plan={d.get('action_plan')}")
for r in e.get("results", []):
    print(f"  {r['step']}: {r['action']:<18} {'OK' if r['ok'] else 'FAIL'}  {r.get('endpoint','')}")
'''
    c = connect()
    sftp = c.open_sftp()
    with sftp.open("/tmp/physical_demo.py", "w") as f:
        f.write(DEMO)
    sftp.close()
    _, o, _ = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/physical_demo.py", timeout=120)
    print(o.read().decode())
    c.close()
else:
    print("\n[8] Routes still wrong — NIS may not have restarted with new code")
    print("  Check: ssh neurolinux@192.168.1.163")
    print("  Then: sudo systemctl restart nis-protocol")

print("=== DONE ===")
