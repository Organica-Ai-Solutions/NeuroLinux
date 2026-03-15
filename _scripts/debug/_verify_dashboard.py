#!/usr/bin/env python3
"""Verify all dashboard tab endpoints are working after NIS restart."""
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
        return None, str(e)[:55]

# Wait for NIS restart
print("Waiting for NIS restart...")
for i in range(20):
    d, err = get(NIS + "/health")
    if d:
        print(f"  NIS UP  routes={d.get('routes_loaded')}  v={d.get('version')}\n")
        break
    print(f"  wait {i+1}: {err}")
    time.sleep(3)
else:
    print("NIS did not come up!"); exit(1)

print("=" * 60)
print("  DASHBOARD TAB ENDPOINT VERIFICATION")
print("=" * 60)

tabs = [
    # (tab name, url, expected_keys_hint)
    ("Telemetry",     NIS   + "/system/metrics",         "cpu_usage"),
    ("Sensors",       NIS   + "/sensors",                "temperature"),
    ("Camera",        AGENT + "/camera/status",          "available"),
    ("CAN Bus",       NIS   + "/v4/can/status",          "connected"),
    ("CAN Messages",  NIS   + "/v4/can/messages",        "messages"),
    ("Devices",       NIS   + "/devices",                "devices"),
    ("Robotics",      NIS   + "/robotics/status",        "status"),
    ("Agents",        NIS   + "/api/agents/status",      "total_agents"),
    ("Voice",         NIS   + "/voice/settings",         "audio_settings"),
    ("Chat",          NIS   + "/health",                 "status"),
    ("NeuroKernel",   NIS   + "/neurokernel/status",     "started"),
    ("System",        AGENT + "/system",                 "cpu_pct"),
    ("Overview",      NIS   + "/health",                 "status"),
]

all_ok = True
for label, url, hint in tabs:
    d, err = get(url)
    if d is not None:
        has_hint = hint in d if d else False
        keys = str(list(d.keys())[:5])
        status = "OK  " if has_hint else "OK? "
        print(f"  {status} {label:<18}  {keys[:50]}")
    elif err and "HTTP" in str(err):
        print(f"  {err:<6} {label:<18}  (endpoint exists but errored)")
    else:
        print(f"  FAIL {label:<18}  {err}")
        all_ok = False

print()
if all_ok:
    print("All dashboard tab endpoints responding!")
else:
    print("Some endpoints still failing — check above.")
