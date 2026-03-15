#!/usr/bin/env python3
"""
Interactive arm jog calibration tool.
Commands:
  <pose>          — move to named pose   (e.g. "home", "wave_up", "wave_side")
  <servo> <val>   — set servo directly   (e.g. "1 650", "2 400")
  +<servo> <n>    — increment servo n    (e.g. "+1 20")
  -<servo> <n>    — decrement servo n    (e.g. "-2 30")
  save <pose>     — save current servos as named pose
  show            — print current servo positions
  list            — print all named poses
  test wave       — run wave sequence
  q               — quit and print final NAMED_POSITIONS block

All changes are saved to a local session file and auto-patched into
neurolinux_agent_read.py when you quit.
"""
import json, time, urllib.request, sys, os, re

PI     = "http://192.168.1.163:8085"
AGENT  = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
MOVES_MS = 1200

NAMED = {
    "home":          {1:500, 2:500, 3:400, 4:500, 5:400, 6:350},
    "ready":         {1:500, 2:484, 3:433, 4:500, 5:432, 6:350},
    "park":          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350},
    "reach_forward": {1:500, 2:350, 3:650, 4:500, 5:550, 6:350},
    "reach_left":    {1:100, 2:300, 3:650, 4:300, 5:550, 6:350},
    "reach_right":   {1:900, 2:400, 3:650, 4:700, 5:550, 6:350},
    "pick_table":    {1:500, 2:258, 3:633, 4:500, 5:758, 6:100},
    "inspect":       {1:500, 2:625, 3:385, 4:500, 5:235, 6:350},
    "wave_up":       {1:500, 2:834, 3:154, 4:500, 5:225, 6:350},
    "wave_side":     {1:634, 2:662, 3:350, 4:435, 5:300, 6:350},
    "grip_open":     {6:100},
    "grip_close":    {6:550},
    "place_bin":     {1:200, 2:370, 3:620, 4:380, 5:580, 6:100},
}

LIMITS = {1:(0,1000), 2:(100,900), 3:(100,900), 4:(0,1000), 5:(100,900), 6:(100,600)}

# Current live servo state
current = dict(NAMED["home"])


def clamp(sid, val):
    lo, hi = LIMITS.get(sid, (0, 1000))
    return max(lo, min(hi, val))


