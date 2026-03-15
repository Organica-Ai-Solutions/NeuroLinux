#!/usr/bin/env python3
"""
Hand-Eye Calibration — Step 2: Solve servo<->pixel map
=======================================================
Reads hand_eye_data/poses.json + images collected by collect_poses.py.

Two detection methods (tries both, uses best):
  1. Pi-side OpenCV: POST image to /vision/detect_tip endpoint (added below)
  2. R2 fallback: ask Cosmos where the gripper tip is

Then fits a linear regression:
  pixel_x = a0 + a1*s1 + a2*s2 + a3*s3 + a4*s5
  pixel_y = b0 + b1*s1 + b2*s2 + b3*s3 + b4*s5

Outputs:
  - hand_eye_data/calibration.json  (regression coefficients)
  - hand_eye_data/corrected_named_positions.json
  - Prints new NAMED_POSITIONS block ready to paste

Usage:
  python solve_handeye.py
  python solve_handeye.py --show    # open matplotlib to verify detections
"""
import sys, json, os, re, math, base64, urllib.request

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_eye_data")
POSES_F  = os.path.join(DATA_DIR, "poses.json")
CALIB_F  = os.path.join(DATA_DIR, "calibration.json")
RESULT_F = os.path.join(DATA_DIR, "corrected_named_positions.json")

PI = "http://192.168.1.163:8085"
R2 = "http://192.168.1.160:8101/reason"

# Current NAMED_POSITIONS to re-calibrate
NAMED_POSITIONS = {
    "home":          {1:500, 2:500, 3:400, 4:500, 5:400, 6:350},
    "ready":         {1:500, 2:484, 3:433, 4:500, 5:432, 6:350},
    "park":          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350},
    "reach_forward": {1:500, 2:350, 3:650, 4:500, 5:550, 6:350},
    "reach_left":    {1:162, 2:433, 3:650, 4:375, 5:550, 6:350},
    "reach_right":   {1:859, 2:153, 3:650, 4:525, 5:550, 6:350},
    "pick_table":    {1:500, 2:258, 3:633, 4:500, 5:758, 6:100},
    "inspect":       {1:500, 2:625, 3:385, 4:500, 5:235, 6:350},
    "wave_up":       {1:500, 2:834, 3:154, 4:500, 5:225, 6:350},
    "wave_side":     {1:634, 2:662, 3:350, 4:435, 5:300, 6:350},
    "grip_open":     {6:100},
    "grip_close":    {6:550},
    "place_bin":     {1:211, 2:429, 3:620, 4:316, 5:580, 6:100},
}

# Target pixel coordinates per named pose (1280x720 space)
# These are the pixel coords where the gripper tip SHOULD be
TARGET_PIXELS = {
    "home":          [442, 116],
    "ready":         [460, 280],
    "park":          [442, 600],
    "reach_forward": [640, 380],
    "reach_left":    [175, 380],
    "reach_right":   [870, 380],
    "pick_table":    [420, 530],
    "inspect":       [460, 340],
    "wave_up":       [480, 114],
    "wave_side":     [820, 160],
    "place_bin":     [210, 490],
}


# ── HTTP helpers ──────────────────────────────────────────────────────────────

def _post(url, body, t=15):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(url, data=data,
                                  headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:80]}


def _get(url, t=8):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:80]}


# ── Gripper tip detection ─────────────────────────────────────────────────────

def detect_tip_diff_pi(img_before_b64: str, img_after_b64: str) -> tuple:
    """
    Frame-differencing tip detector: send BEFORE+AFTER frames to Pi.
    Pi diffs them with OpenCV to find the region that CHANGED = the arm.
    Returns (cx, cy) of the centroid of the changed region.
    """
    r = _post(f"{PI}/vision/detect_tip",
              {"image_before": img_before_b64,
               "image_after":  img_after_b64}, t=12)
    if r.get("cx", 0) > 0:
        return (int(r["cx"]), int(r["cy"]))
    return (0, 0)


