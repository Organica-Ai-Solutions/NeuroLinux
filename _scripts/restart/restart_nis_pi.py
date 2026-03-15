"""Restart NIS Protocol on Pi and verify new endpoints."""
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

# Check what's currently running on :8000
print("[1] Current :8000 process...")
out, _ = run("ss -tlnp 2>/dev/null | grep ':8000'")
print(f"  {out or 'nothing on :8000'}")

out, _ = run("ps aux 2>/dev/null | grep -E 'main_pi|uvicorn.*8000' | grep -v grep")
print(f"  processes: {out[:200] or 'none'}")

# Kill existing NIS
print("\n[2] Killing existing NIS...")
out, _ = run("pkill -f 'main_pi' 2>/dev/null; pkill -f 'uvicorn.*8000' 2>/dev/null; echo done")
print(f"  {out}")
time.sleep(3)

# Start NIS Protocol
print("\n[3] Starting NIS Protocol...")
out, _ = run(
    "cd /opt/nis-protocol && "
    "nohup /opt/neurolinux/venv/bin/python3 main_pi.py "
    "> /tmp/nis_protocol.log 2>&1 &"
    "echo $!", timeout=10)
print(f"  PID: {out}")

# Wait for it to come up
print("\n[4] Waiting for :8000...")
for i in range(20):
    time.sleep(3)
    out, _ = run("curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/health 2>/dev/null", timeout=5)
    if out == "200":
        print(f"  UP after {(i+1)*3}s — HTTP 200")
        break
    print(f"  [{(i+1)*3}s] {out or 'no response'}")
else:
    # Check log for errors
    print("  TIMEOUT — checking log...")
    out, _ = run("tail -20 /tmp/nis_protocol.log 2>/dev/null")
    print(out)
    c.close()
    exit(1)

# Verify endpoints
print("\n[5] Verifying new endpoints...")
out, _ = run(
    "curl -s http://localhost:8000/openapi.json 2>/dev/null | "
    "python3 -c \"import sys,json; p=json.load(sys.stdin).get('paths',{}); "
    "print('execute:', '/cookoff/execute' in p); "
    "print('demo:', '/cookoff/demo' in p); "
    "print('robot-plan:', '/cookoff/robot-plan' in p); "
    "print('total routes:', len(p))\" 2>/dev/null",
    timeout=10)
print(f"  {out}")

# Quick dry-run
print("\n[6] Dry-run /cookoff/demo...")
out, _ = run(
    "curl -s -X POST http://localhost:8000/cookoff/demo "
    "-H 'Content-Type: application/json' "
    "-d '{\"task\":\"wave at camera\",\"execute_arm\":false,\"simulation\":true}' 2>/dev/null | "
    "python3 -c \"import sys,json; d=json.load(sys.stdin); "
    "print('ok:', d.get('ok')); "
    "print('pipeline:', d.get('pipeline',[])); "
    "print('plan:', d.get('action_plan',[])[:3])\" 2>/dev/null",
    timeout=30)
print(f"  {out}")

c.close()
print("\n=== DONE ===")
