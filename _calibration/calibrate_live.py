#!/usr/bin/env python3
"""
Live calibration tool — jog arm to each position, confirm, save.
Run this on the PC. It talks to the Pi agent at 192.168.1.163:8085.

Usage:
  python calibrate_live.py

For each position:
  - ARM moves to current saved values
  - You type servo adjustments like:  2=650  or  2=650 3=400 5=500
  - Type 'ok' to confirm and move to next position
  - Type 'snap' to take a photo and print the pixel coords R2 sees
  - Type 'skip' to keep current values unchanged
  - Type 'quit' to save and exit

At the end, prints the new NAMED_POSITIONS dict to paste into the agent.
"""
import json, time, sys
import urllib.request, urllib.parse

PI = "http://192.168.1.163:8085"
R2 = "http://192.168.1.160:8101"

def get(url, t=8):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

def post(url, body={}, t=10):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=t)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

def move(servos: dict, dur=1200):
    """Move specific servos. servos = {1:500, 2:650, ...}"""
    # Convert int keys to str for GroupMoveRequest
    return post(f"{PI}/arm/group_move", {"positions": {str(k): v for k,v in servos.items()}, "duration_ms": dur})

def move_named(name: str):
    return post(f"{PI}/arm/named/{name}", {})

def snap_and_r2(query: str) -> str:
    """Take snapshot, ask R2, return response."""
    s = get(f"{PI}/camera/snapshot", t=6)
    img = s.get("image_base64", "")
    if not img:
        return "NO IMAGE"
    body = {"query": query, "image_base64": img, "max_tokens": 60, "use_think": False}
    r = post(f"{R2}/reason", body, t=12)
    return r.get("response", str(r))[:200]

# Starting values — current NAMED_POSITIONS from agent
POSITIONS = {
    "home":          {1:500, 2:500, 3:500, 4:500, 5:500, 6:350},
    "wave_up":       {1:500, 2:200, 3:800, 4:500, 5:150, 6:350},
    "wave_side":     {1:750, 2:200, 3:800, 4:650, 5:150, 6:350},
    "inspect":       {1:500, 2:380, 3:500, 4:500, 5:200, 6:350},
    "pick_table":    {1:500, 2:200, 3:820, 4:500, 5:750, 6:100},
    "reach_forward": {1:500, 2:250, 3:750, 4:500, 5:600, 6:350},
    "reach_left":    {1:150, 2:280, 3:720, 4:300, 5:580, 6:350},
    "reach_right":   {1:850, 2:280, 3:720, 4:700, 5:580, 6:350},
    "place_bin":     {1:800, 2:280, 3:720, 4:650, 5:580, 6:100},
    "ready":         {1:500, 2:650, 3:350, 4:500, 5:400, 6:350},
}

# Servo guide
SERVO_GUIDE = {
    1: "BASE rotation  (0=full-left  500=center  1000=full-right)",
    2: "SHOULDER       (100=forward/down  500=upright  900=back)",
    3: "ELBOW          (100=bent-back  500=straight  900=bent-forward)",
    4: "WRIST ROTATION (0=CCW  500=center  1000=CW)",
    5: "WRIST UP/DOWN  (100=up  500=mid  900=down)",
    6: "GRIPPER        (100=OPEN  550=CLOSED)",
}

POSITION_GOAL = {
    "home":          "Arm standing upright, tall, gripper pointing UP at ceiling",
    "wave_up":       "Arm raised HIGH, gripper pointing UP — like raising hand to wave",
    "wave_side":     "Arm raised and tilted RIGHT, gripper still UP — mid-wave position",
    "inspect":       "Arm slightly bent, gripper pointing DOWN at table center",
    "pick_table":    "Arm reaching DOWN to table surface, gripper pointing straight down",
    "reach_forward": "Arm extended TOWARD camera, horizontal, gripper forward",
    "reach_left":    "Arm extended to the LEFT, horizontal",
    "reach_right":   "Arm extended to the RIGHT, horizontal",
    "place_bin":     "Arm extended LEFT and slightly down, over the bin",
    "ready":         "Arm in neutral ready position, gripper slightly forward",
}

print("=" * 60)
print("  LIVE ARM CALIBRATION TOOL")
print("  Pi: " + PI)
print("=" * 60)
print()
print("SERVO GUIDE:")
for sid, desc in SERVO_GUIDE.items():
    print(f"  Servo {sid}: {desc}")