def post(url, body, t=8):
    data = json.dumps(body).encode()
    req  = urllib.request.Request(url, data=data,
                                  headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e:
        return {"ok": False, "error": str(e)[:80]}


def move(positions, dur=MOVES_MS):
    r = post(f"{PI}/arm/group_move",
             {"positions": {str(k): v for k, v in positions.items()},
              "duration_ms": dur})
    if r.get("ok"):
        current.update(positions)
    return r.get("ok", False)


def show_current():
    print(f"  Current: { {k:v for k,v in sorted(current.items())} }")


def show_all():
    print("\n  NAMED POSITIONS:")
    for name, pos in NAMED.items():
        s = ", ".join(f"s{k}:{v}" for k,v in sorted(pos.items()))
        print(f"    {name:16s}  {s}")
    print()


def goto(name):
    pos = NAMED.get(name)
    if not pos:
        print(f"  Unknown pose: {name}")
        return False
    # Merge with current (partial poses like grip_open only move servo 6)
    merged = dict(current)
    merged.update(pos)
    ok = move(pos, dur=1400)
    if ok:
        print(f"  -> {name}  {pos}")
    else:
        print(f"  ERROR moving to {name}")
    return ok


def save_pose(name):
    NAMED[name] = dict(current)
    print(f"  Saved '{name}': {current}")


def patch_agent():
    try:
        src = open(AGENT, encoding="utf-8", errors="replace").read()
        lines  = ["# Hand-jogged calibration — " + time.strftime("%b %d %Y %H:%M") + "\n"]
        lines += ["NAMED_POSITIONS = {\n"]
        for pname, servos in NAMED.items():
            s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
            lines.append(f'    "{pname}": {{{s}}},\n')
        lines.append("}\n")
        new_block = "".join(lines)
        patched = re.sub(
            r'(?:# (?:Hand-jogged|Hand-eye|R2 auto|P-control)[^\n]*\n)?NAMED_POSITIONS\s*=\s*\{[^#]*?\n\}',
            new_block, src, flags=re.DOTALL
        )
        if patched != src:
            open(AGENT, "w", encoding="utf-8").write(patched)
            print(f"  [OK] Patched {AGENT}")
        else:
            print("  [WARN] Regex didn't match — printing block for manual paste:")
            print(new_block)
    except Exception as e:
        print(f"  [ERR] patch failed: {e}")


def print_block():
    print("\n" + "="*60)
    print("  NAMED_POSITIONS = {")
    for pname, servos in NAMED.items():
        s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
        print(f'    "{pname}": {{{s}}},')
    print("  }")
    print("="*60)


# ── Main REPL ─────────────────────────────────────────────────────────────────
print("\nArm jog calibration — type 'q' to quit, 'list' to see all poses")
print("Servo map: 1=base_rot  2=shoulder  3=elbow  4=wrist_rot  5=wrist_ud  6=gripper")
print("Examples:  wave_up  |  1 650  |  +2 30  |  save wave_up  |  test wave\n")

# Start at home
goto("home")
show_current()

while True:
    try:
        raw = input("\n> ").strip()
    except (EOFError, KeyboardInterrupt):
        break

    if not raw:
        continue
    if raw == "q":
        break
    if raw == "show":
        show_current()
        continue
    if raw == "list":
        show_all()
        continue

    # save <pose>
    if raw.startswith("save "):
        name = raw[5:].strip()
        save_pose(name)
        continue

    # test wave
    if raw == "test wave":
        print("  Running wave sequence...")
        goto("home");     time.sleep(1.2)
        goto("wave_up");  time.sleep(0.9)
        goto("wave_side");time.sleep(0.7)
        goto("wave_up");  time.sleep(0.6)
        goto("wave_side");time.sleep(0.6)
        goto("wave_up");  time.sleep(0.5)
        goto("home")
        print("  Wave done.")
        continue

    # test pick
    if raw == "test pick":
        print("  Running pick sequence...")
        goto("home");       time.sleep(1.2)
        goto("grip_open");  time.sleep(0.6)
        goto("pick_table"); time.sleep(1.8)
        goto("grip_close"); time.sleep(0.9)
        goto("ready");      time.sleep(1.3)
        goto("place_bin");  time.sleep(1.4)
        goto("grip_open");  time.sleep(0.6)
        goto("home")
        print("  Pick done.")
        continue

    # test all
    if raw == "test all":
        print("  Running full demo sequence...")
        goto("home");       time.sleep(1.2)
        # Wave
        goto("wave_up");    time.sleep(0.9)
        goto("wave_side");  time.sleep(0.7)
        goto("wave_up");    time.sleep(0.6)
        goto("wave_side");  time.sleep(0.6)
        goto("wave_up");    time.sleep(0.5)
        goto("home");       time.sleep(1.0)
        # Inspect
        goto("inspect");    time.sleep(1.5)
        goto("home");       time.sleep(1.0)
        # Pick and place
        goto("grip_open");  time.sleep(0.6)
        goto("pick_table"); time.sleep(1.8)
        goto("grip_close"); time.sleep(0.9)
        goto("ready");      time.sleep(1.3)
        goto("place_bin");  time.sleep(1.4)
        goto("grip_open");  time.sleep(0.6)
        goto("home")
        print("  Full sequence done.")
        continue

    # Named pose  (e.g. "home", "wave_up")
    if raw in NAMED:
        goto(raw)
        show_current()
        continue

    # +servo delta  or  -servo delta  (e.g. "+1 20", "-2 30")
    m = re.match(r'^([+-])(\d)\s+(\d+)$', raw)
    if m:
        sign  = 1 if m.group(1) == "+" else -1
        sid   = int(m.group(2))
        delta = int(m.group(3))
        newval = clamp(sid, current.get(sid, 500) + sign * delta)
        ok = move({sid: newval})
        print(f"  s{sid}: {current.get(sid,500) - sign*delta} -> {newval}  {'OK' if ok else 'ERR'}")
        show_current()
        continue

    # servo val  (e.g. "1 650")
    m = re.match(r'^(\d)\s+(\d+)$', raw)
    if m:
        sid = int(m.group(1))
        val = clamp(sid, int(m.group(2)))
        ok  = move({sid: val})
        print(f"  s{sid} -> {val}  {'OK' if ok else 'ERR'}")
        show_current()
        continue

    print(f"  ? Unknown command: '{raw}'")

# ── Exit ──────────────────────────────────────────────────────────────────────
print_block()
patch_agent()
print("\nDone. Run push_both.py to deploy to Pi.")
