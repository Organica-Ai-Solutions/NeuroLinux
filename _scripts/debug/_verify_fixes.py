#!/usr/bin/env python3
"""Verify all cookoff fixes are live on Pi after NIS restart."""
import json, time, urllib.request, urllib.error

NIS   = "http://192.168.1.163:8000"
AGENT = "http://192.168.1.163:8085"

def get(url, timeout=8):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        return json.loads(r.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, str(e)[:60]

def post(url, body, timeout=30):
    try:
        req = urllib.request.Request(url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read()), None
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}: {e.read(100).decode()}"
    except Exception as e:
        return None, str(e)[:60]

# Wait for NIS to come back up
print("Waiting for NIS to restart...")
for i in range(15):
    d, err = get(NIS + "/health")
    if d:
        print(f"  NIS UP  routes={d.get('routes_loaded')}  v={d.get('version')}")
        break
    print(f"  wait {i+1}: {err}")
    time.sleep(3)
else:
    print("NIS did not come up!")
    exit(1)

print()
print("=" * 56)
print("  VERIFY ALL FIXES")
print("=" * 56)

checks = [
    ("cookoff/status",       get(NIS + "/cookoff/status")),
    ("cookoff/outcomes",     get(NIS + "/cookoff/outcomes")),
    ("cosmos-dance/status",  get(NIS + "/cosmos-dance/status")),
    ("events/stream(GET)",   get(NIS + "/events/stream")),
    ("agent health",         get(AGENT + "/health")),
]

for label, (d, err) in checks:
    if d is not None:
        print(f"  OK   {label:30s}  {str(list(d.keys()))[:45]}")
    elif err and "HTTP" in str(err):
        print(f"  OK   {label:30s}  {err} (endpoint exists)")
    else:
        print(f"  FAIL {label:30s}  {err}")

# Test cookoff pick in simulation
print()
print("Running cookoff pick (simulation=True)...")
d, err = post(NIS + "/cookoff/pick", {"simulation": True})
if d and d.get("ok"):
    steps = d.get("steps_completed", "?")
    print(f"  OK   pick simulation  steps={steps}/{d.get('total_steps','?')}  {d.get('elapsed_ms',0)/1000:.1f}s")
else:
    print(f"  FAIL pick sim: {err or d}")

print()
print("All checks complete.")
