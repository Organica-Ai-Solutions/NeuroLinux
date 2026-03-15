#!/usr/bin/env python3
"""
Proportional Calibration Controller — runs on PC, commands Pi
==============================================================
Architecture:
  Fast loop (this script, ~5 Hz):
    1. Grab camera frame
    2. Detect a reference marker (bright blob / color centroid)
    3. Compute pixel error vs. target
    4. Apply P-gain correction to servo values
    5. Send corrected servos to Pi
    6. Repeat until |error| < threshold

  Cosmos Supervisor (cosmos_supervisor.py):
    Runs every ~5 seconds in parallel.
    Cosmos evaluates QUALITY of calibration and adjusts gains.
    Never touches servo positions directly.

Reference strategy:
  - No AprilTag needed.
  - Uses the gripper's bright blue LED / tip as marker.
  - Or falls back to color centroid detection.
  - Target pixel per pose is loaded from PIXEL_MAP.

Usage:
  python prop_calibrate.py               # calibrate all poses
  python prop_calibrate.py wave_up       # single pose
  python prop_calibrate.py --dry-run     # print corrections, don't send
"""

import sys
import time
import json
import math
import urllib.request
import urllib.error
import base64
import io
import os

PI       = "http://192.168.1.163:8085"
R2       = "http://192.168.1.160:8101/reason"
GAINS_FILE = os.path.join(os.path.dirname(__file__), "calibration_gains.json")

# ── Servo hardware limits ─────────────────────────────────────────────────────
SERVO_LIMITS = {
    1: (0,   1000),   # base rotation
    2: (100, 900),    # shoulder
    3: (100, 900),    # elbow
    4: (0,   1000),   # wrist rot
    5: (100, 900),    # wrist ud
    6: (100, 600),    # gripper
}

# ── Pose definitions ──────────────────────────────────────────────────────────
# base: starting servo values
# target_px: [cx, cy] gripper tip should be here in 1280x720 frame
# axes: which servo IDs respond to [x_error, y_error]
POSES = {
    "home": {
        "base":      {1:500, 2:500, 3:400, 4:500, 5:400, 6:350},
        "target_px": [442, 116],
        "axes":      {"x": 1, "y": 2},
    },
    "wave_up": {
        "base":      {1:500, 2:834, 3:154, 4:500, 5:225, 6:350},
        "target_px": [480, 114],
        "axes":      {"x": 1, "y": 2},
    },
    "wave_side": {
        "base":      {1:634, 2:662, 3:350, 4:435, 5:300, 6:350},
        "target_px": [820, 160],
        "axes":      {"x": 1, "y": 2},
    },
    "inspect": {
        "base":      {1:500, 2:625, 3:385, 4:500, 5:235, 6:350},
        "target_px": [460, 340],
        "axes":      {"x": 1, "y": 2},
    },
    "pick_table": {
        "base":      {1:500, 2:258, 3:633, 4:500, 5:758, 6:100},
        "target_px": [420, 530],
        "axes":      {"x": 1, "y": 2},
    },
    "reach_left": {
        "base":      {1:162, 2:433, 3:650, 4:375, 5:550, 6:350},
        "target_px": [175, 380],
        "axes":      {"x": 1, "y": 2},
    },
    "reach_right": {
        "base":      {1:859, 2:153, 3:650, 4:525, 5:550, 6:350},
        "target_px": [870, 380],
        "axes":      {"x": 1, "y": 2},
    },
    "place_bin": {
        "base":      {1:211, 2:429, 3:620, 4:316, 5:580, 6:100},
        "target_px": [210, 490],
        "axes":      {"x": 1, "y": 2},
    },
    "ready": {
        "base":      {1:500, 2:484, 3:433, 4:500, 5:432, 6:350},
        "target_px": [460, 280],
        "axes":      {"x": 1, "y": 2},
    },
}

