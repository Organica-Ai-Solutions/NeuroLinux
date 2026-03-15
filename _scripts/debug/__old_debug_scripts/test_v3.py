"""Test all v3 features: presets, positions, sequence recorder."""
import urllib.request, json, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://192.168.1.163:8085'

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'{BASE}{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, b={}, t=20):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'{BASE}{p}', data=d, headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

print("="*60)
print("  NeuroLinux Agent v3 - Feature Tests")
print("="*60)

# 1. List presets
print("\n[1] Available presets...")
d = get('/xarm/presets')
print(f"  Presets: {d.get('presets', [])}")

# 2. Servo positions (initial state)
print("\n[2] Current servo positions...")
d = get('/xarm/positions')
print(f"  Connected: {d.get('connected')} | Device: {d.get('device')}")
pos = d.get('positions', {})
labels = d.get('labels', {})
for sid, ang in pos.items():
    print(f"  Servo {sid} ({labels.get(str(sid), sid)}): {ang}°")

# 3. Move to presets
print("\n[3] Testing presets (arm will move)...")
for preset in ['ready', 'inspect', 'reach', 'home']:
    d = post(f'/xarm/preset/{preset}', {'speed': 900})
    if d.get('ok'):
        angles = d.get('angles', {})
        print(f"  '{preset}' ✓ angles: {angles}")
        time.sleep(1.5)
    else:
        print(f"  '{preset}' ✗ {d.get('error', d)}")

# 4. Verify positions updated
print("\n[4] Positions after presets...")
d = get('/xarm/positions')
pos = d.get('positions', {})
print(f"  State: {dict(pos)}")

# 5. Sequence recorder test
print("\n[5] Sequence recorder test (arm will move through poses)...")
# Start recording
d = post('/xarm/record/start')
print(f"  Start: {d.get('status')}")

# Move to pose 1 via preset, save keyframe
post('/xarm/preset/ready', {'speed': 900}); time.sleep(1.5)
d = post('/xarm/record/keyframe', {'speed': 800, 'delay': 0.8})
print(f"  Keyframe 1: {d.get('keyframes')} saved | angles: {d.get('state', {})}")

# Pose 2
post('/xarm/preset/reach', {'speed': 900}); time.sleep(1.5)
d = post('/xarm/record/keyframe', {'speed': 800, 'delay': 0.8})
print(f"  Keyframe 2: {d.get('keyframes')} saved")

# Pose 3
post('/xarm/preset/inspect', {'speed': 900}); time.sleep(1.5)
d = post('/xarm/record/keyframe', {'speed': 800, 'delay': 0.8})
print(f"  Keyframe 3: {d.get('keyframes')} saved")

# Save sequence
d = post('/xarm/record/stop', {'name': 'demo_loop'})
print(f"  Saved '{d.get('name')}': {d.get('keyframes')} keyframes")

# List sequences
d = get('/xarm/sequences')
print(f"  Sequences: {d}")

# Play it back
print("\n[6] Playing back 'demo_loop' sequence...")
time.sleep(1)
d = post('/xarm/sequence/play', {'name': 'demo_loop', 'speed': 1000})
print(f"  Play: ok={d.get('ok')} steps={d.get('steps_played')}")

# 7. Return home
time.sleep(2)
post('/xarm/preset/home', {'speed': 1000})
print("\n[7] Arm returned home ✓")

# 8. Chat: preset via NL
print("\n[8] NL preset commands via chat...")
nl_tests = [
    ("reach left", "reach_left"),
    ("inspect", "inspect"),
    ("ready position", "ready"),
    ("home", "home"),
]
for cmd, expected in nl_tests:
    d = post('/agent/chat', {'message': cmd}, t=15)
    action = d.get('action', '')
    ok_sym = "✓" if expected in action or d.get('ok') else "?"
    print(f"  '{cmd}' → {action} {ok_sym}: {d.get('response','')[:60]}")
    time.sleep(1.5)

print("\n" + "="*60)
print("  v3 Test Complete!")
print(f"  Dashboard: http://192.168.1.163:8085/")
print("  Robot Arm tab features:")
print("   - Preset buttons: Ready, Reach, Left, Right, Inspect, Pick Zone, High")
print("   - Sequence recorder: Record → Keyframe → Save → Play")
print("   - 🎤 Voice button: click to speak arm commands")
print("   - Servo sliders update in real-time (3s poll)")
print("="*60)
