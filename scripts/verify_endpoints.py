#!/usr/bin/env python3
"""Verify all Cookoff tab endpoints against live Pi."""
import paramiko, json, sys

HOST = "neurolinux.local"
USER = "pi"
PASS = "neurolinux"
BASE = "http://localhost:8085"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=15)

def curl(method, path, body=None, timeout=30):
    if body:
        body_json = json.dumps(body).replace('"', '\\"')
        cmd = f'curl -s -X {method} -H "Content-Type: application/json" -d "{body_json}" --max-time {timeout} {BASE}{path}'
    else:
        cmd = f'curl -s -X {method} --max-time {timeout} {BASE}{path}'
    _, o, e = c.exec_command(cmd)
    raw = o.read().decode().strip()
    try:
        return json.loads(raw)
    except Exception:
        return {"_raw": raw[:200]}

def check(label, method, path, body=None, expect_keys=None, timeout=30):
    print(f"\n{'─'*60}")
    print(f"  {method} {path}")
    try:
        r = curl(method, path, body, timeout)
        ok = True
        if expect_keys:
            missing = [k for k in expect_keys if k not in r]
            if missing:
                ok = False
                print(f"  ❌ MISSING KEYS: {missing}")
        if "_raw" in r:
            print(f"  ⚠  RAW: {r['_raw']}")
        elif r.get("error") or r.get("detail"):
            print(f"  ⚠  {r.get('error') or r.get('detail')}")
        else:
            # Print a compact summary
            summary = {k: v for k, v in r.items()
                       if k not in ("image_b64", "image_base64", "history", "agent_plan")
                       and not isinstance(v, (list, dict)) or k in ("ok", "mode", "status")}
            print(f"  {'✅' if ok else '❌'} {json.dumps(summary, default=str)[:200]}")
        return ok
    except Exception as e:
        print(f"  ❌ EXCEPTION: {e}")
        return False

results = []

# ── Core health ───────────────────────────────────────────────────────────────
results.append(check("health",          "GET",  "/health",          expect_keys=["status","version","camera"]))
results.append(check("cookoff/status",  "GET",  "/cookoff/status",  expect_keys=["mode","live_active","agent_active"]))

# ── Camera ────────────────────────────────────────────────────────────────────
results.append(check("camera/info",     "GET",  "/camera/info",     expect_keys=["available"]))
results.append(check("camera/snapshot.json", "GET", "/camera/snapshot.json", expect_keys=["ok","image_base64"]))

# ── xArm ─────────────────────────────────────────────────────────────────────
results.append(check("xarm/status",     "GET",  "/xarm/status",     expect_keys=["connected"]))

# ── NIS probe ─────────────────────────────────────────────────────────────────
results.append(check("system/nis/probe","GET",  "/system/nis/probe",expect_keys=["url","reachable"], timeout=10))

# ── Cookoff demo endpoints (require camera + NIS/H100) ───────────────────────
results.append(check("cookoff/cosmos/reason",    "POST", "/cookoff/cosmos/reason",
               body={}, expect_keys=["ok"], timeout=30))

results.append(check("cookoff/cosmos/trajectory","POST", "/cookoff/cosmos/trajectory",
               body={"task": "pick up the nearest object"}, expect_keys=["ok"], timeout=30))

results.append(check("cookoff/cosmos/goal-verify","POST", "/cookoff/cosmos/goal-verify",
               body={"goal": "pick up the red block"}, expect_keys=["ok"], timeout=30))

results.append(check("cookoff/cosmos/plausibility","POST", "/cookoff/cosmos/plausibility",
               body={"description": "robot arm picks up a 500g block"}, expect_keys=["ok"], timeout=35))

results.append(check("cookoff/cosmos/plan",      "POST", "/cookoff/cosmos/plan",
               body={"goal": "pick and place the nearest object"}, expect_keys=["ok"], timeout=30))

# ── Agent ─────────────────────────────────────────────────────────────────────
results.append(check("cookoff/agent/history","GET", "/cookoff/agent/history", expect_keys=["history"]))
results.append(check("cookoff/live/history", "GET", "/cookoff/live/history",  expect_keys=["history"]))

c.close()

passed = sum(results)
total  = len(results)
print(f"\n{'='*60}")
print(f"  RESULTS: {passed}/{total} passed")
print(f"{'='*60}")
sys.exit(0 if passed == total else 1)
