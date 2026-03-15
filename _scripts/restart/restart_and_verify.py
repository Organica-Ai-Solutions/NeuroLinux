"""Restart NIS, verify new endpoints, check auto-calibration started."""
import paramiko, time, json

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=15, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=20):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

c = connect()

print("[1] Restarting NIS...")
run(c, f"echo {PI_PASS} | sudo -S systemctl restart nis-protocol 2>/dev/null", 10)
time.sleep(22)

print("[2] Checking new endpoints...")
out = run(c, "curl -s http://localhost:8000/openapi.json 2>/dev/null", 12)
try:
    spec = json.loads(out)
    paths = list(spec.get("paths", {}).keys())
    new_paths = [p for p in paths if "calibrat" in p or "cosmos-demo" in p]
    print(f"  New endpoints: {new_paths}")
    print(f"  Total paths: {len(paths)}")
except Exception as e:
    print(f"  Parse error: {e}, raw: {out[:100]}")

print("[3] Checking /calibration/status...")
out = run(c, "curl -s http://localhost:8000/calibration/status 2>/dev/null", 10)
try:
    d = json.loads(out)
    print(f"  status={d.get('status')} calibrated={d.get('calibrated')}/{d.get('total')}")
except Exception:
    print(f"  raw: {out[:120]}")

print("[4] Checking NIS logs for auto-calibration...")
out = run(c, "journalctl -u nis-protocol -n 30 --no-pager 2>/dev/null | grep -i 'calibr\\|cosmos-demo\\|ready' | tail -10")
print(f"  {out}")

c.close()
print("\nDone.")