def detect_tip_opencv_pi(img_b64: str) -> tuple:
    """
    Single-frame tip detection (fallback when no bg frame available).
    """
    r = _post(f"{PI}/vision/detect_tip",
              {"image_before": "", "image_after": img_b64}, t=10)
    if r.get("cx", 0) > 0:
        return (int(r["cx"]), int(r["cy"]))
    return (0, 0)


def detect_tip_r2(img_b64: str) -> tuple:
    """Ask Cosmos Reason2 where the gripper tip is. Returns (cx, cy) or (0,0)."""
    body = {
        "query": (
            "Image is 1280x720. x=0 left, x=1279 right, y=0 top, y=719 bottom. "
            "The image shows a blue/gray Hiwonder xArm robot. "
            "Where is the very tip of the gripper (the end effector, the claw tip)? "
            "Reply ONLY: tip at [x, y]"
        ),
        "image_base64": img_b64,
        "max_tokens": 16,
        "use_think": False,
    }
    r = _post(R2, body, t=14)
    m = re.search(r'\[(\d+),\s*(\d+)\]', r.get("response", ""))
    if m:
        cx, cy = int(m.group(1)), int(m.group(2))
        # Sanity check: must be in frame
        if 0 < cx < 1280 and 0 < cy < 720:
            return (cx, cy)
    return (0, 0)


def detect_tip(img_b64: str, name: str, bg_b64: str = "") -> tuple:
    """
    Use R2 for tip detection — most reliable for this arm/background.
    Ask twice and average for stability.
    """
    results = []
    for attempt in range(2):
        cx, cy = detect_tip_r2(img_b64)
        if cx > 0:
            results.append((cx, cy))
    if len(results) == 2:
        avg_cx = int((results[0][0] + results[1][0]) / 2)
        avg_cy = int((results[0][1] + results[1][1]) / 2)
        spread = math.sqrt((results[0][0]-results[1][0])**2 + (results[0][1]-results[1][1])**2)
        flag = " [unstable!]" if spread > 40 else ""
        print(f"    R2 x2: ({results[0][0]},{results[0][1]}) + ({results[1][0]},{results[1][1]}) -> avg=({avg_cx},{avg_cy}) spread={spread:.0f}px{flag}")
        return (avg_cx, avg_cy)
    elif len(results) == 1:
        print(f"    R2 x1: tip=({results[0][0]},{results[0][1]})")
        return results[0]
    print(f"    WARNING: R2 could not detect tip for {name}")
    return (0, 0)


# ── Linear regression (no numpy needed) ──────────────────────────────────────

def transpose(M):
    return [[M[r][c] for r in range(len(M))] for c in range(len(M[0]))]


def matmul(A, B):
    rA, cA = len(A), len(A[0])
    rB, cB = len(B), len(B[0])
    assert cA == rB
    C = [[0.0]*cB for _ in range(rA)]
    for i in range(rA):
        for j in range(cB):
            for k in range(cA):
                C[i][j] += A[i][k] * B[k][j]
    return C


def solve_least_squares(X, y):
    """
    Solve X*w = y in least-squares sense: w = (X^T X)^-1 X^T y
    X: list of rows (n x m)
    y: list of scalars (n)
    Returns w: list of m coefficients
    """
    n, m = len(X), len(X[0])
    Xt  = transpose(X)
    XtX = [[sum(Xt[i][k]*X[k][j] for k in range(n)) for j in range(m)] for i in range(m)]
    Xty = [sum(Xt[i][k]*y[k]     for k in range(n)) for i in range(m)]

    # Gaussian elimination with partial pivoting
    aug = [XtX[i][:] + [Xty[i]] for i in range(m)]
    for col in range(m):
        # Find pivot
        pivot = max(range(col, m), key=lambda r: abs(aug[r][col]))
        aug[col], aug[pivot] = aug[pivot], aug[col]
        if abs(aug[col][col]) < 1e-12:
            continue
        div = aug[col][col]
        aug[col] = [v / div for v in aug[col]]
        for row in range(m):
            if row != col:
                factor = aug[row][col]
                aug[row] = [aug[row][j] - factor * aug[col][j] for j in range(m+1)]

    return [aug[i][m] for i in range(m)]


