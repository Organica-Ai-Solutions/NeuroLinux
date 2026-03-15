"""
xArm Visual Calibration Script
================================
Moves the arm through all named positions, snapshots the C270 webcam at each,
detects the arm tip pixel coordinates via brightness/color centroid, and builds
a servo <-> pixel mapping table saved as calibration.json.

Run this ONCE with the arm physically set up in its workspace.
The calibration.json is then pushed to the Pi and used by NIS Protocol
to map H100 pixel-coord outputs to real servo targets.

Usage:  python calibrate_arm.py
"""
import urllib.request, json, time, base64, io, os, math
import numpy as np
from PIL import Image, ImageDraw

AGENT = "http://192.168.1.163:8085"
OUT   = r"C:\Users\DiegoTorres\Desktop\calibration.json"
VIZ   = r"C:\Users\DiegoTorres\Desktop\calibration_viz"

# Named positions to calibrate (ordered for smooth arm movement)
POSITIONS = [
    "home",
    "ready",
    "reach_forward",
    "reach_left",
    "reach_right",
    "wave_up",
    "wave_side",
    "pick_table",
    "inspect",
    "place_bin",
    "park",
    "grip_open",
    "grip_close",
]

os.makedirs(VIZ, exist_ok=True)


def get(url, t=8):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)[:80]}


def post(url, body=None, t=20, retries=2):
    data = json.dumps(body or {}).encode()
    req  = urllib.request.Request(url, data=data,
                                  headers={"Content-Type": "application/json"})
    for attempt in range(retries + 1):
        try:
            r = urllib.request.urlopen(req, timeout=t)
            return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return {"error": f"HTTP {e.code}", "body": e.read()[:80].decode()}
        except Exception as e:
            if attempt < retries:
                time.sleep(1.5)
                continue
            return {"error": str(e)[:80]}


def snapshot_image() -> Image.Image | None:
    """Get camera snapshot and return PIL Image."""
    d = get(f"{AGENT}/camera/snapshot", t=8)
    if not d or "error" in d:
        print(f"    snapshot error: {d}")
        return None
    b64 = d.get("image_base64") or d.get("image_b64") or d.get("image")
    if not b64:
        print(f"    no image in response: {list(d.keys())}")
        return None
    raw = base64.b64decode(b64)
    return Image.open(io.BytesIO(raw)).convert("RGB")


def detect_arm_tip(img: Image.Image) -> tuple[int, int] | None:
    """
    Detect arm LED (blue or green) using HSV color segmentation.
    The xArm 1S has bright blue/green LEDs at joints — perfect fiducial
    in a dark room. Returns centroid of the largest colored LED blob.
    Returns (px_x, px_y) or None.
    """
    arr = np.array(img).astype(np.float32)
    r, g, b = arr[:,:,0], arr[:,:,1], arr[:,:,2]
    H_img, W_img = arr.shape[:2]

    # ── Blue LED detection ─────────────────────────────────────────────────
    # Blue: B channel dominant, R low
    blue_mask = (b > 80) & (b > r * 1.5) & (b > g * 1.2) & (b > 60)

    # ── Green LED detection ────────────────────────────────────────────────
    # Green: G channel dominant, R and B low
    green_mask = (g > 80) & (g > r * 1.4) & (g > b * 1.2) & (g > 60)

    # ── Combined LED mask ──────────────────────────────────────────────────
    led_mask = blue_mask | green_mask

    # Find the largest connected blob via simple dilation/erosion approx:
    # Use label connected components
    from PIL import Image as PILImage
    mask_img = PILImage.fromarray(led_mask.astype(np.uint8) * 255, 'L')
    mask_arr = np.array(mask_img)

    ys, xs = np.where(mask_arr > 0)

    if len(xs) < 5:
        # Fallback: top-5% brightest pixels (any color)
        brightness = (r + g + b) / 3.0
        thresh = np.percentile(brightness, 97)
        bright_mask = brightness > thresh
        ys2, xs2 = np.where(bright_mask)
        if len(xs2) < 3:
            return None
        return (int(xs2.mean()), int(ys2.mean()))

    # Find topmost LED cluster (lowest Y = highest in frame = gripper tip)
    # Scan blocks from top to bottom, return first block with enough LEDs
    block = 80
    # Sort all LED pixels by Y ascending, take top cluster
    # Group into horizontal bands of 80px, pick the topmost non-empty band
    for top_y in range(0, H_img - block, 20):
        band = mask_arr[top_y:top_y + block, :]
        count = band.sum() // 255
        if count >= 8:  # at least 8 bright LED pixels in this band
            ry, rx = np.where(band > 0)
            # Within this band, find the densest 80px-wide column
            best_col_count = 0
            best_cx = int(rx.mean())
            best_cy = int(ry.mean()) + top_y
            for left_x in range(0, W_img - block, 20):
                col = band[:, left_x:left_x + block]
                cc  = col.sum() // 255
                if cc > best_col_count:
                    best_col_count = cc
                    cry, crx = np.where(col > 0)
                    best_cx  = int(crx.mean()) + left_x
                    best_cy  = int(cry.mean()) + top_y
            return (best_cx, best_cy)

    # Fallback: global centroid of all LED pixels
    return (int(xs.mean()), int(ys.mean()))


