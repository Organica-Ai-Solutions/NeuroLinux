#!/usr/bin/env python3
"""
Targeted fix for wave_up and inspect.
wave_up: arm should be tall + straight up (arm raised high for waving)
inspect: arm should lean forward/down looking at table center
"""
import json, time, urllib.request, base64, os, re

PI  = "http://192.168.1.163:8085"
R2  = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos"

def move(positions, dur=1300):
    body = {"positions": {str(k): v for k, v in positions.items()}, "duration_ms": dur}
    req  = urllib.request.Request(f"{PI}/arm/group_move",
           data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=8).read()).get("ok", False)
    except Exception as e:
        print(f"  ERROR: {e}"); return False

def home():
    move({1:500, 2:500, 3:400, 4:500, 5:400, 6:350}, dur=1000)
    time.sleep(1.5)

def snap(label):
    r = json.loads(urllib.request.urlopen(f"{PI}/camera/snapshot", timeout=8).read())
    img = r.get("image_base64","")
    if img:
        path = os.path.join(OUT, f"fix_{label}.jpg")
        with open(path,"wb") as f: f.write(base64.b64decode(img))
        print(f"    saved fix_{label}.jpg")
    return img

def score(img, pose_name):
    body = {
        "query": f"Rate 0.0-1.0: does the robotic arm look like a good '{pose_name}' pose? "
                 f"For wave_up: arm should point straight UP, tall. "
                 f"For inspect: arm should lean FORWARD looking down at table. "
                 f"Reply with ONLY a decimal number.",
        "image_base64": img, "max_tokens": 8, "use_think": False,
    }
    req = urllib.request.Request(f"{R2}/reason",
          data=json.dumps(body).encode(), headers={"Content-Type":"application/json"})
    try:
        text = json.loads(urllib.request.urlopen(req, timeout=14).read()).get("response","0")
        m = re.search(r'(\d+\.\d+|\d+)', text)
        return float(m.group(1)) if m else 0.0
    except: return 0.0

# ── wave_up candidates: arm needs to be TALL pointing UP ──────────────────────
# Key insight: s2=shoulder, s3=elbow.
# s2 small = shoulder tilted forward (arm comes up)
# s3 large = elbow bent (arm points up)
# s2=800 was WRONG (shoulder tilted way back = arm falls horizontal)
WAVE_UP_CANDIDATES = [
    ("A", {1:500, 2:400, 3:600, 4:500, 5:300, 6:350}),  # shoulder forward, elbow up
    ("B", {1:500, 2:350, 3:650, 4:500, 5:250, 6:350}),  # more forward
    ("C", {1:500, 2:450, 3:550, 4:500, 5:300, 6:350}),  # medium
    ("D", {1:500, 2:300, 3:700, 4:500, 5:200, 6:350}),  # very forward, arm up high
    ("E", {1:500, 2:500, 3:500, 4:500, 5:200, 6:350}),  # neutral shoulder, elbow mid
]

# ── inspect candidates: arm leans forward looking at table ────────────────────
INSPECT_CANDIDATES = [
    ("A", {1:500, 2:300, 3:700, 4:500, 5:600, 6:350}),  # lean forward, wrist down
    ("B", {1:500, 2:350, 3:600, 4:500, 5:550, 6:350}),  # slight forward lean
    ("C", {1:500, 2:400, 3:550, 4:500, 5:500, 6:350}),  # medium
    ("D", {1:500, 2:450, 3:500, 4:500, 5:450, 6:350}),  # less forward
    ("E", {1:500, 2:300, 3:650, 4:500, 5:650, 6:350}),  # most forward, wrist down
]

best = {}

for pose_name, candidates in [("wave_up", WAVE_UP_CANDIDATES), ("inspect", INSPECT_CANDIDATES)]:
    print(f"\n{'='*50}  {pose_name}")
    top_score, top_label, top_pos = -1, "?", {}
    for label, pos in candidates:
        home()
        print(f"  [{label}] {pos}")
        ok = move(pos, dur=1300)
        if not ok:
            print(f"  [{label}] FAILED"); continue
        time.sleep(2.0)
        img = snap(f"{pose_name}_{label}")
        if not img: continue
        sc = score(img, pose_name)
        print(f"  [{label}] score={sc:.2f}")
        if sc > top_score:
            top_score, top_label, top_pos = sc, label, pos
    best[pose_name] = (top_label, top_score, top_pos)
    print(f"  WINNER [{top_label}] score={top_score:.2f}  {top_pos}")

home()

print("\n" + "="*60)
print("PASTE INTO neurolinux_agent_read.py:")
for name, (lbl, sc, pos) in best.items():
    s = ", ".join(f"{k}: {v}" for k,v in sorted(pos.items()))
    print(f'    "{name}": {{{s}}},  # score={sc:.2f}')
