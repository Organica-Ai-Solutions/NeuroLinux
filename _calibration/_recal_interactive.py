"""
Interactive arm recalibration.
Run this, it moves arm to each pose and waits for you to confirm or adjust.
Type servo adjustments like: s2+20  s5-30  ok  skip  done
"""
import urllib.request, json, time, sys

PI = "http://192.168.1.163:8085"

def mv(pos, d=1200):
    b = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": d}).encode()
    urllib.request.urlopen(
        urllib.request.Request(PI + "/arm/group_move", data=b,
                               headers={"Content-Type": "application/json"}), timeout=8)

def go_home():
    mv({1:500, 2:790, 3:150, 4:500, 5:180, 6:350}, 1200)
    time.sleep(2.0)

# Starting poses to calibrate
POSES = {
    "pick_table":  {1:500, 2:300, 3:750, 4:500, 5:700, 6:100},
    "place_bin":   {1:200, 2:350, 3:650, 4:350, 5:600, 6:100},
    "inspect":     {1:500, 2:300, 3:650, 4:500, 5:600, 6:350},
    "wave_up":     {1:500, 2:400, 3:600, 4:500, 5:300, 6:350},
    "wave_side":   {1:700, 2:650, 3:350, 4:500, 5:300, 6:350},
}

calibrated = {}

print("=== INTERACTIVE RECALIBRATION ===")
print("Commands: s2+20  s3-30  s1=450  ok  skip  home  quit")
print()

for pose_name, pose in POSES.items():
    current = dict(pose)
    print(f"\n--- POSE: {pose_name} ---")
    print(f"  Values: {current}")

    go_home()
    print("  Moving to pose...")
    mv(current, 1400)
    time.sleep(2.5)

    while True:
        try:
            cmd = input(f"  [{pose_name}] > ").strip().lower()
        except EOFError:
            cmd = "skip"

        if cmd == "ok":
            calibrated[pose_name] = dict(current)
            print(f"  SAVED: {pose_name} = {current}")
            go_home()
            break

        elif cmd == "skip":
            print(f"  Skipped {pose_name}")
            go_home()
            break

        elif cmd == "home":
            go_home()
            print("  At home")

        elif cmd == "quit" or cmd == "done":
            print("Stopping calibration")
            go_home()
            # Print results and exit
            print("\n=== CALIBRATED POSITIONS ===")
            for k, v in calibrated.items():
                print(f'  "{k}": {v},')
            sys.exit(0)

        elif cmd.startswith("s") and ("+") in cmd or ("-") in cmd or ("=") in cmd:
            try:
                import re
                m = re.match(r"s(\d+)([+\-=])(\d+)", cmd)
                if m:
                    sid = int(m.group(1))
                    op  = m.group(2)
                    val = int(m.group(3))
                    if op == "+":
                        current[sid] = current.get(sid, 500) + val
                    elif op == "-":
                        current[sid] = current.get(sid, 500) - val
                    elif op == "=":
                        current[sid] = val
                    current[sid] = max(0, min(1000, current[sid]))
                    print(f"  s{sid} -> {current[sid]}  | all: {current}")
                    mv(current, 600)
                    time.sleep(1.2)
                else:
                    print("  Bad format. Try: s2+20 or s5=680")
            except Exception as e:
                print(f"  Error: {e}")
        else:
            print("  Unknown. Try: s2+20  ok  skip  home  quit")

print("\n=== FINAL CALIBRATED POSITIONS ===")
for k, v in calibrated.items():
    print(f'    "{k}": {v},')

if calibrated:
    print("\nCopy these into neurolinux_agent_read.py NAMED_POSITIONS")