def save_viz(img: Image.Image, pos_name: str, px: tuple[int, int] | None):
    """Save annotated image for visual inspection."""
    draw = ImageDraw.Draw(img.copy())
    out  = img.copy()
    d    = ImageDraw.Draw(out)
    if px:
        x, y = px
        r = 12
        d.ellipse([x-r, y-r, x+r, y+r], outline=(255, 0, 0), width=3)
        d.line([x-20, y, x+20, y], fill=(255, 0, 0), width=2)
        d.line([x, y-20, x, y+20], fill=(255, 0, 0), width=2)
        d.text((x+15, y-15), f"{pos_name}\n({x},{y})", fill=(255, 255, 0))
    out.save(f"{VIZ}/{pos_name}.jpg")


def fit_affine(cal_data: dict) -> dict:
    """
    Fit affine transform: pixel (px,py) → servo (s1,s2) for servo 1 and 2
    (the main pan/tilt joints that determine workspace position).
    Returns transform coefficients.
    """
    pts_px  = []
    pts_s1  = []
    pts_s2  = []
    pts_s3  = []

    for pos, data in cal_data.items():
        px = data.get("pixel")
        sv = data.get("servos", {})
        if px and sv:
            pts_px.append([px["x"], px["y"], 1.0])
            pts_s1.append(sv.get("1", 500))
            pts_s2.append(sv.get("2", 500))
            pts_s3.append(sv.get("3", 500))

    if len(pts_px) < 4:
        return {}

    X  = np.array(pts_px, dtype=float)
    s1 = np.array(pts_s1, dtype=float)
    s2 = np.array(pts_s2, dtype=float)
    s3 = np.array(pts_s3, dtype=float)

    # Least-squares fit: [s] = X @ coeff
    c1, _, _, _ = np.linalg.lstsq(X, s1, rcond=None)
    c2, _, _, _ = np.linalg.lstsq(X, s2, rcond=None)
    c3, _, _, _ = np.linalg.lstsq(X, s3, rcond=None)

    # Compute residuals
    def rmse(pred, actual):
        return float(np.sqrt(((pred - actual)**2).mean()))

    r1 = rmse(X @ c1, s1)
    r2 = rmse(X @ c2, s2)
    r3 = rmse(X @ c3, s3)

    return {
        "servo1": c1.tolist(),
        "servo2": c2.tolist(),
        "servo3": c3.tolist(),
        "rmse_s1": round(r1, 1),
        "rmse_s2": round(r2, 1),
        "rmse_s3": round(r3, 1),
        "n_points": len(pts_px),
    }


def pixel_to_servo(px: int, py: int, transform: dict) -> dict:
    """Apply calibration transform: pixel → servo targets."""
    if not transform:
        return {}
    v  = np.array([px, py, 1.0], dtype=float)
    s1 = int(np.clip(v @ np.array(transform["servo1"]), 0, 1000))
    s2 = int(np.clip(v @ np.array(transform["servo2"]), 0, 1000))
    s3 = int(np.clip(v @ np.array(transform["servo3"]), 0, 1000))
    return {"1": s1, "2": s2, "3": s3}


# ─────────────────────────────────────────────────────────────────────────────
print("=" * 60)
print("  xArm Visual Calibration")
print("  Camera: Logitech C270 | Agent: :8085")
print("=" * 60)

# Check health
h = get(f"{AGENT}/health")
if h.get("error"):
    print(f"Agent unreachable: {h['error']}")
    exit(1)
print(f"\nAgent: sim={h.get('xarm_simulation')} camera={h.get('camera')}")
if h.get("xarm_simulation"):
    print("⚠ ARM IS IN SIMULATION — reconnecting...")
    r = post(f"{AGENT}/arm/reconnect")
    print(f"  reconnect: {r}")

# Initial snapshot to verify camera
print("\n[0] Verifying camera...")
img0 = snapshot_image()
if img0:
    W0, H0 = img0.size
    print(f"  Camera OK: {W0}x{H0}")
    img0.save(f"{VIZ}/_baseline.jpg")
else:
    print("  Camera failed — check /dev/video16")
    exit(1)

# ─── Main calibration loop ────────────────────────────────────────────────────
cal_data = {}

