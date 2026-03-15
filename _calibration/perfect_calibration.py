#!/usr/bin/env python3
"""
Perfect Auto Servo Calibration — Hiwonder xArm 6DOF
=====================================================
3-pass calibration per pose:
  Pass 1 COARSE  — sweep each servo in steps of 50 across full range
  Pass 2 FINE    — sweep ±75 around coarse best in steps of 15
  Pass 3 JOINT   — random-restart joint optimization ±40 per servo

Cosmos Reason2 scores every candidate. Target: >=0.95 per pose.

Usage:
  python perfect_calibration.py              # all poses
  python perfect_calibration.py wave_up      # single pose
"""
import json, time, sys, re, random
import urllib.request

PI = "http://192.168.1.163:8085"
R2 = "http://192.168.1.160:8101/reason"

JOINT_LIMITS = {1:(0,1000), 2:(100,900), 3:(100,900), 4:(0,1000), 5:(100,900), 6:(100,600)}

def _get(url, t=8):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:80]}

def _post(url, body, t=15):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(url, data=data, headers={"Content-Type":"application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e:
        return {"error": str(e)[:80]}

def clamp(sid, v):
    lo, hi = JOINT_LIMITS.get(sid, (0,1000))
    return max(lo, min(hi, int(v)))

def move(servos: dict, dur=700):
    _post(f"{PI}/arm/group_move",
          {"positions": {str(k): v for k,v in servos.items()}, "duration_ms": dur})

def snap() -> str:
    return _get(f"{PI}/camera/snapshot", t=6).get("image_base64", "")

def score(img: str, desc: str, bad: str = "") -> float:
    if not img:
        return 0.0
    prompt = (
        "xArm 6DOF robot on wooden table, camera faces front. "
        f"GOAL: {desc}. "
        + (f"BAD (score low if this): {bad}. " if bad else "")
        + "Score match 0.0-1.0. Reply ONLY with number like 0.8"
    )
    d = _post(R2, {"query": prompt, "image_base64": img, "max_tokens": 8, "use_think": False})
    m = re.search(r'(\d+\.?\d*)', d.get("response", "0.5"))
    if m:
        v = float(m.group(1))
        return min(1.0, v if v <= 1.0 else v / 10.0)
    return 0.5

def describe(img: str) -> str:
    d = _post(R2, {"query": "xArm on table. Describe arm pose in 8 words.",
                   "image_base64": img, "max_tokens": 20, "use_think": False})
    return d.get("response", "?")[:80]

def bbar(sc):
    return "#" * int(sc * 20)

def sweep_servo(sid, vals, current, desc, bad, settle=0.80):
    best_v, best_s = current.get(sid, 500), 0.0
    for v in vals:
        s = dict(current); s[sid] = clamp(sid, v)
        move(s, 600); time.sleep(settle)
        sc = score(snap(), desc, bad)
        print(f"    s{sid}={v:4d}  {sc:.2f}  [{bbar(sc):<20}]")
        if sc > best_s:
            best_s = sc; best_v = v
    return best_v, best_s

def joint_refine(current, ranges, desc, bad, n=15):
    move(current, 800); time.sleep(1.2)
    best_c, best_s = dict(current), score(snap(), desc, bad)
    print(f"  Joint baseline: {best_s:.2f}")
    for i in range(n):
        cand = dict(best_c)
        for sid in random.sample(list(ranges.keys()), k=min(3, len(ranges))):
            lo, hi = ranges[sid]
            cand[sid] = clamp(sid, cand[sid] + random.randint(-40, 40))
        move(cand, 600); time.sleep(0.80)
        sc = score(snap(), desc, bad)
        marker = " ↑ BEST" if sc > best_s else ""
        print(f"  [{i+1:2d}] {cand}  {sc:.2f}{marker}")
        if sc > best_s:
            best_s = sc; best_c = dict(cand)
        if best_s >= 0.98:
            break
    return best_c, best_s

# ── Pose definitions ──────────────────────────────────────────────────────────
# ranges: {servo_id: (search_lo, search_hi)}
POSES = {
    "home": {
        "desc": "arm fully upright vertical like a flagpole, gripper pointing straight up at ceiling",
        "bad":  "arm bent forward, low, or tilted sideways",
        "base": {1:500, 2:500, 3:400, 4:500, 5:400, 6:350},
        "ranges": {2:(400,700), 3:(300,600), 5:(300,600)},
    },
    "wave_up": {
        "desc": "arm raised as HIGH as possible, gripper pointing upward toward ceiling, like hand raised in class",
        "bad":  "arm horizontal, near table, or pointing sideways or down",
        "base": {1:500, 2:700, 3:200, 4:500, 5:200, 6:350},
        "ranges": {2:(550,870), 3:(100,400), 5:(100,350)},
    },
    "wave_side": {
        "desc": "arm raised high AND rotated to RIGHT side, gripper up, like waving at audience on the right",
        "bad":  "arm low, pointing left, or not raised high",
        "base": {1:750, 2:700, 3:350, 4:550, 5:300, 6:350},
        "ranges": {1:(550,900), 2:(600,850), 4:(400,700)},
    },
    "inspect": {
        "desc": "arm angled downward, gripper pointing DOWN at the table surface directly below",
        "bad":  "arm raised up, horizontal, or pointing away",
        "base": {1:500, 2:460, 3:600, 4:500, 5:300, 6:350},
        "ranges": {2:(300,600), 3:(450,750), 5:(150,450)},
    },
    "pick_table": {
        "desc": "gripper pointing STRAIGHT DOWN at table surface, arm reaching as low as possible to table",
        "bad":  "gripper horizontal, sideways, raised, or pointing at camera",
        "base": {1:500, 2:240, 3:760, 4:500, 5:720, 6:100},
        "ranges": {2:(100,400), 3:(600,870), 5:(600,870)},
    },
    "reach_left": {
        "desc": "arm extended horizontally to the LEFT side of frame, gripper pointing LEFT",
        "bad":  "arm pointing right, up, or toward camera",
        "base": {1:100, 2:300, 3:650, 4:300, 5:550, 6:350},
        "ranges": {1:(100,300), 2:(200,450), 4:(150,450)},
    },
    "reach_right": {
        "desc": "arm extended horizontally to the RIGHT side of frame, gripper pointing RIGHT",
        "bad":  "arm pointing left, up, or toward camera",
        "base": {1:900, 2:400, 3:650, 4:700, 5:550, 6:350},
        "ranges": {1:(700,900), 2:(200,450), 4:(550,800)},
    },
    "place_bin": {
        "desc": "arm extended to LEFT, gripper angled slightly downward, reaching over a bin on the left side",
        "bad":  "arm pointing right, straight up, or toward camera",
        "base": {1:200, 2:370, 3:620, 4:300, 5:580, 6:100},
        "ranges": {1:(100,400), 2:(250,500), 4:(150,450)},
    },
    "ready": {
        "desc": "arm in neutral ready position, slight forward lean, gripper at mid height, relaxed posture",
        "bad":  "arm fully upright or fully extended low",
        "base": {1:500, 2:600, 3:400, 4:500, 5:450, 6:350},
        "ranges": {2:(450,750), 3:(300,550), 5:(300,600)},
    },
}

def calibrate_pose(name, cfg):
    print(f"\n{'='*64}")
    print(f"  CALIBRATING: {name.upper()}")
    print(f"  GOAL: {cfg['desc']}")
    print(f"{'='*64}")

    cur  = dict(cfg["base"])
    desc = cfg["desc"]
    bad  = cfg.get("bad", "")
    rngs = cfg["ranges"]

    move(cur, 1500); time.sleep(2.2)
    img0 = snap()
    sc0  = score(img0, desc, bad)
    print(f"  Start: {sc0:.2f}  '{describe(img0)}'")

    if sc0 >= 0.99:
        print("  ✅ Already perfect")
        return cur, sc0

    # ── Pass 1: coarse (step 50) ──────────────────────────────────────────────
    print(f"\n  ── Pass 1: Coarse (step=50) ──")
    for sid, (lo, hi) in rngs.items():
        vals = list(range(lo, hi+1, 50))
        bv, bs = sweep_servo(sid, vals, cur, desc, bad, settle=0.80)
        cur[sid] = bv
        print(f"  → s{sid}={bv} ({bs:.2f})")
    move(cur, 800); time.sleep(1.2)
    sc1 = score(snap(), desc, bad)
    print(f"  Pass 1 score: {sc1:.2f}")
    if sc1 >= 0.99:
        return cur, sc1

    # ── Pass 2: fine (step 15, ±80) ──────────────────────────────────────────
    print(f"\n  ── Pass 2: Fine (step=15) ──")
    for sid in rngs:
        lo2 = clamp(sid, cur[sid] - 80)
        hi2 = clamp(sid, cur[sid] + 80)
        vals = list(range(lo2, hi2+1, 15))
        bv, bs = sweep_servo(sid, vals, cur, desc, bad, settle=0.75)
        cur[sid] = bv
        print(f"  → s{sid}={bv} ({bs:.2f})")
    move(cur, 800); time.sleep(1.2)
    sc2 = score(snap(), desc, bad)
    print(f"  Pass 2 score: {sc2:.2f}")
    if sc2 >= 0.97:
        return cur, sc2

    # ── Pass 3: joint random-restart ─────────────────────────────────────────
    print(f"\n  ── Pass 3: Joint optimization (15 restarts) ──")
    cur, sc3 = joint_refine(cur, rngs, desc, bad, n=15)
    print(f"  Pass 3 score: {sc3:.2f}")

    # Final verification (2 averaged scores)
    move(cur, 1000); time.sleep(1.5)
    img_f = snap()
    sc_f  = (score(img_f, desc, bad) + score(img_f, desc, bad)) / 2
    print(f"\n  ✅ {name}: {sc_f:.2f}  '{describe(img_f)}'")
    print(f"     {cur}")
    return cur, sc_f


def save_and_print(positions):
    # Keep fixed positions not being tuned
    FIXED = {
        "grip_open":  {6: 100},
        "grip_close": {6: 550},
        "park":       {1:500, 2:850, 3:150, 4:500, 5:200, 6:350},
        "reach_forward": {1:500, 2:350, 3:650, 4:500, 5:550, 6:350},
    }
    print("\n\n" + "="*64)
    print("  FINAL NAMED_POSITIONS — paste into neurolinux_agent_read.py")
    print("="*64)
    print("\nNAMED_POSITIONS = {")
    for name, servos in positions.items():
        s = ", ".join(f"{k}: {v}" for k,v in sorted(servos.items()))
        print(f'    "{name}": {{{s}}},')
    for name, servos in FIXED.items():
        if name not in positions:
            s = ", ".join(f"{k}: {v}" for k,v in sorted(servos.items()))
            print(f'    "{name}": {{{s}}},')
    print("}")
    with open("servo_calibration_result.json", "w") as f:
        json.dump(positions, f, indent=2)
    print("\n✅ Saved to servo_calibration_result.json")
    print("   Run: python push_both.py")


def main():
    targets = sys.argv[1:] if len(sys.argv) > 1 else list(POSES.keys())
    bad_t = [t for t in targets if t not in POSES]
    if bad_t:
        print(f"Unknown: {bad_t}  Valid: {list(POSES.keys())}"); sys.exit(1)

    print("="*64)
    print("  PERFECT AUTO CALIBRATION — 3-pass R2-graded")
    print("  Poses:", targets)
    print("="*64)

    h = _get(f"{PI}/health", t=5)
    if "error" in h:
        print(f"ERROR: {h['error']}"); sys.exit(1)
    print(f"✅ Agent: sim={h.get('xarm_simulation')} cam={h.get('camera')}")

    final = {}
    scores = {}
    for name in targets:
        servos, sc = calibrate_pose(name, POSES[name])
        final[name]  = servos
        scores[name] = round(sc, 3)

    # Return home
    move({1:500,2:500,3:400,4:500,5:400,6:350}, 1500)

    print("\n\n" + "="*64)
    print("  CALIBRATION SUMMARY")
    print("="*64)
    for name, sc in scores.items():
        ok = "✅" if sc >= 0.90 else ("⚠️ " if sc >= 0.75 else "❌")
        print(f"  {ok} {name:20s}  score={sc:.3f}  {final[name]}")

    # Auto-apply to neurolinux_agent_read.py
    save_and_print(final)

    # Also auto-patch the agent file
    try:
        agent_path = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
        with open(agent_path, "r") as f:
            src = f.read()

        # Build new NAMED_POSITIONS block
        FIXED = {
            "grip_open":     {6: 100},
            "grip_close":    {6: 550},
            "park":          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350},
            "reach_forward": {1:500, 2:350, 3:650, 4:500, 5:550, 6:350},
        }
        all_pos = dict(final)
        all_pos.update({k:v for k,v in FIXED.items() if k not in all_pos})

        lines = ["# R2 auto-calibrated via perfect_calibration.py — Feb 25 2026\n"]
        score_str = " ".join(f"{k}={v:.2f}" for k,v in scores.items())
        lines.append(f"# Scores: {score_str}\n")
        lines.append("NAMED_POSITIONS = {\n")
        for name, servos in all_pos.items():
            s = ", ".join(f"{k}: {v}" for k,v in sorted(servos.items()))
            lines.append(f'    "{name}": {{{s}}},\n')
        lines.append("}\n")
        new_block = "".join(lines)

        import re as _re
        patched = _re.sub(
            r'# R2 auto-calibrated.*?^NAMED_POSITIONS = \{.*?^\}\n',
            new_block,
            src, flags=_re.DOTALL | _re.MULTILINE
        )
        if patched != src:
            with open(agent_path, "w") as f:
                f.write(patched)
            print(f"\n✅ Auto-patched {agent_path}")
            print("   Run: python push_both.py")
        else:
            print("\n⚠️  Could not auto-patch agent file — paste manually")
    except Exception as e:
        print(f"\n⚠️  Auto-patch failed ({e}) — paste manually")


if __name__ == "__main__":
    main()
