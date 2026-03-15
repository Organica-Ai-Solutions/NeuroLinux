"""
recal_timed.py — Timed recalibration: no interactive input needed.

For each of the 3 positions, the script gives you a 10-second countdown.
Use the remote controller to play the saved position during that window.
The script reads the hardware servo values when the timer ends.

Run from any terminal: python recal_timed.py
"""
import urllib.request, json, time, sys, paramiko, base64
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PI = 'http://192.168.1.163:8085'
CAPTURE_WINDOW = 10   # seconds to use the remote

def get(path, t=10):
    return json.loads(urllib.request.urlopen(PI+path, timeout=t).read())

def post(path, body, t=15):
    req = urllib.request.Request(PI+path, data=json.dumps(body).encode(),
                                  headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=t).read())

def move_to(pos, ms=1800):
    post('/arm/group_move',
         {'positions': {str(k): v for k,v in pos.items()}, 'duration_ms': ms})
    time.sleep(ms/1000 + 0.6)

def read_hw():
    r = get('/arm/read_hw_positions', t=15)
    # endpoint returns hw_positions key
    raw = r.get('hw_positions', r.get('positions', r.get('current', {})))
    return {int(k): int(v) for k, v in raw.items()}

def countdown(label, seconds):
    print(f"\n  USE REMOTE NOW — playing to: {label}")
    for i in range(seconds, 0, -1):
        print(f"  Capturing in {i:2d}s...", end='\r', flush=True)
        time.sleep(1)
    print("  Capturing now!          ")

def clamp(v, lo=100, hi=900):
    return max(lo, min(hi, int(v)))

print()
print("=" * 60)
print("  NEUROLINUX RECALIBRATION — TIMED MODE")
print("  Workspace: 17 × 20.5 cm")
print("=" * 60)

h = get('/health')
print(f"\n  Arm: physical={not h.get('xarm_simulation')} cam={h.get('camera')}")
if h.get('xarm_simulation'):
    print("  ERROR: Arm in simulation. Reconnecting...")
    post('/arm/reconnect', {})
    time.sleep(3)

print()
print("  You have saved 3 positions on the remote controller:")
print("  Position 1 = HOME  (center, upright, 17×20.5cm reference)")
print("  Position 2 = LEFT  (left edge of workspace)")
print("  Position 3 = RIGHT (right edge of workspace)")

# ── POSITION 1: HOME ───────────────────────────────────────────────────────
print()
print("━" * 60)
print("  CAPTURING HOME (Remote Position 1)")
print("  Press the remote RUN button NOW to play Position 1.")
countdown("HOME (position 1)", CAPTURE_WINDOW)
home_pos = read_hw()
print(f"  HOME captured: {home_pos}")

# ── POSITION 2: LEFT ───────────────────────────────────────────────────────
print()
print("━" * 60)
print("  CAPTURING LEFT EDGE (Remote Position 2)")
print("  Press the remote RUN button NOW to play Position 2.")
countdown("LEFT (position 2)", CAPTURE_WINDOW)
left_pos = read_hw()
print(f"  LEFT captured: {left_pos}")

# Return to home
print("  Returning home...")
move_to(home_pos, ms=1500)

# ── POSITION 3: RIGHT ──────────────────────────────────────────────────────
print()
print("━" * 60)
print("  CAPTURING RIGHT EDGE (Remote Position 3)")
print("  Press the remote RUN button NOW to play Position 3.")
countdown("RIGHT (position 3)", CAPTURE_WINDOW)
right_pos = read_hw()
print(f"  RIGHT captured: {right_pos}")

# Return to home
print("  Returning home...")
move_to(home_pos, ms=1500)

# ── Validate captures ─────────────────────────────────────────────────────
print()
print("━" * 60)
print("  CAPTURED VALUES:")
print(f"  Home:  {home_pos}")
print(f"  Left:  {left_pos}")
print(f"  Right: {right_pos}")

# Sanity check
if not home_pos:
    print("  ERROR: Home position empty — hw read failed. Check arm connection.")
    sys.exit(1)

# ── Derive all positions ───────────────────────────────────────────────────
print()
print("━" * 60)
print("  COMPUTING WORKSPACE POSITIONS")

# Servo values at home
s1h = home_pos.get(1, 500)
s2h = home_pos.get(2, 500)
s3h = home_pos.get(3, 500)
s4h = home_pos.get(4, 500)
s5h = home_pos.get(5, 500)
s6h = home_pos.get(6, 350)

b_left   = left_pos.get(6,  200)
b_right  = right_pos.get(6, 800)
b_center = (b_left + b_right) // 2

print(f"  Base: left={b_left} center={b_center} right={b_right}")
print(f"  Home servos: s2={s2h} s3={s3h} s4={s4h} s5={s5h}")

