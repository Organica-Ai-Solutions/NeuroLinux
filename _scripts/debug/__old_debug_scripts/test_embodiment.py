"""
Test the full embodiment loop: Camera → Cosmos → xArm
Also tests NL chat arm commands.
"""
import urllib.request, json, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://192.168.1.163:8085'

def get(path, timeout=8):
    try:
        return json.loads(urllib.request.urlopen(f'{BASE}{path}', timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

def post(path, body={}, timeout=30):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f'{BASE}{path}', data=data,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

print("="*60)
print("  Full Embodiment Loop Test")
print("="*60)

# 1. Confirm all systems ready
print("\n[1] System status...")
h = get('/health')
print(f"  xArm:   {h.get('xarm')} ✓" if h.get('xarm') else "  xArm:   NOT CONNECTED ✗")
cam = h.get('camera', {})
print(f"  Camera: available={cam.get('available')} ✓" if cam.get('available') else "  Camera: NOT AVAILABLE ✗")
print(f"  NIS:    {h.get('nis_url')}")

# 2. NL arm commands
print("\n[2] Natural language arm control...")
nl_tests = [
    "wave",
    "open gripper",
    "close gripper",
    "lift arm",
    "lower arm",
    "xarm home",
]
for cmd in nl_tests:
    d = post('/agent/chat', {'message': cmd})
    status = "✓" if d.get('ok') != False else "✗"
    print(f"  '{cmd}' → {d.get('action','?')} {status}: {d.get('response','')[:60]}")
    time.sleep(2.5)

# 3. Camera→Cosmos→Arm loop (analysis only first, no execute to be safe)
print("\n[3] Cosmos vision analysis (analyze only, no arm movement)...")
d = post('/camera/cosmos-arm', {'execute': False, 'query': 'What objects do you see? Describe the scene.'}, timeout=45)
if 'error' in d:
    print(f"  Error: {d['error']}")
else:
    scene = d.get('scene_description', 'No description')
    recs = d.get('action_recommendations', [])
    conf = d.get('confidence', 0)
    has_img = bool(d.get('image_base64'))
    print(f"  Image captured: {has_img} ✓" if has_img else "  Image: None ✗")
    print(f"  Scene: {scene[:100]}")
    print(f"  Confidence: {conf:.2%}")
    print(f"  Recommendations: {recs}")
    arm = d.get('arm', {})
    print(f"  Arm connected: {arm.get('connected')} | Executed: {arm.get('executed')} actions")

# 4. Full embodiment loop WITH arm movement
print("\n[4] FULL LOOP: Camera → Cosmos → xArm (ARM WILL MOVE)...")
print("    Arm moving in 3 seconds...")
time.sleep(3)
d = post('/camera/cosmos-arm', {
    'execute': True,
    'speed': 900,
    'max_actions': 2,
    'query': 'What should a robot arm do to interact with objects in this scene?'
}, timeout=60)

if 'error' in d:
    print(f"  Error: {d['error']}")
elif d.get('error'):
    print(f"  Cosmos error (arm still connected): {d.get('error')}")
    arm = d.get('arm', {})
    print(f"  Arm: {arm}")
else:
    scene = d.get('scene_description', 'No description')
    recs = d.get('action_recommendations', [])
    conf = d.get('confidence', 0)
    arm = d.get('arm', {})
    print(f"  Scene: {scene[:100]}")
    print(f"  Confidence: {conf:.2%}")
    print(f"  Cosmos recommended: {recs}")
    print(f"  Arm executed: {arm.get('actions_run', [])} ✓" if arm.get('executed', 0) > 0 else f"  Arm: {arm}")

# 5. Go home after test
print("\n[5] Arm home...")
d = post('/xarm/home')
print(f"  Home: {d}")

# 6. Chat cosmos arm command
print("\n[6] Chat cosmos arm command...")
d = post('/agent/chat', {'message': 'cosmos'}, timeout=40)
print(f"  action={d.get('action')} | response={d.get('response','')[:80]}")

print("\n" + "="*60)
print("  Embodiment Test Complete!")
print(f"  Dashboard: http://192.168.1.163:8085/")
print("  → Robot Arm tab → '🧠 Cosmos Auto' button")
print("="*60)
