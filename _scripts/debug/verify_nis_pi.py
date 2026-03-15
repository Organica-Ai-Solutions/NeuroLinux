"""Verify NIS Protocol on Pi has new endpoints."""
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
    return o.read().decode().strip()

print("[1] NIS :8000 status...")
print("  " + run("curl -s http://localhost:8000/ 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); print(d.get('status','?'), '|', d.get('version','?'))\" 2>/dev/null || curl -s -o /dev/null -w 'HTTP %{http_code}' http://localhost:8000/"))

print("\n[2] Cookoff endpoints present...")
print("  " + run(
    "curl -s http://localhost:8000/openapi.json 2>/dev/null | "
    "python3 -c \"import sys,json; p=json.load(sys.stdin).get('paths',{}); "
    "print('execute:', '/cookoff/execute' in p); "
    "print('demo:', '/cookoff/demo' in p); "
    "print('robot-plan:', '/cookoff/robot-plan' in p); "
    "print('total routes:', len(p))\" 2>/dev/null", timeout=10))

print("\n[3] Dry-run /cookoff/demo (simulation=true)...")
print("  " + run(
    "curl -s -X POST http://localhost:8000/cookoff/demo "
    "-H 'Content-Type: application/json' "
    "-d '{\"task\":\"wave at camera\",\"execute_arm\":false,\"simulation\":true}' 2>/dev/null | "
    "python3 -c \"import sys,json; d=json.load(sys.stdin); "
    "print('ok:', d.get('ok')); "
    "print('pipeline:', d.get('pipeline',[])); "
    "print('plan:', d.get('action_plan',[])[:3])\" 2>/dev/null", timeout=30))

print("\n[4] /cookoff/status (H100 health)...")
print("  " + run(
    "curl -s http://localhost:8000/cookoff/status 2>/dev/null | "
    "python3 -c \"import sys,json; d=json.load(sys.stdin); "
    "svcs=d.get('h100_services',{}); "
    "[print(k+':', v.get('healthy')) for k,v in svcs.items()]\" 2>/dev/null", timeout=10))

c.close()
print("\n=== DONE ===")