print()
print("COMMANDS:")
print("  2=650 5=400     — move servo 2 to 650 and servo 5 to 400")
print("  ok              — confirm this position, move to next")
print("  snap            — take photo + ask R2 what it sees")
print("  reset           — reset to original values for this position")
print("  skip            — keep original values, move to next")
print("  quit            — save all and exit")
print()

# Check connectivity
h = get(f"{PI}/health", t=5)
if "error" in h:
    print(f"ERROR: Cannot reach Pi at {PI}: {h['error']}")
    sys.exit(1)
print(f"✅ Agent: sim={h.get('xarm_simulation')} cam={h.get('camera')}")
print()

new_positions = {}
order = ["home","wave_up","wave_side","inspect","pick_table","reach_forward","reach_left","reach_right","place_bin","ready"]

for pos_name in order:
    orig = POSITIONS[pos_name].copy()
    current = orig.copy()
    goal = POSITION_GOAL.get(pos_name, "")

    print(f"\n{'='*60}")
    print(f"  POSITION: {pos_name.upper()}")
    print(f"  GOAL: {goal}")
    print(f"  CURRENT SERVOS: {current}")
    print(f"{'='*60}")

    # Move to current position
    move(current, dur=1500)
    time.sleep(1.8)

    while True:
        try:
            cmd = input(f"  [{pos_name}] > ").strip().lower()
        except (KeyboardInterrupt, EOFError):
            cmd = "quit"

        if cmd == "ok":
            new_positions[pos_name] = current
            print(f"  ✅ Saved: {current}")
            break

        elif cmd == "skip":
            new_positions[pos_name] = orig
            print(f"  ⏭  Kept original: {orig}")
            break

        elif cmd == "quit":
            # Save what we have and exit
            new_positions[pos_name] = current
            for remaining in order:
                if remaining not in new_positions:
                    new_positions[remaining] = POSITIONS[remaining]
            print("\n\nSaving and exiting...\n")
            print_result(new_positions)
            sys.exit(0)

        elif cmd == "reset":
            current = orig.copy()
            move(current, dur=1000)
            time.sleep(1.2)
            print(f"  Reset to: {current}")

        elif cmd == "snap":
            print("  Taking snapshot + asking R2...")
            r2_query = (
                f"xArm 6DOF robot on table. Camera faces arm from front. "
                f"Is the arm in a good '{pos_name}' position? "
                f"Describe what you see in one sentence."
            )
            resp = snap_and_r2(r2_query)
            print(f"  R2: {resp}")

        elif "=" in cmd:
            # Parse servo adjustments: "2=650 5=400"
            try:
                parts = cmd.split()
                changes = {}
                for p in parts:
                    if "=" in p:
                        sid_str, val_str = p.split("=")
                        sid = int(sid_str.strip())
                        val = int(val_str.strip())
                        if sid < 1 or sid > 6:
                            print(f"  Invalid servo ID: {sid} (must be 1-6)")
                            continue
                        if val < 0 or val > 1000:
                            print(f"  Invalid value: {val} (must be 0-1000)")
                            continue
                        changes[sid] = val
                if changes:
                    current.update(changes)
                    print(f"  Moving: {changes}  →  current={current}")
                    move(changes, dur=800)
                    time.sleep(1.0)
            except Exception as e:
                print(f"  Parse error: {e}  (format: 2=650 or 2=650 5=400)")
        else:
            print("  Unknown command. Use: 2=650  ok  snap  reset  skip  quit")

def print_result(positions):
    print("\n" + "="*60)
    print("  FINAL CALIBRATED POSITIONS")
    print("  Paste into neurolinux_agent_read.py NAMED_POSITIONS dict:")
    print("="*60)
    print("\nNAMED_POSITIONS = {")
    for name, servos in positions.items():
        srv_str = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
        print(f'    "{name}": {{{srv_str}}},')
    # Keep grip_open/grip_close/park unchanged
    print('    "grip_open":     {6: 100},')
    print('    "grip_close":    {6: 550},')
    print('    "park":          {1: 500, 2: 850, 3: 150, 4: 500, 5: 200, 6: 350},')
    print("}")

# Final print at end of full loop
print_result(new_positions)
print("\n✅ Calibration complete. Paste the above into neurolinux_agent_read.py")
print("   Then run: python push_both.py")