print(f"\nCalibrating {len(POSITIONS)} positions...\n")
for i, pos in enumerate(POSITIONS):
    print(f"[{i+1:2d}/{len(POSITIONS)}] {pos}")

    # Move to position
    resp = post(f"{AGENT}/arm/named/{pos}")
    if resp.get("error"):
        print(f"    ⚠ move failed: {resp['error']}")
        continue
    ok  = resp.get("ok", False)
    sim = resp.get("simulation", True)
    print(f"    moved: ok={ok} sim={sim}")

    # Wait for arm to settle
    settle = 1.8
    time.sleep(settle)

    # Get current servo positions from health/positions
    pos_data = get(f"{AGENT}/arm/positions")
    current_servos = pos_data.get("current", {})

    # Take 3 snapshots and average detection
    detections = []
    for snap_i in range(3):
        time.sleep(0.3)
        img = snapshot_image()
        if img:
            tip = detect_arm_tip(img)
            if tip:
                detections.append(tip)
                if snap_i == 1:  # save middle snapshot
                    save_viz(img, pos, tip)

    if detections:
        avg_x = int(sum(d[0] for d in detections) / len(detections))
        avg_y = int(sum(d[1] for d in detections) / len(detections))
        tip_px = {"x": avg_x, "y": avg_y}
        print(f"    tip pixel: ({avg_x}, {avg_y})  [{len(detections)}/3 detections]")
    else:
        tip_px = None
        print(f"    tip detection failed")

    cal_data[pos] = {
        "servos":  {str(k): v for k, v in current_servos.items()},
        "pixel":   tip_px,
        "settled_ms": int(settle * 1000),
    }

# ─── Move back home ───────────────────────────────────────────────────────────
print("\nReturning to home...")
post(f"{AGENT}/arm/home")
time.sleep(1.5)

# ─── Fit transform ────────────────────────────────────────────────────────────
print("\nFitting pixel → servo affine transform...")
transform = fit_affine(cal_data)
if transform:
    print(f"  n_points={transform['n_points']}")
    print(f"  RMSE  servo1={transform['rmse_s1']}  servo2={transform['rmse_s2']}  servo3={transform['rmse_s3']}")
    # Test: predict servos for a known position
    test_pos  = "pick_table"
    if test_pos in cal_data and cal_data[test_pos].get("pixel"):
        px = cal_data[test_pos]["pixel"]
        pred = pixel_to_servo(px["x"], px["y"], transform)
        actual = cal_data[test_pos]["servos"]
        print(f"\n  Test '{test_pos}': pixel({px['x']},{px['y']}) → predicted {pred} | actual {actual}")
else:
    print("  Not enough points for affine fit (need ≥4 with detected pixels)")

# ─── Save calibration.json ────────────────────────────────────────────────────
output = {
    "calibrated_at":  time.strftime("%Y-%m-%dT%H:%M:%S"),
    "camera":         "Logitech C270 /dev/video0",
    "agent_url":      AGENT,
    "image_size":     {"w": W0, "h": H0},
    "positions":      cal_data,
    "transform":      transform,
    "usage": {
        "description": "pixel_to_servo(px, py, cal['transform']) → {servo1, servo2, servo3}",
        "example":     "POST /arm/goto with servo targets from H100 pixel output"
    }
}

with open(OUT, "w") as f:
    json.dump(output, f, indent=2)
print(f"\nSaved: {OUT}")
print(f"Viz images: {VIZ}/")

# ─── Push calibration.json to Pi ─────────────────────────────────────────────
print("\nPushing calibration.json to Pi...")
try:
    import paramiko
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.1.163", username="neurolinux", password="neurolinux",
              timeout=15, allow_agent=False, look_for_keys=False)
    sftp = c.open_sftp()
    sftp.put(OUT, "/opt/neurolinux/calibration.json")
    sz = sftp.stat("/opt/neurolinux/calibration.json").st_size
    sftp.close()
    c.close()
    print(f"  pushed {sz} bytes → /opt/neurolinux/calibration.json")
except Exception as e:
    print(f"  push failed: {e} — calibration.json saved locally only")

# ─── Summary ─────────────────────────────────────────────────────────────────
print("\n" + "=" * 60)
detected = sum(1 for v in cal_data.values() if v.get("pixel"))
print(f"  Calibration complete: {detected}/{len(POSITIONS)} positions detected")
print(f"  Transform fitted: {'YES' if transform else 'NO'}")
print()
print("  How to use:")
print("  from calibration import pixel_to_servo")
print("  servos = pixel_to_servo(px, py, cal['transform'])")
print("  POST http://192.168.1.163:8085/arm/move_to with servos")
print("=" * 60)
