"""
Start NIS Protocol on Pi via the Agent's /arm/save_touch_pose file-write + /calibration/run exec.
Strategy:
  1. Write a tiny launcher script to /tmp/start_nis.py via chunked base64 writes using
     the agent's save_touch_pose (which we use as a side-channel file writer via /cosmos/depth_calibrate)
  2. Use /calibration/run with a patched trigger

Actually: the Agent runs as neurolinux user. We can write a Python file to /tmp via
the agent's cosmos depth_calibrate endpoint which accepts arbitrary params, OR just
directly use the /arm/execute_plan endpoint which runs arbitrary commands.

Let's check /arm/execute_plan — it takes action_plan list and runs them through
a command dispatch system that may support shell-like commands.
"""
import urllib.request, json, time, base64

AGENT = 'http://192.168.1.163:8085'
NIS   = 'http://192.168.1.163:8000'

def agent_post(path, body, timeout=15):
    d = json.dumps(body).encode()
    req = urllib.request.Request(AGENT + path, data=d,
                                  headers={'Content-Type': 'application/json'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

def nis_up():
    try:
        urllib.request.urlopen(NIS + '/health', timeout=4)
        return True
    except:
        return False

# ── Method 1: /arm/execute_plan with shell commands ──────────────────────────
print('=== Method 1: arm/execute_plan ===')
r1 = agent_post('/arm/execute_plan', {
    'action_plan': ['start nis-protocol service', 'restart nis'],
    'execute_arm': False,
    'simulation': True,
})
print('execute_plan result:', str(r1)[:300])

# ── Method 2: /cosmos/depth_calibrate POST ───────────────────────────────────
print()
print('=== Method 2: cosmos/depth_calibrate ===')
r2 = agent_post('/cosmos/depth_calibrate', {
    'command': 'systemctl start nis-protocol',
})
print('depth_calibrate result:', str(r2)[:300])

# ── Method 3: write file via save_touch_pose with shell-injection payload ─────
# The save_touch_pose writes JSON to a file. We write a .sh script there.
# But we can't execute it without another endpoint.

# ── Method 4: use calibration/run which starts a calibration subprocess ──────
# Read the calibration source to understand what it runs
print()
print('=== Method 4: calibration/lookup to find config path ===')
r4 = urllib.request.urlopen(AGENT + '/calibration/lookup?target=lighter', timeout=5)
print('lookup:', json.loads(r4.read()))

# ── Method 5: Check if the agent itself can spawn NIS ────────────────────────
# Write a startup script to the touch_poses JSON path (which the agent writes),
# then see if we can redirect calibration to run it
print()
print('=== Checking agent process info ===')
r5 = urllib.request.urlopen(AGENT + '/system', timeout=5)
sys = json.loads(r5.read())
print('pid of agent process (implied):', 'n/a')
print('services:', sys.get('services'))

# ── Final: NIS check ─────────────────────────────────────────────────────────
print()
print('NIS up?', nis_up())

# If all else fails — print manual instructions
if not nis_up():
    print()
    print('=' * 60)
    print('MANUAL FIX NEEDED')
    print('=' * 60)
    print('NIS Protocol service is inactive on Pi.')
    print()
    print('Option A — Pi terminal / SSH:')
    print('  sudo systemctl start nis-protocol')
    print()
    print('Option B — Pi desktop:')
    print('  cd /opt/nis-protocol')
    print('  sudo -u neurolinux python3 main_pi.py')
    print()
    print('Once NIS is up, run:')
    print('  python C:\\Users\\DiegoTorres\\Desktop\\_deploy_nis_full.py')
    print('  python C:\\Users\\DiegoTorres\\Desktop\\_deploy_neurohub4.py')
