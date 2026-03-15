"""
capture_left_right.py — Capture positions 2 (left) and 3 (right) from remote.
Gives 20 seconds per position. Press Run on remote IMMEDIATELY when you see
'USE REMOTE NOW'.

Current home: {1:350, 2:500, 3:500, 4:500, 5:500, 6:500}
"""
import urllib.request, json, time, sys, paramiko, base64
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PI = 'http://192.168.1.163:8085'
WINDOW = 20   # seconds

def get(path, t=12):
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
    raw = r.get('hw_positions', r.get('positions', r.get('current', {})))
    return {int(k): int(v) for k, v in raw.items()}

HOME = {1:350, 2:500, 3:500, 4:500, 5:500, 6:500}
def clamp(v): return max(100, min(900, int(v)))

print()
print("=" * 60)
print("  CAPTURE LEFT + RIGHT WORKSPACE EDGES")
print("  20-second window each. Press remote Run IMMEDIATELY")
print("  when you see USE REMOTE NOW.")
print("=" * 60)

# ── Capture LEFT (position 2) ─────────────────────────────────────────────
print()
print("━" * 60)
print("  READY FOR LEFT (Remote Position 2)")
print()
print("  *** GET REMOTE IN HAND NOW ***")
print()
time.sleep(3)
print("  !! USE REMOTE NOW !! Press Run → Position 2 (LEFT) !!")
for i in range(WINDOW, 0, -1):
    print(f"  Reading in {i:2d}s...", end='\r', flush=True)
    time.sleep(1)
print("  Capturing LEFT...              ")
left_pos = read_hw()
print(f"  LEFT: {left_pos}")

move_to(HOME, ms=1500)
time.sleep(2)

# ── Capture RIGHT (position 3) ────────────────────────────────────────────
print()
print("━" * 60)
print("  READY FOR RIGHT (Remote Position 3)")
print()
print("  *** GET REMOTE IN HAND NOW ***")
print()
time.sleep(3)
print("  !! USE REMOTE NOW !! Press Run → Position 3 (RIGHT) !!")
for i in range(WINDOW, 0, -1):
    print(f"  Reading in {i:2d}s...", end='\r', flush=True)
    time.sleep(1)
print("  Capturing RIGHT...              ")
right_pos = read_hw()
print(f"  RIGHT: {right_pos}")

move_to(HOME, ms=1500)

# ── Validate ──────────────────────────────────────────────────────────────
print()
print("━" * 60)
b_left   = left_pos.get(6, 200)
b_right  = right_pos.get(6, 800)
b_center = (b_left + b_right) // 2

if left_pos == HOME or right_pos == HOME:
    print("  WARNING: Position unchanged — remote may not have been pressed.")
    print(f"  Left=home: {left_pos == HOME} | Right=home: {right_pos == HOME}")
    print("  Using fallback left=200, right=800 for 17cm workspace.")
    b_left, b_right, b_center = 200, 800, 500

print(f"  Base rotation: left={b_left} | center={b_center} | right={b_right}")
print(f"  17cm workspace span = {b_right - b_left} servo units")

# ── Rebuild all positions ─────────────────────────────────────────────────
s2h = HOME[2]; s3h = HOME[3]; s4h = HOME[4]; s5h = HOME[5]; s6h = HOME[6]

POSITIONS = {
    'home':          HOME,
    'ready':         dict(HOME),
    'park':          {1:HOME[1], 2:clamp(s2h+350), 3:clamp(s3h-350), 4:s4h, 5:clamp(s5h-200), 6:s6h},
    'reach_forward': {1:500, 2:clamp(s2h-150), 3:clamp(s3h+200), 4:s4h, 5:clamp(s5h+150), 6:b_center},
    'reach_left':    left_pos if left_pos != HOME else {1:500, 2:clamp(s2h-100), 3:clamp(s3h+150), 4:s4h, 5:clamp(s5h+100), 6:b_left},
    'reach_right':   right_pos if right_pos != HOME else {1:500, 2:clamp(s2h-100), 3:clamp(s3h+150), 4:s4h, 5:clamp(s5h+100), 6:b_right},
    'pick_table':    {1:500, 2:clamp(s2h-242), 3:clamp(s3h+233), 4:s4h, 5:clamp(s5h+350), 6:b_center},
    'place_bin':     {1:100, 2:clamp(s2h-130), 3:clamp(s3h+220), 4:clamp(s4h-120), 5:clamp(s5h+180), 6:clamp(b_left+40)},
    'inspect':       {1:500, 2:clamp(s2h+125), 3:clamp(s3h-15), 4:s4h, 5:clamp(s5h-165), 6:b_center},
    'wave_up':       {1:500, 2:clamp(s2h+334), 3:clamp(s3h-246), 4:s4h, 5:clamp(s5h-175), 6:s6h},
    'wave_side':     {1:500, 2:clamp(s2h+162), 3:clamp(s3h-50), 4:clamp(s4h-65), 5:clamp(s5h-100), 6:clamp(s6h+134)},
    'grip_open':     {1:100},
    'grip_close':    {1:550},
}

print()
print("  Updated positions:")
for name, pos in POSITIONS.items():
    print(f"  {name:15}: {dict(sorted(pos.items()))}")

# ── Save and patch ────────────────────────────────────────────────────────
cal = {
    'workspace_cm': {'width': 17.0, 'depth': 20.5},
    'calibrated_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    'named_positions': POSITIONS,
    'base_range': {'left': b_left, 'center': b_center, 'right': b_right},
    'home_raw': HOME, 'left_raw': left_pos, 'right_raw': right_pos
}
for path in [r"C:\Users\DiegoTorres\Desktop\calibration.json",
             r"C:\Users\DiegoTorres\Desktop\cookoff_repo\calibration.json"]:
    with open(path, 'w') as f:
        json.dump(cal, f, indent=2)

lines = ["NAMED_POSITIONS = {"]
for name, pos in POSITIONS.items():
    pos_str = "{" + ", ".join(f"{k}: {v}" for k,v in sorted(pos.items())) + "}"
    lines.append(f'    "{name}": {pos_str},')
lines.append("}")
named_block = "\n".join(lines)

patch_py = (
    'import re,sys\n'
    'f=open("/opt/neurolinux/neurolinux_agent.py");code=f.read();f.close()\n'
    'new_block=' + repr(named_block) + '\n'
    'pattern=r"NAMED_POSITIONS\\s*=\\s*\\{(?:[^{}]|\\{[^{}]*\\})*\\}"\n'
    'm=re.search(pattern,code,re.DOTALL)\n'
    'if not m: print("ERROR: not found"); sys.exit(1)\n'
    'new_code=code[:m.start()]+new_block+code[m.end():]\n'
    'open("/opt/neurolinux/neurolinux_agent.py","w").write(new_code)\n'
    'print("PATCHED OK")\n'
)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='neurolinux', password='neurolinux',
            timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)
def srun(cmd, t=20):
    _, o, e = ssh.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', errors='replace').strip()

b64 = base64.b64encode(patch_py.encode()).decode()
print('\n  Patching agent...')
print(' ', srun(f"echo '{b64}' | base64 -d | python3 2>&1"))
srun("echo neurolinux | sudo -S systemctl restart neurolinux-agent 2>&1")
time.sleep(8)
r = post('/arm/named/home', {})
print(f"  Home move: ok={r.get('ok')}")
ssh.close()

print()
print("=" * 60)
print("  DONE. Base range:", b_left, "→", b_center, "→", b_right)
print("  Calibration.json saved. Agent patched and restarted.")
print("=" * 60)
