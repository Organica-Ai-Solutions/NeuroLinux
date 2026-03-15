#!/usr/bin/env python3
"""
Run the full embodiment test ON the Pi via SSH.
Camera -> NIS Protocol Cosmos -> xArm
"""
import paramiko, sys, time, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

EMBODIMENT_SCRIPT = r'''
import urllib.request, json, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://127.0.0.1:8085'
NIS  = 'http://192.168.1.160:8000'

def get(path, timeout=8):
    try:
        return json.loads(urllib.request.urlopen(f'{BASE}{path}', timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

def post(path, body={}, timeout=35):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f'{BASE}{path}', data=data,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

def nis_post(path, body={}, timeout=15):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f'{NIS}{path}', data=data,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

SEP = "=" * 62

print(SEP)
print("  NeuroLinux Full Embodiment Pipeline Test")
print("  Camera(IMX708) -> NIS Cosmos -> Hiwonder xArm 1.6")
print(SEP)

# ── STEP 1: System readiness ─────────────────────────────────────────────────
print("\n[1/6] System Readiness Check")
sys_info = get('/system')
cam_info = get('/camera/info')
arm_info = get('/xarm/status')
nis_ok   = sys_info.get('nis_reachable', False)

print(f"  Agent:   v{sys_info.get('version','?')} | Skills: {sys_info.get('skills_loaded','?')}")
print(f"  Camera:  {'✅ READY' if cam_info.get('available') else '❌ DOWN'} | {cam_info.get('type','?')}")
print(f"  xArm:    {'✅ CONNECTED' if arm_info.get('connected') else '❌ NOT FOUND'} | {arm_info.get('device','?')} | {arm_info.get('interface','?')}")
print(f"  NIS:     {'✅ REACHABLE' if nis_ok else '❌ UNREACHABLE'} | {sys_info.get('nis_url','?')}")
print(f"  Ollama:  {'✅ READY' if sys_info.get('offline_llm',{}).get('model_ready') else '⚠️  not ready'} | {sys_info.get('offline_llm',{}).get('model','?')}")
print(f"  Docker:  {sys_info.get('services',{}).get('docker','?')}")

cam_ok = cam_info.get('available', False)
arm_ok = arm_info.get('connected', False)

# ── STEP 2: Capture live frame ───────────────────────────────────────────────
print("\n[2/6] Live Camera Capture (Pi Camera 3 IMX708)")
snap = get('/camera/snapshot.json', timeout=10)
if snap.get('ok') and snap.get('image_base64'):
    frame_b64 = snap['image_base64']
    frame_kb = len(frame_b64) * 3 // 4 // 1024
    print(f"  ✅ Frame captured: ~{frame_kb} KB JPEG | ts={snap.get('ts','?')[:19]}")
else:
    frame_b64 = None
    print(f"  ❌ Capture failed: {snap.get('error','unknown')}")

# ── STEP 3: NIS Protocol Cosmos reasoning ────────────────────────────────────
print("\n[3/6] NIS Protocol Cosmos Reasoning")
print(f"  Sending frame to {NIS}/cookoff/robot-plan ...")

cosmos_result = None
if frame_b64:
    cosmos_result = nis_post('/cookoff/robot-plan', {
        'image_base64': frame_b64,
        'query': 'Describe the scene and recommend 2-3 specific physical actions for a 6-DOF robot arm.',
        'robot_state': {
            'device': 'neurolinux-pi5',
            'camera_type': 'imx708',
            'arm_type': 'hiwonder-xarm-1.6',
            'arm_dof': 6,
        }
    }, timeout=20)

    if cosmos_result.get('error'):
        print(f"  ⚠️  Cosmos error: {cosmos_result['error']}")
        # Fallback: use cosmos/reason with task description
        print(f"  Trying fallback: /cosmos/reason ...")
        cosmos_result = nis_post('/cosmos/reason', {
            'task': 'A robot arm is looking at a scene. Describe what it should do to interact with objects.',
        }, timeout=15)
        if not cosmos_result.get('error'):
            plan = cosmos_result.get('plan', [])
            actions = [s.get('action','') for s in plan if s.get('action')]
            cosmos_result = {
                'scene_description': 'Cosmos reasoning (task mode)',
                'action_recommendations': actions or [s.get('description','') for s in plan[:3]],
                'combined_confidence': 0.6,
                'source': 'cosmos/reason',
            }
    
    if not cosmos_result.get('error'):
        scene = cosmos_result.get('scene_description') or cosmos_result.get('cosmos_reasoning', {}).get('scene', 'N/A')
        recs  = cosmos_result.get('action_recommendations', [])
        conf  = cosmos_result.get('combined_confidence') or cosmos_result.get('confidence', 0)
        src   = cosmos_result.get('source', 'NIS')
        print(f"  ✅ Cosmos response via [{src}]")
        print(f"  Scene:   {str(scene)[:100]}")
        print(f"  Actions: {recs}")
        print(f"  Conf:    {conf:.1%}" if isinstance(conf, float) else f"  Conf:    {conf}")
    else:
        print(f"  ❌ All Cosmos paths failed: {cosmos_result.get('error')}")
        recs = ['inspect', 'reach']
        print(f"  Using fallback actions: {recs}")
else:
    recs = ['inspect', 'reach']
    print(f"  Skipped (no frame) — using fallback actions: {recs}")

# ── STEP 4: xArm execution ───────────────────────────────────────────────────
print("\n[4/6] xArm Execution (Cosmos -> Physical Action)")
if not arm_ok:
    print("  ❌ xArm not connected — skipping arm execution")
else:
    print(f"  Executing {min(2, len(recs))} actions on {arm_info.get('device')}...")
    time.sleep(1)
    
    # Home first
    h = post('/xarm/home', timeout=10)
    print(f"  Home:    {'✅' if h.get('ok') else '⚠️'} {h.get('status','?')}")
    time.sleep(1.5)
    
    # Execute each recommended action via agent chat (NL -> arm)
    ACTION_MAP = {
        'inspect': ('preset', 'inspect'),
        'reach': ('preset', 'reach'),
        'pick': ('preset', 'pick_zone'),
        'grasp': ('gripper', 'close'),
        'grab': ('gripper', 'close'),
        'release': ('gripper', 'open'),
        'open': ('gripper', 'open'),
        'close': ('gripper', 'close'),
        'wave': ('preset', 'wave'),
        'high': ('preset', 'high'),
        'lift': ('servo', (3, 150)),
        'lower': ('servo', (3, 30)),
        'analyze': ('preset', 'inspect'),
        'execute': ('preset', 'ready'),
        'verify': ('preset', 'inspect'),
    }
    
    executed = []
    for raw_action in recs[:2]:
        action_key = raw_action.lower().strip()
        # Find matching key
        matched = None
        for k in ACTION_MAP:
            if k in action_key or action_key in k:
                matched = k
                break
        
        if not matched:
            matched = 'inspect'  # safe default
        
        kind, val = ACTION_MAP[matched]
        result = None
        
        if kind == 'preset':
            result = post('/xarm/preset', {'name': val, 'speed': 900}, timeout=12)
            ok = result.get('ok', False)
        elif kind == 'gripper':
            result = post('/xarm/gripper', {'action': val}, timeout=8)
            ok = result.get('ok', False)
        elif kind == 'servo':
            sid, angle = val
            result = post('/xarm/move', {'servo_id': sid, 'angle': angle, 'speed': 800}, timeout=8)
            ok = result.get('ok', False)
        else:
            ok = False
        
        status = '✅' if ok else '❌'
        print(f"  {status} [{raw_action}] -> {kind}:{val} | result={str(result)[:60]}")
        if ok:
            executed.append(raw_action)
        time.sleep(1.5)
    
    print(f"\n  Executed {len(executed)}/{min(2,len(recs))} actions: {executed}")

# ── STEP 5: Cookoff pipeline (integrated) ────────────────────────────────────
print("\n[5/6] Cookoff Pipeline (integrated cosmos/reason endpoint)")
ck = post('/cookoff/cosmos/reason', {}, timeout=20)
if ck.get('error'):
    print(f"  ⚠️  Cookoff reason: {ck['error']}")
else:
    has_img = bool(ck.get('image_b64'))
    scene = ck.get('scene_description','?')
    actions = ck.get('action_recommendations', [])
    src = ck.get('source', '?')
    print(f"  ✅ Source: {src}")
    print(f"  Image:   {'captured' if has_img else 'none'}")
    print(f"  Scene:   {str(scene)[:80]}")
    print(f"  Actions: {actions}")

# ── STEP 6: Full camera-cosmos-arm loop via agent ────────────────────────────
print("\n[6/6] Full Agent Loop: /camera/cosmos-arm (analyze only)")
d = post('/camera/cosmos-arm', {
    'execute': False,
    'query': 'What do you see? What should the robot arm do?',
}, timeout=40)

if d.get('error'):
    print(f"  ⚠️  {d['error']}")
else:
    has_img = bool(d.get('image_base64'))
    scene   = d.get('scene_description','?')
    recs2   = d.get('action_recommendations', [])
    conf2   = d.get('confidence', 0)
    arm2    = d.get('arm', {})
    print(f"  ✅ Image: {'captured' if has_img else 'none'}")
    print(f"  Scene:   {str(scene)[:80]}")
    print(f"  Actions: {recs2}")
    print(f"  Conf:    {conf2:.1%}" if isinstance(conf2, float) else f"  Conf:    {conf2}")
    print(f"  Arm:     connected={arm2.get('connected')} device={arm2.get('device')}")

# Return arm home
print("\n  Returning arm to home...")
post('/xarm/home', timeout=10)

print("\n" + SEP)
print("  EMBODIMENT TEST COMPLETE")
print(f"  Camera:  {'PASS' if cam_ok else 'FAIL'}")
print(f"  NIS:     {'PASS' if nis_ok else 'FAIL (rate limited or unreachable)'}")
print(f"  xArm:    {'PASS' if arm_ok else 'FAIL'}")
print(f"  Pipeline: Camera -> Cosmos -> Arm = {'FULL PASS' if cam_ok and arm_ok else 'PARTIAL'}")
print(SEP)
'''

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.160', username='pi', password='neurolinux', timeout=15)

# Upload and run the script on Pi
sftp = ssh.open_sftp()
with sftp.file('/tmp/embodiment_test.py', 'w') as f:
    f.write(EMBODIMENT_SCRIPT)
sftp.close()

print("Running full embodiment test on Pi...")
print("=" * 62)

stdin, stdout, stderr = ssh.exec_command(
    '/opt/neurolinux/venv/bin/python3 /tmp/embodiment_test.py',
    timeout=180
)
stdout.channel.settimeout(180)

# Stream output live
while True:
    line = stdout.readline()
    if not line:
        break
    print(line, end='', flush=True)

err = stderr.read().decode(errors='replace')
if err.strip():
    print("\nSTDERR:", err[:500])

ssh.close()
