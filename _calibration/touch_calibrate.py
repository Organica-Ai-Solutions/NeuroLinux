"""
Interactive touch calibration for xArm.
Run this script, then physically watch the arm and adjust each servo
until the gripper touches the target. Press ENTER to save each pose.

Usage: python touch_calibrate.py
"""
import urllib.request, json, time, sys

PI = "http://192.168.1.163:8085"
POSES_TO_CALIBRATE = ["pick_blue", "pick_yellow", "pick_green", "place_bin"]

def mv(positions, dur=1500):
    b = json.dumps({"positions": {str(k): v for k, v in positions.items()},
                    "duration_ms": dur}).encode()
    try:
        urllib.request.urlopen(
            urllib.request.Request(PI + "/arm/group_move", data=b,
                                   headers={"Content-Type": "application/json"}),
            timeout=8)
    except Exception as e:
        print(f"  move error: {e}")

def snap_and_save(name):
    import base64, os
    out = r"C:\Users\DiegoTorres\Desktop\calib_photos\touch_cal"
    os.makedirs(out, exist_ok=True)
    for _ in range(10):
        try:
            r = json.loads(urllib.request.urlopen(PI + "/camera/snapshot", timeout=4).read())
            img = r.get("image_base64", "")
            b = base64.b64decode(img) if img else b""
            if len(b) > 20000:
                open(out + f"/{name}.jpg", "wb").write(b)
                return
        except: pass
        time.sleep(0.3)

HOME = {5: 500, 4: 500, 3: 500, 2: 500, 1: 350, 6: 500}
saved_poses = {}

print("=" * 60)
print("xArm Touch Calibration")
print("=" * 60)
print("Controls: type a servo value and press ENTER to move it")
print("  's1 200'  → move servo 1 to 200")
print("  'home'    → return to home position")
print("  'save'    → save current pose for this target")
print("  'skip'    → skip this target")
print("  'show'    → print current servo values")
print()

# Check Pi is up
try:
    r = json.loads(urllib.request.urlopen(PI + "/health", timeout=5).read())
    print(f"Pi agent: UP  sim={r.get('xarm_simulation')}  cam={r.get('camera')}")
except Exception as e:
    print(f"Pi agent: UNREACHABLE ({e})")
    sys.exit(1)

print()

for pose_name in POSES_TO_CALIBRATE:
    print(f"\n{'='*60}")
    print(f"CALIBRATING: {pose_name.upper()}")
    if "blue" in pose_name:
        print("  Target: blue lighter (Left side)")
    elif "yellow" in pose_name:
        print("  Target: yellow lighter (Back/center)")
    elif "green" in pose_name:
        print("  Target: green lighter (Right side)")
    elif "place" in pose_name:
        print("  Target: drop zone (clear area, not on any lighter)")
    print("  Gripper will be OPEN (s1=100) for pick poses")
    print()

    # Start from home
    print("Moving to HOME...")
    mv(HOME, 1500)
    time.sleep(2.5)

    # Current working pose starts from home
    current = dict(HOME)
    current[1] = 100  # open gripper for pick poses

    # Apply current
    mv(current, 1000)
    time.sleep(1.5)

    while True:
        print(f"  Current: s1={current[1]} s2={current[2]} s3={current[3]} s4={current[4]} s5={current[5]} s6={current[6]}")
        cmd = input("  > ").strip().lower()

        if cmd == "save":
            saved_poses[pose_name] = dict(current)
            snap_and_save(pose_name)
            print(f"  ✅ SAVED {pose_name}: {current}")
            break

        elif cmd == "skip":
            print(f"  Skipping {pose_name}")
            break

        elif cmd == "home":
            current = dict(HOME)
            current[1] = 100
            mv(current, 1500)
            time.sleep(2)

        elif cmd == "show":
            pass  # printed at top of loop

        elif cmd.startswith("s") and len(cmd.split()) == 2:
            try:
                parts = cmd.split()
                sid = int(parts[0][1:])
                val = int(parts[1])
                if sid not in range(1, 7):
                    print("  Servo ID must be 1-6")
                    continue
                if not 0 <= val <= 1000:
                    print("  Value must be 0-1000")
                    continue
                current[sid] = val
                mv(current, 800)
                time.sleep(1.2)
            except ValueError:
                print("  Format: s<id> <value>  e.g. 's4 200'")

        elif cmd == "":
            pass

        else:
            print("  Unknown command. Try: s4 200 | home | save | skip | show")

# Summary
print("\n" + "=" * 60)
print("CALIBRATION COMPLETE")
print("=" * 60)
for name, pos in saved_poses.items():
    print(f"  {name}: {pos}")

if saved_poses:
    print("\nPush these to NAMED_POSITIONS in neurolinux_agent_read.py:")
    for name, pos in saved_poses.items():
        vals = ", ".join(f"{k}: {pos[k]}" for k in sorted(pos.keys()))
        print(f'    "{name}": {{{vals}}},')

    # Save to JSON for reference
    import os
    out_file = r"C:\Users\DiegoTorres\Desktop\touch_poses_result.json"
    with open(out_file, "w") as f:
        json.dump(saved_poses, f, indent=2)
    print(f"\nSaved to: {out_file}")
