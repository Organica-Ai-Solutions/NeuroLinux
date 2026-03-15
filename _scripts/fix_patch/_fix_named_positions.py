#!/usr/bin/env python3
"""
Fix the 3 servo positions that crash the arm (mechanical limits).
Uses conservative values known to be safe from memory/session history.
"""
import re, time

AGENT = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"

# Safe values from session memory (pre-calibration, known-good)
# reach_left/right: s2 was too high/low causing elbow collision
# place_bin: s3:620 + s4:316 was causing a mechanical bind
SAFE_FIXES = {
    "reach_left":   {1: 100, 2: 300,  3: 650, 4: 300, 5: 550, 6: 350},
    "reach_right":  {1: 900, 2: 400,  3: 650, 4: 700, 5: 550, 6: 350},
    "place_bin":    {1: 200, 2: 370,  3: 620, 4: 380, 5: 580, 6: 100},
}

src = open(AGENT, encoding="utf-8", errors="replace").read()

for name, servos in SAFE_FIXES.items():
    s = ", ".join(f"{k}: {v}" for k, v in sorted(servos.items()))
    new_line = f'    "{name}": {{{s}}},'
    # Match the existing line for this pose
    pattern = rf'    "{name}": \{{[^}}]+\}},'
    if re.search(pattern, src):
        src = re.sub(pattern, new_line, src)
        print(f"  Fixed: {new_line}")
    else:
        print(f"  WARNING: could not find {name} in file")

open(AGENT, "w", encoding="utf-8").write(src)
print("Done.")
