"""Restart NIS Protocol on Pi using at/setsid to avoid paramiko hang."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=15,
          allow_agent=False, look_for_keys=False)

def run(cmd, timeout=15):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip(), e.read().decode().strip()

# Write a launcher script on Pi, then invoke it detached
print("[1] Writing launcher script on Pi...")
script = (
    "#!/bin/bash\n"
    "pkill -f main_pi 2>/dev/null; sleep 2\n"
    "cd /opt/nis-protocol\n"
    "exec /opt/neurolinux/venv/bin/python3 main_pi.py "
    "> /tmp/nis_protocol.log 2>&1\n"
)
out, _ = run(f"cat > /tmp/start_nis.sh << 'HEREDOC'\n{script}HEREDOC\nchmod +x /tmp/start_nis.sh && echo ok")
print(f"  {out}")

# Launch detached via setsid
print("[2] Launching NIS detached...")
out, _ = run("setsid /tmp/start_nis.sh &>/dev/null & echo launched", timeout=5)
print(f"  {out}")

c.close()
time.sleep(5)

# Reconnect and poll
print("[3] Polling :8000...")
c2 = paramiko.SSHClient()
c2.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c2.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=15,
           allow_agent=False, look_for_keys=False)

def run2(cmd, timeout=10):
    _, o, e = c2.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip()

for i in range(20):
    time.sleep(4)
    code = run2("curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/health 2>/dev/null", timeout=6)
    if code == "200":
        print(f"  UP after {(i+1)*4+5}s — HTTP 200")
        break
    print(f"  [{(i+1)*4+5}s] {code or 'no response'}")
else:
    print("  TIMEOUT — log:")
    print(run2("tail -30 /tmp/nis_protocol.log 2>/dev/null", timeout=10))
    c2.close()
    exit(1)

# Verify endpoints
print("\n[4] Verifying endpoints...")
out = run2(
    "curl -s http://localhost:8000/openapi.json 2>/dev/null | "
    "python3 -c \"import sys,json; p=json.load(sys.stdin).get('paths',{}); "
    "print('execute:', '/cookoff/execute' in p); "
    "print('demo:', '/cookoff/demo' in p); "
    "print('total routes:', len(p))\" 2>/dev/null",
    timeout=10)
print(f"  {out}")

# Dry-run demo
print("\n[5] Dry-run /cookoff/demo...")
out = run2(
    "curl -s -X POST http://localhost:8000/cookoff/demo "
    "-H 'Content-Type: application/json' "
    "-d '{\"task\":\"wave at camera\",\"execute_arm\":false,\"simulation\":true}' 2>/dev/null | "
    "python3 -c \"import sys,json; d=json.load(sys.stdin); "
    "print('ok:', d.get('ok')); "
    "print('pipeline:', d.get('pipeline',[])); "
    "print('plan:', d.get('action_plan',[])[:3])\" 2>/dev/null",
    timeout=30)
print(f"  {out}")

c2.close()
print("\n=== DONE ===")
