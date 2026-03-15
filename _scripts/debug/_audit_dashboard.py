#!/usr/bin/env python3
"""Full dashboard audit - check every endpoint every tab uses."""
import json, time, urllib.request, urllib.error

NIS   = "http://192.168.1.163:8000"
AGENT = "http://192.168.1.163:8085"

def get(url, timeout=6):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        d = json.loads(r.read())
        return d, r.status, None
    except urllib.error.HTTPError as e:
        try: body = e.read(100).decode()
        except: body = ""
        return None, e.code, body[:60]
    except Exception as e:
        return None, 0, str(e)[:60]

def post(url, body={}, timeout=10):
    try:
        req = urllib.request.Request(url,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"})
        r = urllib.request.urlopen(req, timeout=timeout)
        d = json.loads(r.read())
        return d, r.status, None
    except urllib.error.HTTPError as e:
        try: body2 = e.read(100).decode()
        except: body2 = ""
        return None, e.code, body2[:60]
    except Exception as e:
        return None, 0, str(e)[:60]

def check(label, url, method="GET", body=None):
    if method == "POST":
        d, status, err = post(url, body or {})
    else:
        d, status, err = get(url)

    if status == 200:
        keys = str(list(d.keys())[:4]) if d else "(empty)"
        print(f"  ✓  {label:<40}  {status}  {keys[:45]}")
    elif status in (404, 405, 422):
        print(f"  ✗  {label:<40}  {status}  {err or '(no body)'}")
    elif status == 0:
        print(f"  ✗  {label:<40}  ERR  {err}")
    else:
        print(f"  ?  {label:<40}  {status}  {err or ''}")
    return status == 200

# ── Wait for NIS ──────────────────────────────────────────────────────────────
print("Checking NIS health...")
for i in range(15):
    d, status, err = get(NIS + "/health")
    if status == 200:
        print(f"  NIS UP  v={d.get('version')}  routes={d.get('routes_loaded')}\n")
        break
    print(f"  wait {i+1}: {status} {err}")
    time.sleep(3)
else:
    print("NIS DOWN — aborting"); exit(1)

results = {}

# ──────────────────────────────────────────────────────────────────────────────
print("=" * 70)
print("  OVERVIEW / HOME TAB  (page.tsx)")
print("=" * 70)
results["overview"] = [
    check("GET /health",                  NIS + "/health"),
    check("GET /api/agents/status",       NIS + "/api/agents/status"),
    check("GET /system/metrics",          NIS + "/system/metrics"),
    check("GET /bitnet/status",           NIS + "/bitnet/status"),
    check("GET /models",                  NIS + "/models"),
    check("GET /openapi.json (endpoints)",NIS + "/openapi.json"),
]

print()
print("=" * 70)
print("  COSMOS COOKOFF TAB  (cosmos/page.tsx)")
print("=" * 70)
results["cosmos"] = [
    check("GET /cookoff/status",          NIS + "/cookoff/status"),
    check("GET /cookoff/outcomes",        NIS + "/cookoff/outcomes"),
    check("POST /cookoff/pick (sim)",     NIS + "/cookoff/pick", "POST", {"simulation": True}),
    check("GET /cookoff/robot-plan",      NIS + "/cookoff/robot-plan"),
]

print()
print("=" * 70)
print("  xARM CONTROL TAB  (arm/page.tsx)")
print("=" * 70)
results["arm"] = [
    check("GET /arm/status",              AGENT + "/arm/status"),
    check("GET /arm/named_positions",     AGENT + "/arm/named_positions"),
    check("GET /health (agent)",          AGENT + "/health"),
    check("POST /arm/home",               AGENT + "/arm/home", "POST"),
    check("POST /cookoff/pick (sim)",     NIS + "/cookoff/pick", "POST", {"simulation": True}),
]

print()
print("=" * 70)
print("  CHAT TAB  (chat/page.tsx)")
print("=" * 70)
results["chat"] = [
    check("POST /chat",                   NIS + "/chat", "POST", {"message": "ping"}),
    check("GET /openclaw/status",         NIS + "/openclaw/status"),
    check("POST /openclaw/invoke (chat)", NIS + "/openclaw/invoke", "POST",
          {"tool": "nis_chat", "args": {"message": "hello"}}),
]

print()
print("=" * 70)
print("  VOICE CONTROL TAB  (voice/page.tsx)")
print("=" * 70)
results["voice"] = [
    check("GET /voice/settings",          NIS + "/voice/settings"),
    check("GET /voice/vibevoice/status",  NIS + "/voice/vibevoice/status"),
    check("GET /communication/status",    NIS + "/communication/status"),
]

print()
print("=" * 70)
print("  ROBOTICS TAB  (robotics/page.tsx)")
print("=" * 70)
results["robotics"] = [
    check("GET /robotics/status",         NIS + "/robotics/status"),
    check("GET /robotics/telemetry",      NIS + "/robotics/telemetry"),
    check("GET /robotics/ik/status",      NIS + "/robotics/ik/status"),
    check("GET /robotics/trajectory/status", NIS + "/robotics/trajectory/status"),
]

print()
print("=" * 70)
print("  AGENTS TAB  (agents/page.tsx)")
print("=" * 70)
results["agents"] = [
    check("GET /api/agents/status",       NIS + "/api/agents/status"),
    check("GET /agents/list",             NIS + "/agents/list"),
    check("GET /agents/status",           NIS + "/agents/status"),
    check("GET /api/agents/activate",     NIS + "/api/agents/activate"),
]

print()
print("=" * 70)
print("  DEVICES TAB  (devices/page.tsx)")
print("=" * 70)
results["devices"] = [
    check("GET /devices (NIS)",           NIS + "/devices"),
    check("GET /devices (Agent)",         AGENT + "/devices"),
]

print()
print("=" * 70)
print("  CAN BUS TAB  (can/page.tsx)")
print("=" * 70)
results["can"] = [
    check("GET /v4/can/status",           NIS + "/v4/can/status"),
    check("GET /v4/can/messages",         NIS + "/v4/can/messages"),
    check("POST /v4/can/connect",         NIS + "/v4/can/connect", "POST"),
]

print()
print("=" * 70)
print("  CAMERA TAB  (camera/page.tsx)")
print("=" * 70)
results["camera"] = [
    check("GET /camera/status (agent)",   AGENT + "/camera/status"),
    check("GET /camera/snapshot (agent)", AGENT + "/camera/snapshot"),
    check("GET /camera/stream (URL check)",AGENT + "/camera/stream"),
]

print()
print("=" * 70)
print("  SENSORS TAB  (sensors/page.tsx)")
print("=" * 70)
results["sensors"] = [
    check("GET /sensors",                 NIS + "/sensors"),
    check("GET /system/metrics",          NIS + "/system/metrics"),
]

print()
print("=" * 70)
print("  TELEMETRY TAB  (telemetry/page.tsx)")
print("=" * 70)
results["telemetry"] = [
    check("GET /system/metrics",          NIS + "/system/metrics"),
    check("GET /system/gpu",              NIS + "/system/gpu"),
]

print()
print("=" * 70)
print("  NEUROKERNEL TAB  (neurokernel/page.tsx)")
print("=" * 70)
results["neurokernel"] = [
    check("GET /neurokernel/status",      NIS + "/neurokernel/status"),
    check("GET /neurokernel/drives",      NIS + "/neurokernel/drives"),
    check("GET /neurokernel/audit",       NIS + "/neurokernel/audit"),
]

print()
print("=" * 70)
print("  AI INTEGRATION TAB  (ai/page.tsx)")
print("=" * 70)
results["ai"] = [
    check("GET /models",                  NIS + "/models"),
    check("GET /bitnet/status",           NIS + "/bitnet/status"),
    check("GET /analytics",               NIS + "/analytics"),
]

print()
print("=" * 70)
print("  NEUROGRID TAB  (neurogrid/page.tsx)")
print("=" * 70)
results["neurogrid"] = [
    check("GET /neurogrid/status",        NIS + "/neurogrid/status"),
    check("GET /api/edge/capabilities",   NIS + "/api/edge/capabilities"),
]

print()
print("=" * 70)
print("  NEUROSTORE TAB  (neurostore/page.tsx)")
print("=" * 70)
results["neurostore"] = [
    check("GET /neurostore/packages",     NIS + "/neurostore/packages"),
    check("GET /neurostore/status",       NIS + "/neurostore/status"),
]

print()
print("=" * 70)
print("  SYSTEM SETTINGS TAB  (settings/page.tsx)")
print("=" * 70)
results["settings"] = [
    check("GET /config/current",          NIS + "/config/current"),
    check("GET /system/state",            NIS + "/system/state"),
    check("GET /auth/status",             NIS + "/auth/status"),
]

# ── Summary ───────────────────────────────────────────────────────────────────
print()
print("=" * 70)
print("  SUMMARY")
print("=" * 70)
for tab, checks in results.items():
    ok = sum(1 for c in checks if c)
    total = len(checks)
    status = "✓" if ok == total else "~" if ok > 0 else "✗"
    print(f"  {status}  {tab:<20}  {ok}/{total} endpoints OK")
