"""
Save verified touch poses to Pi agent.
Overwrites pick_blue/pick_yellow/pick_green/place_bin with IK-verified positions.

Color S2 offsets (base pan, 500=center):
  blue   → S2=460 (slightly left of center on table)
  yellow → S2=500 (center)
  green  → S2=540 (slightly right)

Run from Windows:  python save_touch_poses.py
"""
import urllib.request, json, time

PI = "http://192.168.1.163:8085"

def api(path, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        PI + path, data=data,
        headers={"Content-Type": "application/json"} if data else {}
    )
    req.get_method = lambda: method
    r = urllib.request.urlopen(req, timeout=15)
    return json.loads(r.read())

def move_and_save(positions, name, dur=1200):
    """Move to positions, wait, then save touch pose."""
    print(f"\n  Moving to '{name}'...")
    api("/arm/group_move", "POST", {
        "positions": {str(k): v for k, v in positions.items()},
        "duration_ms": dur
    })
    time.sleep(dur / 1000 + 0.5)
    result = api("/arm/save_touch_pose", "POST", {"name": name})
    if result.get("error"):
        print(f"  ERROR saving '{name}': {result['error']}")
    else:
        print(f"  SAVED '{name}': {result.get('positions')}")
    return result

# ── Verified IK positions (confirmed 2026-02-27) ──────────────────────────────
HOME   = {1:100, 2:500, 3:310, 4:870, 5:680, 6:500}

# PICK base: lower arm to z=1.5cm (verified working pick height)
PICK_BASE   = {1:100, 3:142, 4:856, 5:430, 6:500}

# Color-specific S2 (base pan): adjust if your table layout differs
PICK_BLUE   = {**PICK_BASE, 2:460}   # blue lighter: slightly left
PICK_YELLOW = {**PICK_BASE, 2:500}   # yellow cup: center
PICK_GREEN  = {**PICK_BASE, 2:540}   # green object: slightly right

# PLACE in bin (left 90°, verified 2026-02-27)
PLACE_BIN   = {1:700, 2:500, 3:220, 4:827, 5:425, 6:875}

print("=" * 55)
print("  Save Touch Poses  —  NeuroLinux xArm")
print("=" * 55)
print("Will save: pick_blue, pick_yellow, pick_green, place_bin")
print("Based on verified IK positions.")
print()

# Check connectivity
h = api("/health")
print(f"Agent: {h.get('status')}  sim={h.get('xarm_simulation')}  cam={h.get('camera')}")
if h.get("status") != "ok":
    print("Agent not reachable — aborting")
    import sys; sys.exit(1)

input("\nPress Enter to start (arm will move) > ")

# 1. HOME first
print("\n[0] Going HOME...")
api("/arm/group_move", "POST", {"positions": {str(k): v for k, v in HOME.items()}, "duration_ms": 1500})
time.sleep(2.0)

# 2. Save pick_blue
move_and_save(PICK_BLUE,   "pick_blue")
time.sleep(0.3)
api("/arm/group_move", "POST", {"positions": {str(k): v for k, v in HOME.items()}, "duration_ms": 1000})
time.sleep(1.2)

# 3. Save pick_yellow
move_and_save(PICK_YELLOW, "pick_yellow")
time.sleep(0.3)
api("/arm/group_move", "POST", {"positions": {str(k): v for k, v in HOME.items()}, "duration_ms": 1000})
time.sleep(1.2)

# 4. Save pick_green
move_and_save(PICK_GREEN,  "pick_green")
time.sleep(0.3)
api("/arm/group_move", "POST", {"positions": {str(k): v for k, v in HOME.items()}, "duration_ms": 1000})
time.sleep(1.2)

# 5. Save place_bin
move_and_save(PLACE_BIN,   "place_bin")
time.sleep(0.3)

# Return home
print("\n[5] Returning HOME...")
api("/arm/group_move", "POST", {"positions": {str(k): v for k, v in HOME.items()}, "duration_ms": 1200})
time.sleep(1.5)

# Show all poses
print("\n" + "=" * 55)
print("  All saved touch poses:")
result = api("/arm/touch_poses")
for name, pos in result.get("poses", {}).items():
    if not name.startswith("_"):
        s = " ".join(f"s{k}:{pos[k]}" for k in sorted(pos.keys()) if k != "_saved_at")
        print(f"  {name:20s}: {s}")
print("=" * 55)
print("\nDone! Run do_all.py to fine-tune any position by hand.")