def fit_model(data_points):
    """
    Fit: pixel = w[0] + w[1]*s1 + w[2]*s2 + w[3]*s3 + w[4]*s5
    data_points: list of {"servos": {1:v, 2:v, ...}, "px": [cx, cy]}
    Returns (wx, wy): coefficients for x and y predictions
    """
    # Features: [1, s1, s2, s3, s5]
    X  = []
    yx = []
    yy = []
    for d in data_points:
        s = d["servos"]
        X.append([1.0, s.get(1,500), s.get(2,500), s.get(3,500), s.get(5,500)])
        yx.append(float(d["px"][0]))
        yy.append(float(d["px"][1]))

    wx = solve_least_squares(X, yx)
    wy = solve_least_squares(X, yy)
    return wx, wy


def predict(servos: dict, wx: list, wy: list) -> tuple:
    s = servos
    feat = [1.0, s.get(1,500), s.get(2,500), s.get(3,500), s.get(5,500)]
    px = sum(feat[i]*wx[i] for i in range(len(wx)))
    py = sum(feat[i]*wy[i] for i in range(len(wy)))
    return (int(round(px)), int(round(py)))


def rmse(data_points, wx, wy):
    errs = []
    for d in data_points:
        px, py = predict(d["servos"], wx, wy)
        dx = px - d["px"][0]
        dy = py - d["px"][1]
        errs.append(math.sqrt(dx*dx + dy*dy))
    return sum(errs) / len(errs) if errs else 0.0


# ── Servo correction ──────────────────────────────────────────────────────────

def correct_servo_for_target(name: str, servos: dict,
                              target_px: list, wx: list, wy: list,
                              max_iters=30, tol_px=8.0) -> dict:
    """
    Given a desired pixel target, iteratively adjust servo 1 and 2
    so that predict(servos) converges to target_px.

    Only adjusts s1 (base rotation = lateral) and s2 (shoulder = vertical).
    Other servos stay fixed — they define the arm's reach geometry.
    """
    LIMITS = {1:(0,1000), 2:(100,900), 3:(100,900), 4:(0,1000), 5:(100,900), 6:(100,600)}
    s = dict(servos)
    tx, ty = target_px

    for _ in range(max_iters):
        px, py = predict(s, wx, wy)
        ex = tx - px
        ey = ty - py
        err = math.sqrt(ex*ex + ey*ey)
        if err < tol_px:
            break

        # Partial derivatives from the model coefficients
        # dpx/ds1 = wx[1],  dpx/ds2 = wx[2]
        # dpy/ds1 = wy[1],  dpy/ds2 = wy[2]
        # Solve 2x2 system: [wx1 wx2; wy1 wy2] * [ds1; ds2] = [ex; ey]
        a, b = wx[1], wx[2]
        c, d = wy[1], wy[2]
        det = a*d - b*c
        if abs(det) < 1e-6:
            # Degenerate — fall back to single-axis correction
            if abs(wx[1]) > 1e-3:
                s[1] = int(max(LIMITS[1][0], min(LIMITS[1][1], s[1] + ex / wx[1])))
            if abs(wy[2]) > 1e-3:
                s[2] = int(max(LIMITS[2][0], min(LIMITS[2][1], s[2] + ey / wy[2])))
        else:
            ds1 = ( d*ex - b*ey) / det
            ds2 = (-c*ex + a*ey) / det
            # Clamp step size to avoid huge jumps
            ds1 = max(-60, min(60, ds1))
            ds2 = max(-60, min(60, ds2))
            s[1] = int(max(LIMITS[1][0], min(LIMITS[1][1], s[1] + ds1)))
            s[2] = int(max(LIMITS[2][0], min(LIMITS[2][1], s[2] + ds2)))

    return s


# ── Visualisation (optional) ──────────────────────────────────────────────────

