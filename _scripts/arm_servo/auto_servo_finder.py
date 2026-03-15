#!/usr/bin/env python3
"""
Auto Servo Finder for Hiwonder xArm 6DOF
=========================================
For each named pose, sweeps the key servos through a range of values,
takes a snapshot at each step, asks Cosmos Reason2 to score how well
the arm matches the target pose description.

Finds the best servo values automatically — no manual guessing.

Usage:
  python auto_servo_finder.py

Takes ~5-10 min total. Prints final NAMED_POSITIONS dict at the end.
Servo math: 500 = neutral/center. Range 0-1000. 1 unit = 0.24 degrees.
"""
import json, time, urllib.request, sys

PI   = "http://192.168.1.163:8085"
R2   = "http://192.168.1.160:8101/reason"

def _http_get(url, t=8):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:60]}

def _http_post(url, body, t=12):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(url, data=data,
                                   headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:60]}

def move_group(servos: dict, dur=1000):
    """Move a group of servos. {1:500, 2:600, ...}"""
    return _http_post(f"{PI}/arm/group_move",
                      {"positions": {str(k): v for k, v in servos.items()},
                       "duration_ms": dur})

def snapshot() -> str:
    d = _http_get(f"{PI}/camera/snapshot", t=6)
    return d.get("image_base64", "")

def r2_score(img_b64: str, pose_desc: str, bad_desc: str = "") -> float:
    """
    Ask R2 to score how well the current arm position matches pose_desc.
    Returns a score 0.0-1.0.
    """
    if not img_b64:
        return 0.0
    prompt = (
        f"Robot arm on table, camera facing front. "
        f"Target position: {pose_desc}. "
        f"Score how well the arm matches this target on a scale 0.0 to 1.0. "
        f"Reply ONLY with the score number, e.g.: 0.8"
    )
    if bad_desc:
        prompt += f" (Bad position would be: {bad_desc})"
    d = _http_post(R2, {"query": prompt, "image_base64": img_b64,
                         "max_tokens": 8, "use_think": False}, t=12)
    resp = d.get("response", "0")
    import re
    m = re.search(r'(\d+\.?\d*)', resp)
    if m:
        v = float(m.group(1))
        return min(1.0, v if v <= 1.0 else v / 10.0)
    return 0.0

def r2_describe(img_b64: str) -> str:
    """Get a one-line description of what R2 sees."""
    if not img_b64:
        return "no image"
    d = _http_post(R2, {
        "query": "xArm robot arm on table. Describe the arm position in 10 words max.",
        "image_base64": img_b64, "max_tokens": 30, "use_think": False}, t=12)
    return d.get("response", "?")[:80]

