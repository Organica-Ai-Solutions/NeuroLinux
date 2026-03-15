"""Check NIS routes + verify calibration loaded correctly."""
import paramiko, time, json

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=15, allow_agent=False, look_for_keys=False)

def run(cmd, t=12):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

# NIS health
print("[1] NIS health:")
h = run("curl -s http://localhost:8000/health 2>/dev/null")
try:
    d = json.loads(h)
    print(f"  routes={d.get('routes_loaded')} status={d.get('status')}")
except Exception:
    print(f"  raw: {h[:200]}")

# Check if NIS has /demo/run
print("\n[2] Key routes check:")
routes = run("curl -s http://localhost:8000/openapi.json 2>/dev/null | python3 -c "
             "\"import sys,json; d=json.load(sys.stdin); "
             "keys=[k for k in d.get('paths',{}) if any(x in k for x in ['demo','arm','cookoff','cosmos'])]; "
             "[print(' ',k) for k in sorted(keys)[:20]]\" 2>/dev/null")
print(routes if routes else "  (no routes or openapi not available)")

# NIS startup errors
print("\n[3] NIS startup log (errors only):")
print(run("journalctl -u nis-protocol --no-pager -n 30 --since -120s 2>/dev/null | grep -v 'HTTP Request\\|INFO' | tail -20"))

# Check calibration file on Pi
print("\n[4] Calibration on Pi:")
cal = run("python3 -c \""
          "import json; d=json.load(open('/opt/neurolinux/calibration.json')); "
          "print('positions:', list(d.get('positions',{}).keys())); "
          "print('transform:', 'YES' if d.get('transform') else 'NO'); "
          "print('n_points:', d.get('transform',{}).get('n_points'))\" 2>/dev/null")
print(cal if cal else "  not found")

# Quick calibration lookup test
print("\n[5] Calibration lookup test (pixel 876,210 = reach_right):")
test = run("python3 -c \""
           "import json,math; "
           "d=json.load(open('/opt/neurolinux/calibration.json')); "
           "px,py=876,210; "
           "pos=d.get('positions',{}); "
           "best=min(pos.items(), key=lambda x: math.sqrt((x[1]['pixel']['x']-px)**2+(x[1]['pixel']['y']-py)**2) if x[1].get('pixel') else 9999); "
           "print(f'nearest: {best[0]} dist={math.sqrt((best[1][\\\"pixel\\\"][\\\"x\\\"]-px)**2+(best[1][\\\"pixel\\\"][\\\"y\\\"]-py)**2):.0f}px')\" 2>/dev/null")
print(test if test else "  test failed")

c.close()
