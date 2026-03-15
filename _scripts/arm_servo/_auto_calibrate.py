"""
Automated top-down calibration sweep.
Strategy: move arm to each candidate pose, snap, ask R2 where gripper is
relative to the lighter, score, pick best candidate, update NAMED_POSITIONS.
"""
import urllib.request, json, base64, time, os, re

PI  = "http://192.168.1.163:8085"
R2  = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\auto_cal"
os.makedirs(OUT, exist_ok=True)

HOME = {1:500, 2:790, 3:150, 4:500, 5:180, 6:350}

def move(pos, dur=1400):
    body = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": dur}).encode()
    urllib.request.urlopen(
        urllib.request.Request(PI+"/arm/group_move", data=body,
                               headers={"Content-Type":"application/json"}), timeout=8)

def snap(name=""):
    for _ in range(12):
        try:
            r = json.loads(urllib.request.urlopen(PI+"/camera/snapshot", timeout=6).read())
            img = r.get("image_base64","")
            if len(base64.b64decode(img)) > 50000:
                if name:
                    with open(f"{OUT}/{name}.jpg","wb") as f:
                        f.write(base64.b64decode(img))
                return img
        except: pass
        time.sleep(0.6)
    return ""

def r2q(img, q, tokens=40):
    body = json.dumps({"query":q,"image_base64":img,"max_tokens":tokens,"use_think":False}).encode()
    req = urllib.request.Request(R2+"/reason", data=body, headers={"Content-Type":"application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read()).get("response","")
    except: return ""

def go_home(d=1000):
    move(HOME, d)
    time.sleep(2.5)

def parse_xy(s):
    """Extract first two numbers from R2 response."""
    nums = re.findall(r"\d+", s)
    if len(nums) >= 2:
        return int(nums[0]), int(nums[1])
    return None, None

def dist(x1,y1,x2,y2):
    if None in (x1,y1,x2,y2): return 9999
    return ((x1-x2)**2+(y1-y2)**2)**0.5

print("="*60)
print("AUTO CALIBRATION — TOP-DOWN CAMERA")
print("="*60)

# ── Step 1: Locate lighter from home ───────────────────────────────
print("\n[1] Locating lighter from home...")
go_home()
img_home = snap("cal_home")
lighter_ans = r2q(img_home,
    "Find the single lighter or object on the table closest to the arm base. "
    "Give pixel x,y coordinates. Reply ONLY: x y")
lx, ly = parse_xy(lighter_ans)
print(f"    Lighter at pixel: {lx}, {ly}")

if lx is None:
    # Retry with a different question
    lighter_ans2 = r2q(img_home,
        "What object is on the table? Give its pixel x,y center. Reply: x y")
    lx, ly = parse_xy(lighter_ans2)
    print(f"    Lighter retry: {lx}, {ly}")

# ── Step 2: Sweep pick_table candidates ────────────────────────────
print("\n[2] Sweeping pick_table candidates...")

# Systematic grid: vary s1 (rotation), s2 (shoulder), s3 (elbow), s5 (wrist)
# Based on previous findings: s2~300 s3~750 s5~700 is in the right zone
# Sweep s1 to align X, s5 to align Y/height
candidates = []
sweep = [
    # (s1, s2, s3, s4, s5, label)
    (500, 300, 750, 500, 700, "c1"),
    (460, 300, 750, 500, 700, "c2"),
    (540, 300, 750, 500, 700, "c3"),
    (500, 280, 750, 500, 710, "c4"),
    (500, 260, 750, 500, 720, "c5"),
    (460, 280, 750, 500, 710, "c6"),
    (540, 280, 750, 500, 710, "c7"),
    (500, 300, 780, 500, 720, "c8"),
    (460, 300, 780, 500, 720, "c9"),
    (500, 250, 800, 500, 730, "c10"),
    (460, 250, 800, 500, 730, "c11"),
    (540, 250, 800, 500, 730, "c12"),
]

best_score = 9999
best_pos   = None
best_label = ""

for s1,s2,s3,s4,s5,label in sweep:
    pos = {1:s1, 2:s2, 3:s3, 4:s4, 5:s5, 6:100}
    go_home(600)
    move(pos, 1400)
    time.sleep(4.0)
    img = snap(f"pick_{label}")

    gripper_ans = r2q(img,
        "Where is the robot gripper/claw tip in pixels? Reply ONLY: x y")
    gx, gy = parse_xy(gripper_ans)

    # Score = distance from gripper to lighter
    d = dist(gx, gy, lx, ly)

    print(f"    {label} s1={s1} s2={s2} s3={s3} s5={s5} | gripper={gx},{gy} lighter={lx},{ly} dist={d:.0f}")

    candidates.append({
        "label": label, "pos": pos,
        "gx": gx, "gy": gy, "dist": d
    })

    if d < best_score:
        best_score = d
        best_pos   = dict(pos)
        best_label = label

print(f"\n  Best: {best_label} dist={best_score:.0f}  pos={best_pos}")

# ── Step 3: Fine-tune around best ──────────────────────────────────
print("\n[3] Fine-tuning around best candidate...")
if best_pos:
    s1b = best_pos[1]; s2b = best_pos[2]; s3b = best_pos[3]; s5b = best_pos[5]
    fine = [
        (s1b-20, s2b,    s3b,    s5b,    "f1"),
        (s1b+20, s2b,    s3b,    s5b,    "f2"),
        (s1b,    s2b-20, s3b,    s5b+10, "f3"),
        (s1b,    s2b+20, s3b,    s5b-10, "f4"),
        (s1b,    s2b,    s3b+20, s5b+10, "f5"),
        (s1b,    s2b,    s3b-20, s5b-10, "f6"),
        (s1b-10, s2b-10, s3b+10, s5b+5,  "f7"),
        (s1b+10, s2b-10, s3b+10, s5b+5,  "f8"),
    ]
    for s1,s2,s3,s5,label in fine:
        s1=max(0,min(1000,s1)); s2=max(0,min(1000,s2))
        s3=max(0,min(1000,s3)); s5=max(0,min(1000,s5))
        pos = {1:s1, 2:s2, 3:s3, 4:500, 5:s5, 6:100}
        go_home(600)
        move(pos, 1200)
        time.sleep(3.5)
        img = snap(f"fine_{label}")
        g_ans = r2q(img, "Robot gripper tip pixel? Reply ONLY: x y")
        gx, gy = parse_xy(g_ans)
        d = dist(gx, gy, lx, ly)
        print(f"    {label} s1={s1} s2={s2} s3={s3} s5={s5} | gripper={gx},{gy} dist={d:.0f}")
        if d < best_score:
            best_score = d
            best_pos   = dict(pos)
            best_label = label

print(f"\n  FINAL BEST: {best_label} dist={best_score:.0f}  pos={best_pos}")

# ── Step 4: Update neurolinux_agent_read.py ────────────────────────
print("\n[4] Updating neurolinux_agent_read.py pick_table...")
agent_file = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
with open(agent_file, "r") as f:
    src = f.read()

# Build new pick_table line
new_pick = f'    "pick_table": {{1: {best_pos[1]}, 2: {best_pos[2]}, 3: {best_pos[3]}, 4: 500, 5: {best_pos[5]}, 6: 100}},'
# Replace existing line
import re as _re
src2 = _re.sub(
    r'    "pick_table": \{[^}]+\},',
    new_pick, src)
with open(agent_file, "w") as f:
    f.write(src2)
print(f"    Wrote: {new_pick.strip()}")

# ── Step 5: Push ───────────────────────────────────────────────────
print("\n[5] Pushing to Pi...")
import subprocess
r = subprocess.run(["python", r"C:\Users\DiegoTorres\Desktop\push_both.py"],
                   capture_output=True, text=True, timeout=120)
print(r.stdout[-1500:] if r.stdout else "no output")
if r.returncode != 0:
    print("PUSH ERROR:", r.stderr[-500:])

# ── Step 6: Verify pick works ──────────────────────────────────────
print("\n[6] Verifying final pick...")
go_home()
final_pos = dict(best_pos)
final_pos[6] = 100
move(final_pos, 1400)
time.sleep(4.0)
img_final = snap("cal_final_pick")
g_ans = r2q(img_final, "Robot gripper tip pixel? Reply ONLY: x y")
gx, gy = parse_xy(g_ans)
h_ans = r2q(img_final,
    "Is robot gripper A) touching table surface B) 1-4cm above C) more than 5cm above? Reply A B or C only.")
o_ans = r2q(img_final,
    "Is the robot gripper directly over a lighter or object on the table? Reply yes or no.")
print(f"    Gripper: {gx},{gy}  height={h_ans}  over_object={o_ans}")

go_home()
print("\n" + "="*60)
print(f"CALIBRATION COMPLETE")
print(f"pick_table = {best_pos}")
print(f"Gripper dist to lighter: {best_score:.0f}px")
print("Open http://192.168.1.163:8085/camera/view to verify")
print("="*60)