POSITIONS = {
    'home': home_pos,
    'ready': dict(home_pos),
    'park': {
        1: s1h, 2: clamp(s2h + 350), 3: clamp(s3h - 350),
        4: s4h, 5: clamp(s5h - 200), 6: s6h
    },
    'reach_forward': {
        1: 500, 2: clamp(s2h - 150), 3: clamp(s3h + 200),
        4: s4h, 5: clamp(s5h + 150), 6: b_center
    },
    'reach_left':  left_pos,
    'reach_right': right_pos,
    'pick_table': {
        1: 500, 2: clamp(s2h - 242), 3: clamp(s3h + 233),
        4: s4h, 5: clamp(s5h + 350), 6: b_center
    },
    'place_bin': {
        1: 100, 2: clamp(s2h - 130), 3: clamp(s3h + 220),
        4: clamp(s4h - 120), 5: clamp(s5h + 180), 6: clamp(b_left + 40)
    },
    'inspect': {
        1: 500, 2: clamp(s2h + 125), 3: clamp(s3h - 15),
        4: s4h, 5: clamp(s5h - 165), 6: b_center
    },
    'wave_up': {
        1: 500, 2: clamp(s2h + 334), 3: clamp(s3h - 246),
        4: s4h, 5: clamp(s5h - 175), 6: s6h
    },
    'wave_side': {
        1: 500, 2: clamp(s2h + 162), 3: clamp(s3h - 50),
        4: clamp(s4h - 65), 5: clamp(s5h - 100), 6: clamp(s6h + 134)
    },
    'grip_open':  {1: 100},
    'grip_close': {1: 550},
}

print()
for name, pos in POSITIONS.items():
    print(f"  {name:15}: {dict(sorted(pos.items()))}")

# ── Test derived positions ─────────────────────────────────────────────────
print()
print("━" * 60)
print("  TESTING POSITIONS (5s each, arm will move — watch for safety)")
print("━" * 60)

test_seq = ['reach_forward', 'inspect', 'pick_table', 'place_bin', 'wave_up', 'wave_side']
for name in test_seq:
    print(f"\n  → {name}")
    time.sleep(1)
    move_to(POSITIONS[name], ms=2000)
    actual = read_hw()
    print(f"    actual hw: {actual}")
    time.sleep(1)
    print(f"    ← home")
    move_to(home_pos, ms=1500)

# ── Save calibration ───────────────────────────────────────────────────────
print()
print("━" * 60)
print("  SAVING CALIBRATION")

cal = {
    'workspace_cm': {'width': 17.0, 'depth': 20.5},
    'calibrated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    'named_positions': POSITIONS,
    'base_range': {'left': b_left, 'center': b_center, 'right': b_right},
    'home_raw': home_pos, 'left_raw': left_pos, 'right_raw': right_pos
}

for path in [r"C:\Users\DiegoTorres\Desktop\calibration.json",
             r"C:\Users\DiegoTorres\Desktop\cookoff_repo\calibration.json"]:
    with open(path, 'w') as f:
        json.dump(cal, f, indent=2)
    print(f"  Saved: {path}")

# ── Patch agent on Pi ──────────────────────────────────────────────────────
print()
print("  Patching agent NAMED_POSITIONS ...")

lines = ["NAMED_POSITIONS = {"]
for name, pos in POSITIONS.items():
    pos_str = "{" + ", ".join(f"{k}: {v}" for k, v in sorted(pos.items())) + "}"
    lines.append(f'    "{name}": {pos_str},')
lines.append("}")
named_block = "\n".join(lines)

patch_py = '''import re, sys
with open("/opt/neurolinux/neurolinux_agent.py") as f:
    code = f.read()
new_block = """ + repr(named_block) + """
pattern = r'NAMED_POSITIONS\\s*=\\s*\\{(?:[^{}]|\\{[^{}]*\\})*\\}'
m = re.search(pattern, code, re.DOTALL)
if not m:
    # try multiline nested
    depth=0; start=None
    for i,c in enumerate(code):
        if code[i:i+16]=="NAMED_POSITIONS ": start=i
        if start and c=="{": depth+=1
        elif start and c=="}":
            depth-=1
            if depth==0:
                m=type("M",[],{"start":lambda s:start,"end":lambda s:i+1})()
                break
if not m:
    print("ERROR: not found"); sys.exit(1)
s=m.start() if callable(m.start) else m.start
e=m.end() if callable(m.end) else m.end
new_code=code[:s]+new_block+code[e:]
with open("/opt/neurolinux/neurolinux_agent.py","w") as f:
    f.write(new_code)
print("PATCHED OK")
'''
# Replace repr marker
patch_py = patch_py.replace('""" + repr(named_block) + """', repr(named_block))

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='neurolinux', password='neurolinux',
            timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)

def srun(cmd, t=20):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', errors='replace').strip()

b64 = base64.b64encode(patch_py.encode()).decode()
result = srun(f"echo '{b64}' | base64 -d | python3 2>&1")
print(f"  Patch: {result}")

# Update agents_coms.md
note = (f"\n\n---\n## RECALIBRATION {time.strftime('%Y-%m-%d %H:%M')}\n"
        f"Home: {home_pos}\nLeft: {left_pos}\nRight: {right_pos}\n"
        f"Base: {b_left}-{b_center}-{b_right} | ws=17x20.5cm\n")
srun(f"printf '%s' {repr(note)} >> ~/Desktop/agents_coms.md 2>/dev/null || true")

# Restart agent
print("  Restarting agent...")
srun("echo neurolinux | sudo -S systemctl restart neurolinux-agent 2>&1")
time.sleep(8)

# Verify
h2 = get('/health')
r2 = post('/arm/named/home', {})
print(f"  Agent: sim={h2.get('xarm_simulation')}")
print(f"  /arm/named/home: {r2.get('ok')}")

ssh.close()

print()
print("=" * 60)
print("  RECALIBRATION COMPLETE")
print(f"  Home:  {home_pos}")
print(f"  Left:  {left_pos}")
print(f"  Right: {right_pos}")
print(f"  13 positions saved. Workspace 17 × 20.5 cm.")
print("=" * 60)
