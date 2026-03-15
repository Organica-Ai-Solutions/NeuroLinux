"""
Test xArm HID control - runs actual movements on the Pi arm.
"""
import paramiko, time, json, sys, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PI = '192.168.1.163'
BASE = f'http://{PI}:8085'

def http_post(path, body, timeout=30):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f"{BASE}{path}", data=data,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try:
        r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

def http_get(path, timeout=10):
    try:
        r = urllib.request.urlopen(f"{BASE}{path}", timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

print("="*60)
print("  Hiwonder xArm HID Control Test")
print("="*60)

# 1. Health check - verify xArm detected
print("\n[1] Health check...")
h = http_get('/health')
xarm = h.get('xarm')
print(f"  xArm: {xarm}")
print(f"  Agent: v{h.get('version')} | status={h.get('status')}")

# 2. Direct HID driver test via Python on Pi
print("\n[2] Direct HID driver test...")
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=30):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Direct test of HID driver
r = run("""
/opt/neurolinux/venv/bin/python3 << 'PYEOF'
import sys
sys.path.insert(0, '/opt/neurolinux/drivers')
from xarm_hid import XArmHID, xarm_detect
import time

dev = xarm_detect()
print(f'xArm device: {dev}')

if not dev:
    print('ERROR: xArm not detected')
    sys.exit(1)

arm = XArmHID(dev=dev)
if not arm.connect():
    print('ERROR: Cannot connect to xArm')
    sys.exit(1)

print(f'Connected to {arm.device}')

print('Moving to HOME position...')
ok = arm.home(1500)
print(f'Home: {ok}')
import time; time.sleep(2.0)

print('Moving servo 2 (shoulder) to 60 degrees...')
ok = arm.move(2, 60, 800)
print(f'Servo 2 move: {ok}')
time.sleep(1.2)

print('Moving servo 2 back to 0 degrees...')
ok = arm.move(2, 0, 800)
print(f'Servo 2 home: {ok}')
time.sleep(1.2)

print('Opening gripper...')
arm.grip(False)
time.sleep(0.8)
print('Closing gripper...')
arm.grip(True)
time.sleep(0.8)
print('Opening gripper...')
arm.grip(False)
time.sleep(0.8)

print('Reading positions...')
positions = arm.read_all_positions()
print(f'Positions: {positions}')

arm.home(1000)
time.sleep(1.5)
arm.disconnect()
print('SUCCESS - xArm HID control working!')
PYEOF
""", timeout=20)
print(f"  {r}")

# 3. Test via agent chat
print("\n[3] Testing via agent chat API...")
time.sleep(2)

tests = [
    ("xarm home", "xarm home"),
    ("list devices (should show hidraw)", "list devices"),
    ("wave", "wave"),
]

for label, msg in tests:
    d = http_post('/agent/chat', {'message': msg, 'session': 'xarm_test'}, timeout=35)
    print(f"\n  [{label}]")
    print(f"  action={d.get('action')} ok={d.get('ok')} device={d.get('device','')}")
    print(f"  {d.get('response','')[:100]}")
    time.sleep(3)  # Wait for arm to finish moving

# 4. Test servo control via /xarm/move endpoint
print("\n[4] Testing /xarm/move endpoint...")
d = http_post('/xarm/move', {'servo_id': 1, 'angle': 60, 'speed': 600})
print(f"  Move servo 1 to 60°: {d}")
time.sleep(1.5)
d = http_post('/xarm/move', {'servo_id': 1, 'angle': 0, 'speed': 600})
print(f"  Move servo 1 to 0°: {d}")
time.sleep(1.5)

# 5. Test gripper
print("\n[5] Gripper control...")
d = http_post('/xarm/gripper', {'action': 'open'})
print(f"  Open: {d}")
time.sleep(1.0)
d = http_post('/xarm/gripper', {'action': 'close'})
print(f"  Close: {d}")
time.sleep(1.0)
d = http_post('/xarm/gripper', {'action': 'open'})
print(f"  Open: {d}")
time.sleep(1.0)

# 6. Final health showing xArm
print("\n[6] Final health check...")
h = http_get('/health')
xarm = h.get('xarm')
print(f"  xArm detected: {xarm}")
print(f"  Camera: {h.get('camera',{}).get('available')} | Ollama: {h.get('offline_llm',{}).get('model_ready')}")

# Home the arm before finishing
http_post('/agent/chat', {'message': 'xarm home', 'session': 'final'}, timeout=15)

ssh.close()
print("\n" + "="*60)
print(f"  xArm HID Test Complete!")
print(f"  Device: {xarm}")
print(f"  Dashboard: http://{PI}:8085/")
print("="*60)
