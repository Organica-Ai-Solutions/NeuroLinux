#!/usr/bin/env python3
"""
R2 closed-loop home calibration.
Binary search on s2 (shoulder) until R2 confirms arm is straight up.
Then sweep s5 (wrist) to straighten the tip.
This is the production approach: VLM as sensor for servo calibration.
"""
import urllib.request, json, base64, time, re, os

PI  = "http://192.168.1.163:8085"
R2  = "http://192.168.1.160:8101/reason"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\home_cal"
os.makedirs(OUT, exist_ok=True)

def move(pos, dur=1200):
    body = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": dur}).encode()
    urllib.request.urlopen(
        urllib.request.Request(f"{PI}/arm/group_move", data=body,
                               headers={"Content-Type": "application/json"}), timeout=8)

def snap(label=""):
    for _ in range(3):
        r   = json.loads(urllib.request.urlopen(f"{PI}/camera/snapshot", timeout=6).read())
        img = r.get("image_base64", "")
        if len(base64.b64decode(img)) > 50000:
            if label:
                open(os.path.join(OUT, f"{label}.jpg"), "wb").write(base64.b64decode(img))
            return img
        time.sleep(0.5)
    return img

def r2_score(img, query):
    body = json.dumps({"query": query, "image_base64": img,
                       "max_tokens": 12, "use_think": False}).encode()
    req  = urllib.request.Request(R2, data=body, headers={"Content-Type": "application/json"})
    try:
        resp = json.loads(urllib.request.urlopen(req, timeout=18).read()).get("response", "0")
        m    = re.search(r'(\d+\.?\d*)', resp)
        return float(m.group(1)) if m else 0.0
    except:
        return 0.0

QUERY_STRAIGHT = (
    "Look at the blue robot arm on the table. "
    "Rate 0.0 to 1.0 how perfectly STRAIGHT UP VERTICAL the arm is. "
    "1.0 = perfectly vertical like a flagpole. "
    "0.0 = laying horizontal. "
    "Reply with a single decimal number ONLY."
)

print("=" * 60)
print("R2 CLOSED-LOOP HOME CALIBRATION")
print("=" * 60)

# ── Phase 1: Binary search s2 (shoulder) ─────────────────────────────────────
print("\nPhase 1: Binary search s2 (shoulder) for vertical")
S3, S4, S5 = 150, 500, 180  # keep s3/s5 fixed for now
lo, hi     = 700, 900
best_s2    = 790
best_score = 0.0

for iteration in range(6):
    mid = (lo + hi) // 2
    pos = {1: 500, 2: mid, 3: S3, 4: S4, 5: S5, 6: 350}
    move(pos, 1200); time.sleep(2.5)
    img   = snap(f"s2_{mid}")
    score = r2_score(img, QUERY_STRAIGHT)
    print(f"  s2={mid:4d}  score={score:.2f}")

    if score > best_score:
        best_score = score
        best_s2    = mid

    # Binary search direction: we want higher score
    # Try nudging to learn direction
    if iteration == 0:
        # Also test lo and hi ends to orient search
        move({1:500,2:lo,3:S3,4:S4,5:S5,6:350},1000); time.sleep(2.0)
        img_lo = snap(f"s2_{lo}")
        sc_lo  = r2_score(img_lo, QUERY_STRAIGHT)
        move({1:500,2:hi,3:S3,4:S4,5:S5,6:350},1000); time.sleep(2.0)
        img_hi = snap(f"s2_{hi}")
        sc_hi  = r2_score(img_hi, QUERY_STRAIGHT)
        print(f"  s2={lo} score={sc_lo:.2f}  s2={hi} score={sc_hi:.2f}")
        if sc_lo > sc_hi:
            hi = mid
        else:
            lo = mid
        if sc_lo > best_score: best_score, best_s2 = sc_lo, lo
        if sc_hi > best_score: best_score, best_s2 = sc_hi, hi
    elif score > 0.6:
        # Narrow in
        lo = max(700, mid - 20)
        hi = min(900, mid + 20)
    else:
        # Spread out more
        if mid < 800: lo = mid
        else: hi = mid

print(f"\n  Best s2={best_s2}  score={best_score:.2f}")

# ── Phase 2: Fine-tune s5 (wrist tip) ────────────────────────────────────────
print("\nPhase 2: Sweep s5 (wrist) to straighten tip")
best_s5    = S5
best_score2= best_score

for s5_try in [100, 150, 180, 220, 260, 300]:
    pos = {1:500, 2:best_s2, 3:S3, 4:S4, 5:s5_try, 6:350}
    move(pos, 1000); time.sleep(2.0)
    img   = snap(f"s5_{s5_try}")
    score = r2_score(img, QUERY_STRAIGHT)
    print(f"  s5={s5_try:3d}  score={score:.2f}")
    if score > best_score2:
        best_score2 = score
        best_s5     = s5_try

print(f"\n  Best s5={best_s5}  score={best_score2:.2f}")

# ── Result ─────────────────────────────────────────────────────────────────
HOME_NEW = {1:500, 2:best_s2, 3:S3, 4:S4, 5:best_s5, 6:350}
move(HOME_NEW, 1200); time.sleep(3.0)
img_final = snap("FINAL_home")
score_final = r2_score(img_final, QUERY_STRAIGHT)

print("\n" + "=" * 60)
print(f"FINAL HOME: s2={best_s2} s5={best_s5}  R2 score={score_final:.2f}")
print(f'  "home": {{1:500, 2:{best_s2}, 3:{S3}, 4:{S4}, 5:{best_s5}, 6:350}},')
print("=" * 60)
print("Photos saved to calib_photos/home_cal/")