def show_detections(data_points):
    try:
        import tkinter as tk
        from PIL import Image, ImageTk, ImageDraw
        import io

        root = tk.Tk()
        root.title("Hand-Eye Detections — close to continue")

        idx = [0]

        def show(i):
            d = data_points[i]
            img_path = os.path.join(DATA_DIR, d["image"])
            img = Image.open(img_path).resize((640, 360))
            draw = ImageDraw.Draw(img)
            if d["gripper_px"]:
                # Scale pixel coords to thumbnail
                sx = 640/1280
                sy = 360/720
                cx = int(d["gripper_px"][0] * sx)
                cy = int(d["gripper_px"][1] * sy)
                r = 8
                draw.ellipse([cx-r, cy-r, cx+r, cy+r], outline="red", width=2)
                draw.line([cx-r, cy, cx+r, cy], fill="red", width=2)
                draw.line([cx, cy-r, cx, cy+r], fill="red", width=2)
            tk_img = ImageTk.PhotoImage(img)
            lbl.config(image=tk_img); lbl.image = tk_img
            info.config(text=f"{d['name']}  tip={d['gripper_px']}  servos={d['servos']}")

        def nxt():
            idx[0] = min(idx[0]+1, len(data_points)-1)
            show(idx[0])

        def prv():
            idx[0] = max(idx[0]-1, 0)
            show(idx[0])

        lbl  = tk.Label(root); lbl.pack()
        info = tk.Label(root, font=("Courier", 10)); info.pack()
        btn_frame = tk.Frame(root); btn_frame.pack()
        tk.Button(btn_frame, text="<< Prev", command=prv).pack(side=tk.LEFT)
        tk.Button(btn_frame, text="Next >>", command=nxt).pack(side=tk.LEFT)
        tk.Button(btn_frame, text="Close",   command=root.destroy).pack(side=tk.LEFT)
        show(0)
        root.mainloop()
    except ImportError:
        print("  (PIL not available — skipping visual review)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    show = "--show" in sys.argv

    if not os.path.exists(POSES_F):
        print(f"ERROR: {POSES_F} not found")
        print("  Run: python collect_poses.py  first")
        return

    records = json.load(open(POSES_F))
    print(f"Loaded {len(records)} poses from {POSES_F}")

    # ── Step 1: Detect gripper tip pixel in each image ────────────────────────
    print("\n-- Step 1: Detect gripper tip in each image --")
    data_points = []
    # Load background frame if present
    bg_path = os.path.join(DATA_DIR, "background.jpg")
    bg_b64 = ""
    if os.path.exists(bg_path):
        with open(bg_path, "rb") as f:
            bg_b64 = base64.b64encode(f.read()).decode()
        print(f"  Using background frame: {bg_path}")
    else:
        print("  No background.jpg found — using single-frame detection only")
        print("  Tip: run collect_poses.py again; it now saves a background frame.")

    for rec in records:
        name = rec["name"]
        img_path = os.path.join(DATA_DIR, rec["image"])
        if not os.path.exists(img_path):
            print(f"  SKIP {name}: image not found")
            continue

        with open(img_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        print(f"  {name}: detecting...")
        cx, cy = detect_tip(img_b64, name, bg_b64=bg_b64)
        rec["gripper_px"] = [cx, cy] if cx > 0 else None
        if cx > 0:
            data_points.append({
                "name":    name,
                "servos":  rec["servos"],
                "px":      [cx, cy],
                "image":   rec["image"],
            })

    # Save updated records with detected pixels
    with open(POSES_F, "w") as f:
        json.dump(records, f, indent=2)

    n_valid = len(data_points)
    print(f"\n  {n_valid}/{len(records)} poses with valid detections")
    if n_valid < 6:
        print("ERROR: need at least 6 valid detections to fit model")
        return

    # ── Step 2: Fit linear model ──────────────────────────────────────────────
    print("\n-- Step 2: Fit servo -> pixel linear model --")
    wx, wy = fit_model(data_points)
    err = rmse(data_points, wx, wy)

    print(f"  Model fitted on {n_valid} points")
    print(f"  pixel_x = {wx[0]:.1f} + {wx[1]:.4f}*s1 + {wx[2]:.4f}*s2 + {wx[3]:.4f}*s3 + {wx[4]:.4f}*s5")
    print(f"  pixel_y = {wy[0]:.1f} + {wy[1]:.4f}*s1 + {wy[2]:.4f}*s2 + {wy[3]:.4f}*s3 + {wy[4]:.4f}*s5")
    print(f"  RMSE on training data: {err:.1f}px")

    # Verify on training set
    print("\n  Per-pose prediction errors:")
    for d in data_points:
        px, py = predict(d["servos"], wx, wy)
        ex = px - d["px"][0]
        ey = py - d["px"][1]
        dist = math.sqrt(ex*ex + ey*ey)
        ok = "[OK]" if dist < 25 else "[WARN]"
        print(f"    {ok} {d['name']:4s}  detected=({d['px'][0]:4d},{d['px'][1]:4d})"
              f"  predicted=({px:4d},{py:4d})  err={dist:.0f}px")

    # ── Step 3: Correct NAMED_POSITIONS ──────────────────────────────────────
    print("\n-- Step 3: Compute corrected NAMED_POSITIONS --")
    corrected = {}
    for pose_name, servos in NAMED_POSITIONS.items():
        # Skip partial (gripper-only) positions
        if len(servos) == 1:
            corrected[pose_name] = dict(servos)
            continue

        target = TARGET_PIXELS.get(pose_name)
        if target is None:
            corrected[pose_name] = dict(servos)
            continue

        # Current predicted pixel for this pose
        cur_px, cur_py = predict(servos, wx, wy)
        cur_err = math.sqrt((cur_px-target[0])**2 + (cur_py-target[1])**2)

        # Correct servos to hit the target
        new_servos = correct_servo_for_target(pose_name, servos, target, wx, wy)
        new_px, new_py = predict(new_servos, wx, wy)
        new_err = math.sqrt((new_px-target[0])**2 + (new_py-target[1])**2)

        corrected[pose_name] = new_servos

        improved = "=>" if new_err < cur_err - 2 else "  "
        print(f"  {pose_name:16s}  before={cur_err:5.1f}px {improved} after={new_err:5.1f}px  "
              f"s1: {servos.get(1,'—')}->{new_servos.get(1,'—')}  "
              f"s2: {servos.get(2,'—')}->{new_servos.get(2,'—')}")

    # ── Save outputs ──────────────────────────────────────────────────────────
    calib = {"wx": wx, "wy": wy, "rmse": err, "n_points": n_valid}
    with open(CALIB_F,  "w") as f: json.dump(calib,     f, indent=2)
    with open(RESULT_F, "w") as f: json.dump(corrected, f, indent=2)

    print(f"\n  Saved calibration -> {CALIB_F}")
    print(f"  Saved corrected positions -> {RESULT_F}")

    # ── Print copy-pasteable block ─────────────────────────────────────────────
    print("\n\n" + "="*64)
    print("  CORRECTED NAMED_POSITIONS — paste into neurolinux_agent_read.py")
    print("="*64)
    print("NAMED_POSITIONS = {")
    for pose_name, servos in corrected.items():
        s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
        print(f'    "{pose_name}": {{{s}}},')
    print("}")

    # ── Auto-patch agent file ─────────────────────────────────────────────────
    agent = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
    try:
        import re as _re
        src = open(agent, encoding="utf-8", errors="replace").read()
        lines  = ["# Hand-eye calibrated — " + __import__("time").strftime("%b %d %Y") + "\n"]
        lines += ["NAMED_POSITIONS = {\n"]
        for pose_name, servos in corrected.items():
            s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
            lines.append(f'    "{pose_name}": {{{s}}},\n')
        lines.append("}\n")
        new_block = "".join(lines)
        patched = _re.sub(
            r'# (?:R2 auto-calibrated|P-control calibrated|Hand-eye calibrated).*?^NAMED_POSITIONS\s*=\s*\{.*?^\}\n',
            new_block, src, flags=_re.DOTALL | _re.MULTILINE
        )
        if patched != src:
            open(agent, "w", encoding="utf-8").write(patched)
            print(f"\n  [OK] Auto-patched {agent}")
            print("  Run: python push_both.py")
        else:
            print("\n  [WARN] Could not auto-patch — paste manually")
    except Exception as e:
        print(f"\n  [WARN] Auto-patch failed: {e}")

    if show:
        show_detections(data_points)


if __name__ == "__main__":
    main()