# Default P-gains — Cosmos supervisor may adjust these
DEFAULT_GAINS = {
    "Kp_x": 0.40,   # servo units per pixel (lateral, servo 1)
    "Kp_y": 0.35,   # servo units per pixel (vertical,  servo 2)
    "max_correction": 80,
    "convergence_px": 12,   # pixels — stop when error below this
    "max_iterations": 18,
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get(url, timeout=6):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=timeout).read())
    except Exception as e:
        return {"error": str(e)[:80]}


def _post(url, body, timeout=12):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(url, data=data,
                                  headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {"error": str(e)[:80]}


def load_gains():
    """Load gains written by cosmos_supervisor.py (or defaults)."""
    if os.path.exists(GAINS_FILE):
        try:
            g = json.load(open(GAINS_FILE))
            # Merge with defaults so new keys always exist
            d = dict(DEFAULT_GAINS); d.update(g)
            return d
        except Exception:
            pass
    return dict(DEFAULT_GAINS)


def clamp(sid, v):
    lo, hi = SERVO_LIMITS.get(sid, (0, 1000))
    return max(lo, min(hi, int(round(v))))


def move(servos: dict, dur_ms=700, dry=False):
    if dry:
        print(f"  [DRY] move {servos} dur={dur_ms}ms")
        return
    _post(f"{PI}/arm/group_move",
          {"positions": {str(k): v for k, v in servos.items()},
           "duration_ms": dur_ms})


def snapshot_b64() -> str:
    r = _get(f"{PI}/camera/snapshot", timeout=6)
    return r.get("image_base64", "")


def detect_gripper_pixel(img_b64: str) -> tuple:
    """
    Detect the brightest blue-ish blob in the image (xArm LED tip).
    Falls back to image centroid if nothing found.
    Returns (cx, cy) in 1280x720 pixel space.
    """
    if not img_b64:
        return (0, 0)
    try:
        import cv2
        import numpy as np
        raw   = base64.b64decode(img_b64)
        arr   = np.frombuffer(raw, np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return (0, 0)
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Blue LED / tip hue range
        blue_lo = np.array([95, 80, 80],  np.uint8)
        blue_hi = np.array([135, 255, 255], np.uint8)
        mask = cv2.inRange(hsv, blue_lo, blue_hi)

        # Morphological cleanup
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        mask   = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  kernel)
        mask   = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        # Find largest contour
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            c = max(cnts, key=cv2.contourArea)
            if cv2.contourArea(c) > 40:
                M  = cv2.moments(c)
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                return (cx, cy)

        # Fallback: brightest pixel in frame (tip glow)
        gray      = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        _, _, _, loc = cv2.minMaxLoc(gray)
        return loc[0], loc[1]
    except ImportError:
        # cv2 not on this PC — ask Cosmos instead
        return (0, 0)


def ask_r2_gripper_position(img_b64: str) -> tuple:
    """
    Ask Cosmos Reason2 where the gripper tip is.
    Used when OpenCV is unavailable or as a cross-check.
    """
    if not img_b64:
        return (0, 0)
    import re
    body = {
        "query": (
            "Image is 1280x720. x=0 left, x=1279 right, y=0 top, y=719 bottom. "
            "Where is the robotic arm's gripper tip (end effector)? "
            "Reply ONLY with: gripper at [x, y]"
        ),
        "image_base64": img_b64,
        "max_tokens": 16,
        "use_think": False,
    }
    r = _post(R2, body, timeout=12)
    m = re.search(r'\[(\d+),\s*(\d+)\]', r.get("response", ""))
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return (0, 0)


def get_gripper_px(use_r2_fallback=True) -> tuple:
    """Get gripper position: OpenCV first, R2 as fallback."""
    img = snapshot_b64()
    if not img:
        return (0, 0)
    cx, cy = detect_gripper_pixel(img)
    if cx == 0 and cy == 0 and use_r2_fallback:
        print("  OpenCV detection failed — asking Cosmos...")
        cx, cy = ask_r2_gripper_position(img)
    return (cx, cy)


# ── Core P-control calibration loop ──────────────────────────────────────────

def calibrate_pose(name: str, cfg: dict, gains: dict, dry=False) -> dict:
    """
    Run proportional control loop for one pose.
    Returns the final converged servo dict.
    """
    target_x, target_y = cfg["target_px"]
    ax = cfg["axes"]["x"]  # servo ID for lateral
    ay = cfg["axes"]["y"]  # servo ID for vertical
    servos = dict(cfg["base"])

    Kp_x      = gains["Kp_x"]
    Kp_y      = gains["Kp_y"]
    max_corr  = gains["max_correction"]
    thresh    = gains["convergence_px"]
    max_iter  = gains["max_iterations"]

    print(f"\n{'='*60}")
    print(f"  P-CONTROL: {name.upper()}")
    print(f"  Target pixel: [{target_x}, {target_y}]")
    print(f"  Kp_x={Kp_x:.3f}  Kp_y={Kp_y:.3f}  thresh={thresh}px")
    print(f"{'='*60}")

    # Move to base position
    move(servos, 1500, dry=dry)
    time.sleep(2.0)

    history = []

    for i in range(max_iter):
        # 1. Measure current gripper pixel position
        cx, cy = get_gripper_px(use_r2_fallback=True)

        if cx == 0 and cy == 0:
            print(f"  [{i+1:2d}] [WARN]  Could not detect gripper — skipping iter")
            time.sleep(0.5)
            continue

        # 2. Compute error
        ex = target_x - cx
        ey = target_y - cy
        err = math.sqrt(ex*ex + ey*ey)

        print(f"  [{i+1:2d}] gripper=({cx:4d},{cy:4d})  "
              f"error=({ex:+4d},{ey:+4d})  dist={err:.1f}px  "
              f"s{ax}={servos[ax]}  s{ay}={servos.get(ay, '—')}")

        history.append({"iter": i+1, "cx": cx, "cy": cy,
                        "ex": ex, "ey": ey, "err": err,
                        "s": dict(servos)})

        # 3. Convergence check
        if err < thresh:
            print(f"  [OK] Converged at iter {i+1}  (err={err:.1f}px < {thresh}px)")
            break

        # 4. Proportional correction — clamp to prevent overshoot
        dx = int(Kp_x * ex)
        dy = int(Kp_y * ey)
        dx = max(-max_corr, min(max_corr, dx))
        dy = max(-max_corr, min(max_corr, dy))

        # Apply correction: POSITIVE ex means gripper is LEFT of target
        # servo 1 (base): higher value = rotates right
        # servo 2 (shoulder): higher value = raises arm
        new_ax = clamp(ax, servos[ax] + dx)
        servos[ax] = new_ax

        if ay in servos:
            # y-axis: if gripper is ABOVE target (ey positive = target is lower)
            # higher shoulder value raises arm (reduces cy)
            new_ay = clamp(ay, servos[ay] - dy)  # note: negate dy for shoulder
            servos[ay] = new_ay

        # 5. Send corrected position
        move(servos, 600, dry=dry)
        time.sleep(0.90)  # let servo settle

    else:
        print(f"  [WARN]  Max iterations reached (err={err:.1f}px)")

    # Final measurement
    cx_f, cy_f = get_gripper_px(use_r2_fallback=False)
    ex_f = target_x - cx_f
    ey_f = target_y - cy_f
    err_f = math.sqrt(ex_f*ex_f + ey_f*ey_f)
    print(f"  Final: gripper=({cx_f},{cy_f})  error={err_f:.1f}px  -> {servos}")

    return {
        "name":    name,
        "servos":  servos,
        "final_px": [cx_f, cy_f],
        "final_err": round(err_f, 1),
        "history": history,
    }


# ── Output helpers ────────────────────────────────────────────────────────────

def print_summary(results: list):
    print("\n\n" + "="*60)
    print("  P-CONTROL CALIBRATION SUMMARY")
    print("="*60)
    for r in results:
        ok = "[OK]" if r["final_err"] < 20 else ("[WARN] " if r["final_err"] < 40 else "[FAIL]")
        print(f"  {ok} {r['name']:16s}  err={r['final_err']:5.1f}px  "
              f"{r['servos']}")

    print("\n\n  NAMED_POSITIONS — paste into neurolinux_agent_read.py:")
    print("  " + "="*56)
    print("  NAMED_POSITIONS = {")
    for r in results:
        s = ", ".join(f"{k}: {v}" for k, v in sorted(r["servos"].items()))
        print(f'      "{r["name"]}": {{{s}}},')
    print("  }")


def save_results(results: list, gains: dict):
    out = {
        "timestamp":  time.strftime("%Y-%m-%d %H:%M:%S"),
        "gains_used": gains,
        "results":    results,
    }
    path = os.path.join(os.path.dirname(__file__), "prop_calibration_result.json")
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n  Saved -> {path}")
    return path


def auto_patch_agent(results: list):
    """Patch NAMED_POSITIONS in neurolinux_agent_read.py."""
    agent = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
    try:
        with open(agent, "r", encoding="utf-8", errors="replace") as f:
            src = f.read()

        # Build replacement block
        lines  = ["# P-control calibrated — " + time.strftime("%b %d %Y") + "\n"]
        lines += ["NAMED_POSITIONS = {\n"]
        pose_map = {r["name"]: r["servos"] for r in results}

        # Fixed positions we never sweep
        FIXED = {
            "grip_open":     {6: 100},
            "grip_close":    {6: 550},
            "park":          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350},
            "reach_forward": {1:500, 2:350, 3:650, 4:500, 5:550, 6:350},
        }
        pose_map.update({k: v for k, v in FIXED.items() if k not in pose_map})

        for name, servos in pose_map.items():
            s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
            lines.append(f'    "{name}": {{{s}}},\n')
        lines.append("}\n")
        new_block = "".join(lines)

        import re
        patched = re.sub(
            r'# (?:R2 auto-calibrated|P-control calibrated).*?^NAMED_POSITIONS\s*=\s*\{.*?^\}\n',
            new_block,
            src,
            flags=re.DOTALL | re.MULTILINE,
        )
        if patched != src:
            with open(agent, "w", encoding="utf-8") as f:
                f.write(patched)
            print(f"  [OK] Auto-patched {agent}")
        else:
            print("  [WARN]  Pattern not found — paste NAMED_POSITIONS manually")
    except Exception as e:
        print(f"  [WARN]  Auto-patch failed: {e}")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    dry = "--dry-run" in sys.argv
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    targets = args if args else list(POSES.keys())

    bad = [t for t in targets if t not in POSES]
    if bad:
        print(f"Unknown poses: {bad}"); print(f"Valid: {list(POSES.keys())}"); return

    # Check Pi is alive
    h = _get(f"{PI}/health", timeout=5)
    if "error" in h:
        print(f"[FAIL] Cannot reach Pi at {PI}: {h['error']}"); return
    print(f"[OK] Pi: sim={h.get('xarm_simulation')} cam={h.get('camera')}")

    gains = load_gains()
    print(f"   Gains: {gains}")
    if dry:
        print("   *** DRY RUN — no arm movement ***")

    results = []
    for name in targets:
        gains = load_gains()   # reload each pose — supervisor may update
        r = calibrate_pose(name, POSES[name], gains, dry=dry)
        results.append(r)

    # Return home
    if not dry:
        move({1:500, 2:500, 3:400, 4:500, 5:400, 6:350}, 1500)

    print_summary(results)
    save_results(results, gains)
    auto_patch_agent(results)
    print("\n  Run: python push_both.py")


if __name__ == "__main__":
    main()
