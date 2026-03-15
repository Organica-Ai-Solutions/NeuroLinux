"""
fix_grip_transit.py — Fix the pick-and-place gripper drop bug.

THE PROBLEM:
  After gripping (S1=550), the arm transits via home (S1=350 = half-open),
  which can drop the object before reaching the bin.

THE FIX:
  Save two new named positions that maintain grip (S1=550) through transit:
  - "lift_grip":     same as inspect  but S1=550 (arm lifted, grip closed)
  - "place_closed":  same as place_bin but S1=550 (at bin, grip still closed)

IMPROVED SEQUENCE:
  open_gripper  -> pick_table -> close_gripper ->
  lift_grip (S1=550) -> place_closed (S1=550) -> open_gripper -> home

RUN:  python fix_grip_transit.py
"""
import requests, json, time, sys

AGENT = "http://192.168.1.163:8085"

# Current verified positions (from read_named_positions.py)
INSPECT   = {'1': 500, '2': 625, '3': 485, '4': 500, '5': 335, '6': 500}
PLACE_BIN = {'1': 100, '2': 370, '3': 720, '4': 380, '5': 680, '6': 240}
HOME      = {'1': 350, '2': 500, '3': 500, '4': 500, '5': 500, '6': 500}
PICK_TABLE= {'1': 500, '2': 258, '3': 733, '4': 500, '5': 850, '6': 500}

# ── New positions with grip maintained (S1=550) ────────────────────────────────
LIFT_GRIP = {**INSPECT,   '1': 550}   # same as inspect, grip closed
PLACE_CLOSED = {**PLACE_BIN, '1': 550}   # same as place_bin, grip closed

def call(ep, data=None, t=15):
    r = requests.post(f"{AGENT}{ep}", json=data or {}, timeout=t)
    return r.json()

def move(pos, ms=1800):
    return call('/arm/group_move',
                {'positions': {str(k): v for k,v in pos.items()}, 'duration_ms': ms})

def pos_str():
    r = requests.get(f"{AGENT}/arm/status", timeout=6)
    p = r.json().get('positions', {})
    return "  ".join(f"S{k}:{int(p.get(str(k),0)):3d}" for k in "123456")

# ── Save new positions via save_touch_pose ─────────────────────────────────────
print("=== FIX GRIP TRANSIT ===\n")

print("Saving 'lift_grip' position (inspect height, grip CLOSED)...")
print(f"  Values: {LIFT_GRIP}")
r = call('/arm/save_touch_pose', {'name': 'lift_grip', 'positions': {str(k): v for k,v in LIFT_GRIP.items()}})
print(f"  Result: {r}")

print("\nSaving 'place_closed' position (at bin, grip CLOSED)...")
print(f"  Values: {PLACE_CLOSED}")
r = call('/arm/save_touch_pose', {'name': 'place_closed', 'positions': {str(k): v for k,v in PLACE_CLOSED.items()}})
print(f"  Result: {r}")

# ── Verify the saved positions ─────────────────────────────────────────────────
print("\nVerifying saved touch poses...")
r = requests.get(f"{AGENT}/arm/touch_poses", timeout=8)
poses = r.json().get('poses', {})
print(f"  Touch poses: {list(poses.keys())}")
for name in ['lift_grip', 'place_closed']:
    if name in poses:
        print(f"  {name}: {poses[name]}")
    else:
        print(f"  {name}: NOT SAVED (endpoint may not support custom names)")

# ── Test the improved sequence ─────────────────────────────────────────────────
print("\n--- IMPROVED PICK SEQUENCE TEST ---")
print("Place an object on the table at pick position. Press Enter to start.")
input()

print("[1] Home")
call('/arm/home'); time.sleep(2.0)
print(f"     {pos_str()}")

print("[2] Open gripper (S1=100)")
move({'1': 100, '2': 500, '3': 500, '4': 500, '5': 500, '6': 500}); time.sleep(1.2)
print(f"     {pos_str()}")

print("[3] Inspect (see workspace)")
move(INSPECT); time.sleep(2.2)
print(f"     {pos_str()}")

print("[4] Pick table (arm descends to object)")
move(PICK_TABLE); time.sleep(2.5)
print(f"     {pos_str()}")
print("     ^ IS GRIPPER AROUND OBJECT? Press Enter to close gripper")
input()

print("[5] CLOSE GRIPPER (S1=550)")
move({'1': 550, '2': 258, '3': 733, '4': 500, '5': 850, '6': 500}); time.sleep(1.5)
print(f"     {pos_str()}")
print("     ^ Gripper should be closed on object")

print("[6] LIFT with grip maintained (S1=550 stays closed)")
move(LIFT_GRIP); time.sleep(2.2)
print(f"     {pos_str()}")
print("     ^ Object should be lifted, S1 should still be ~550")

print("[7] Move to BIN (grip still closed, S1=550)")
move(PLACE_CLOSED); time.sleep(2.5)
print(f"     {pos_str()}")
print("     ^ Arm should be at bin position, S1 still ~550")

print("[8] OPEN GRIPPER (release into bin)")
move({'1': 100, **{k: v for k,v in PLACE_CLOSED.items() if k != '1'}}); time.sleep(1.2)
print(f"     {pos_str()}")

print("[9] Return HOME")
call('/arm/home'); time.sleep(2.0)
print(f"     {pos_str()}")

print("\n=== SEQUENCE DONE ===")
print("Did the arm pick the object and drop it in the bin?")
print()
print("If YES: The improved sequence works! Use tune_pick.py --improved flag")
print("If NO:  Adjust pick height with: python tune_pick.py --s2 <delta>")
print("        (negative = lower arm, positive = raise arm)")