def sweep_servo(servo_id: int, values: list, base_servos: dict,
                pose_desc: str, bad_desc: str = "",
                settle_s: float = 0.9) -> tuple:
    """
    Sweep servo_id through values, score each, return (best_value, best_score).
    base_servos: other servos to hold fixed during sweep.
    """
    best_val, best_score = values[len(values)//2], 0.0
    results = []
    for v in values:
        servos = dict(base_servos)
        servos[servo_id] = v
        move_group(servos, dur=700)
        time.sleep(settle_s)
        img = snapshot()
        score = r2_score(img, pose_desc, bad_desc)
        results.append((v, score))
        bar = "#" * int(score * 20)
        print(f"    s{servo_id}={v:4d}  score={score:.2f}  [{bar:<20}]")
        if score > best_score:
            best_score = score
            best_val = v
    return best_val, best_score

# ─────────────────────────────────────────────────────────────────────────────
# POSE DEFINITIONS
# Each pose specifies:
#   desc      : what the arm should look like (fed to R2)
#   bad       : what a bad position looks like (helps R2 differentiate)
#   base      : starting servo values (best guess)
#   sweeps    : list of (servo_id, [values_to_try]) — ordered by importance
# ─────────────────────────────────────────────────────────────────────────────
POSES = {
    "home": {
        "desc": "arm fully upright vertical, gripper pointing straight up at ceiling",
        "bad":  "arm bent forward or sideways",
        "base": {1:500, 2:500, 3:500, 4:500, 5:500, 6:350},
        "sweeps": [
            (2, [400, 450, 500, 550, 600]),  # shoulder
            (3, [400, 450, 500, 550, 600]),  # elbow
            (5, [400, 450, 500, 550, 600]),  # wrist
        ],
    },
    "wave_up": {
        "desc": "arm raised high like raising hand to wave, gripper pointing upward",
        "bad":  "arm low, near table, or horizontal",
        "base": {1:500, 2:650, 3:350, 4:500, 5:300, 6:350},
        "sweeps": [
            (2, [550, 600, 650, 700, 750, 800]),   # shoulder back = arm raises
            (3, [200, 250, 300, 350, 400]),          # elbow
            (5, [150, 200, 250, 300, 350]),          # wrist up
        ],
    },
    "wave_side": {
        "desc": "arm raised high and tilted to the right side, like waving at audience",
        "bad":  "arm low or pointing left",
        "base": {1:650, 2:650, 3:350, 4:550, 5:300, 6:350},
        "sweeps": [
            (1, [550, 600, 650, 700, 750, 800]),   # base rotation right
            (2, [550, 600, 650, 700, 750]),          # shoulder
        ],
    },
    "inspect": {
        "desc": "arm pointing downward toward table center, gripper angled down at table",
        "bad":  "arm raised or pointing away from table",
        "base": {1:500, 2:380, 3:520, 4:500, 5:350, 6:350},
        "sweeps": [
            (2, [300, 350, 380, 420, 460]),
            (3, [450, 500, 550, 600]),
            (5, [250, 300, 350, 400]),
        ],
    },
    "pick_table": {
        "desc": "gripper pointing straight down at table surface, arm reaching low",
        "bad":  "gripper horizontal or pointing up",
        "base": {1:500, 2:280, 3:720, 4:500, 5:780, 6:100},
        "sweeps": [
            (2, [200, 240, 280, 320, 360]),
            (3, [680, 720, 760, 800]),
            (5, [720, 760, 800, 840]),
        ],
    },
    "reach_left": {
        "desc": "arm extended horizontally to the LEFT side of the frame",
        "bad":  "arm pointing right or up",
        "base": {1:180, 2:350, 3:650, 4:300, 5:550, 6:350},
        "sweeps": [
            (1, [100, 150, 180, 220, 260]),  # base full left
            (2, [300, 350, 400]),
        ],
    },
    "reach_right": {
        "desc": "arm extended horizontally to the RIGHT side of the frame",
        "bad":  "arm pointing left or up",
        "base": {1:820, 2:350, 3:650, 4:700, 5:550, 6:350},
        "sweeps": [
            (1, [740, 780, 820, 860, 900]),  # base full right
            (2, [300, 350, 400]),
        ],
    },
    "place_bin": {
        "desc": "arm extended to the LEFT and slightly downward, over a bin on the left",
        "bad":  "arm pointing right or straight up",
        "base": {1:220, 2:380, 3:620, 4:380, 5:580, 6:100},
        "sweeps": [
            (1, [150, 200, 250, 300]),
            (2, [330, 370, 410, 450]),
        ],
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print("  AUTO SERVO FINDER — Hiwonder xArm 6DOF")
    print("  Cosmos Reason2 scores each position automatically")
    print("=" * 60)

    h = _http_get(f"{PI}/health", t=5)
    if "error" in h:
        print(f"ERROR: Cannot reach Pi: {h['error']}")
        sys.exit(1)
    print(f"✅ Agent: sim={h.get('xarm_simulation')} cam={h.get('camera')}")

    h2 = _http_post(R2.replace("/reason","") + "/health", {}, t=5)
    print(f"✅ R2: {h2.get('status','?')}")
    print()

    final_positions = {}

    for pose_name, cfg in POSES.items():
        print(f"\n{'='*60}")
        print(f"  FINDING: {pose_name.upper()}")
        print(f"  Target: {cfg['desc']}")
        print(f"{'='*60}")

        # Start from base position
        current = dict(cfg["base"])
        move_group(current, dur=1500)
        time.sleep(2.0)

        # Get initial description
        img = snapshot()
        desc = r2_describe(img)
        init_score = r2_score(img, cfg["desc"], cfg.get("bad",""))
        print(f"  Initial: score={init_score:.2f}  R2: '{desc}'")

        # Sweep each servo in order
        for servo_id, values in cfg["sweeps"]:
            print(f"  Sweeping servo {servo_id}...")
            best_val, best_score = sweep_servo(
                servo_id, values, current,
                cfg["desc"], cfg.get("bad", "")
            )
            current[servo_id] = best_val
            print(f"  → Best s{servo_id}={best_val} score={best_score:.2f}")

        # Final confirmation
        move_group(current, dur=1000)
        time.sleep(1.5)
        img = snapshot()
        final_score = r2_score(img, cfg["desc"], cfg.get("bad",""))
        final_desc  = r2_describe(img)
        print(f"\n  ✅ FINAL {pose_name}: {current}")
        print(f"     score={final_score:.2f}  R2: '{final_desc}'")

        final_positions[pose_name] = current
        time.sleep(0.5)

    # Return home
    move_group({1:500,2:500,3:500,4:500,5:500,6:350}, dur=1500)

    # ── Print result ──────────────────────────────────────────────────────────
    print("\n\n" + "=" * 60)
    print("  FINAL CALIBRATED POSITIONS — paste into neurolinux_agent_read.py")
    print("=" * 60)
    print("\nNAMED_POSITIONS = {")
    for name, servos in final_positions.items():
        srv = ", ".join(f"{k}: {v}" for k,v in sorted(servos.items()))
        print(f'    "{name}": {{{srv}}},')
    # Keep unchanged
    for name, srv in [
        ("ready",        {1:500,2:600,3:400,4:500,5:450,6:350}),
        ("park",         {1:500,2:850,3:150,4:500,5:200,6:350}),
        ("reach_forward",{1:500,2:350,3:650,4:500,5:550,6:350}),
        ("grip_open",    {6:100}),
        ("grip_close",   {6:550}),
    ]:
        if name not in final_positions:
            s = ", ".join(f"{k}: {v}" for k,v in sorted(srv.items()))
            print(f'    "{name}": {{{s}}},')
    print("}")

    # Save to file
    out = {k: v for k,v in final_positions.items()}
    with open("servo_calibration_result.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"\n✅ Saved to servo_calibration_result.json")
    print("   Run: python push_both.py  to deploy")

if __name__ == "__main__":
    main()
