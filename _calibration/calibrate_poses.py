#!/usr/bin/env python3
"""
Direct pose calibration — moves arm to each pose, snaps photo, prints result.
Tries multiple servo value candidates and picks the one R2 scores highest.
Run this, watch the arm, note which look good, then we patch.
"""
import json, time, urllib.request, base64, os

PI   = "http://192.168.1.163:8085"
R2   = "http://192.168.1.160:8101"
DATA = r"C:\Users\DiegoTorres\Desktop\calib_photos"
os.makedirs(DATA, exist_ok=True)

LIMITS = {1:(0,1000), 2:(100,900), 3:(100,900), 4:(100,900), 5:(100,900), 6:(100,600)}

def clamp(p):
    return {k: max(LIMITS.get(k,(0,1000))[0], min(LIMITS.get(k,(0,1000))[1], v))
            for k,v in p.items()}

def move(positions, dur=1400):
    body = {"positions": {str(k):v for k,v in clamp(positions).items()}, "duration_ms": dur}
    req  = urllib.request.Request(f"{PI}/arm/group_move",
           data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=8).read())
        return r.get("ok", False)
    except Exception as e:
        print(f"  ERROR: {e}")
        return False

def snap():
    try:
        r = json.loads(urllib.request.urlopen(f"{PI}/camera/snapshot", timeout=8).read())
        return r.get("image_base64","")
    except:
        return ""

def score(img_b64, pose_name):
    """Ask R2 how well the arm matches the intended pose."""
    body = {
        "query": f"Rate 0.0-1.0: does the robot arm look like a good '{pose_name}' pose? "
                 f"Reply with just a number like 0.85",
        "image_base64": img_b64,
        "max_tokens": 10,
        "use_think": False,
    }
    req = urllib.request.Request(f"{R2}/reason",
          data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    try:
        resp = json.loads(urllib.request.urlopen(req, timeout=14).read())
        text = resp.get("response","0")
        import re
        m = re.search(r'(\d+\.\d+|\d+)', text)
        return float(m.group(1)) if m else 0.0
    except:
        return 0.0

def home():
    move({1:500, 2:500, 3:400, 4:500, 5:400, 6:350})
    time.sleep(1.5)

# ── Candidate poses to test ───────────────────────────────────────────────────
# Each entry: (pose_name, [list of candidate servo dicts to try])
# We'll move to each candidate, snap, score, and print the winner.

CANDIDATES = {
    # wave_up: arm should be raised high, pointing up — good wave position
    # s2=shoulder back, s3=elbow up, s5=wrist angle
    "wave_up": [
        {1:500, 2:750, 3:250, 4:500, 5:300, 6:350},  # A: high
        {1:500, 2:700, 3:300, 4:500, 5:250, 6:350},  # B: medium-high
        {1:500, 2:650, 3:350, 4:500, 5:300, 6:350},  # C: medium
        {1:500, 2:800, 3:200, 4:500, 5:250, 6:350},  # D: very high
    ],
    # wave_side: arm swings to the side during wave
    "wave_side": [
        {1:700, 2:700, 3:300, 4:500, 5:300, 6:350},  # A: right side, high
        {1:300, 2:700, 3:300, 4:500, 5:300, 6:350},  # B: left side, high
        {1:700, 2:650, 3:350, 4:500, 5:300, 6:350},  # C: right side, medium
        {1:650, 2:750, 3:250, 4:500, 5:300, 6:350},  # D: slight right, high
    ],
    # inspect: arm looks down at table center
    "inspect": [
        {1:500, 2:550, 3:450, 4:500, 5:300, 6:350},  # A
        {1:500, 2:500, 3:500, 4:500, 5:350, 6:350},  # B
        {1:500, 2:600, 3:400, 4:500, 5:250, 6:350},  # C
        {1:500, 2:650, 3:350, 4:500, 5:200, 6:350},  # D: current
    ],
    # place_bin: arm reaches to drop zone
    "place_bin": [
        {1:200, 2:400, 3:600, 4:350, 5:550, 6:100},  # A
        {1:200, 2:350, 3:650, 4:350, 5:600, 6:100},  # B
        {1:150, 2:380, 3:620, 4:350, 5:580, 6:100},  # C
        {1:250, 2:380, 3:600, 4:400, 5:560, 6:100},  # D
    ],
    # reach_right: arm reaches to the right side
    "reach_right": [
        {1:850, 2:400, 3:600, 4:650, 5:500, 6:350},  # A
        {1:800, 2:380, 3:620, 4:650, 5:520, 6:350},  # B
        {1:850, 2:350, 3:650, 4:700, 5:550, 6:350},  # C
        {1:800, 2:420, 3:580, 4:600, 5:500, 6:350},  # D
    ],
}

results = {}

for pose_name, candidates in CANDIDATES.items():
    print(f"\n{'='*50}")
    print(f"Testing: {pose_name}  ({len(candidates)} candidates)")
    print(f"{'='*50}")

    best_score = -1
    best_idx   = 0
    best_pos   = candidates[0]

    for i, pos in enumerate(candidates):
        label = chr(65+i)  # A, B, C, D
        print(f"\n  [{label}] Moving to {pos}...")
        home()
        ok = move(pos, dur=1400)
        if not ok:
            print(f"  [{label}] MOVE FAILED — skipping")
            continue
        time.sleep(1.8)

        img = snap()
        if not img:
            print(f"  [{label}] No snapshot")
            continue

        # Save photo
        path = os.path.join(DATA, f"{pose_name}_{label}.jpg")
        with open(path, "wb") as f:
            f.write(base64.b64decode(img))

        sc = score(img, pose_name)
        print(f"  [{label}] score={sc:.2f}  saved={path.split(chr(92))[-1]}")

        if sc > best_score:
            best_score = sc
            best_idx   = i
            best_pos   = pos

    results[pose_name] = {"pos": best_pos, "score": best_score, "label": chr(65+best_idx)}
    print(f"\n  WINNER: [{chr(65+best_idx)}] score={best_score:.2f}  {best_pos}")
    home()
    time.sleep(1.0)

# ── Summary ───────────────────────────────────────────────────────────────────
print("\n" + "="*60)
print("CALIBRATION RESULTS — best candidates:")
print("="*60)
for name, r in results.items():
    s = ", ".join(f"{k}: {v}" for k,v in sorted(r["pos"].items()))
    print(f'  "{name}": {{{s}}},  # score={r["score"]:.2f} [{r["label"]}]')

print("\nPaste the winners into neurolinux_agent_read.py NAMED_POSITIONS")
print(f"Photos saved to: {DATA}")
