"""Quick status to plan next steps."""
import urllib.request, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://192.168.1.163:8085'

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'{BASE}{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, b={}, t=15):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'{BASE}{p}', data=d, headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

h = get('/health')
xs = get('/xarm/status')
cam = get('/camera/info')

print("=== Current Stack ===")
print(f"Agent:   v{h.get('version')} | {h.get('status')}")
print(f"xArm:    {xs.get('device')} | {xs.get('interface')} | connected={xs.get('connected')}")
print(f"Camera:  {cam.get('type')} | available={cam.get('available')}")
print(f"Ollama:  {h.get('offline_llm',{}).get('model_ready')} | {h.get('offline_llm',{}).get('model')}")
print(f"NIS:     {h.get('nis_url')}")
print()
print("=== Servo Position Read ===")

import paramiko, time
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=12)

def run(cmd, timeout=15):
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

# Test if servos respond to position query
r = run("""
/opt/neurolinux/venv/bin/python3 << 'EOF'
import sys, os, time, select
sys.path.insert(0, '/opt/neurolinux/drivers')
from xarm_hid import XArmHID, _make_packet, CMD_READ_POS, HID_REPORT_SIZE

arm = XArmHID(); arm.connect()
# Try reading servo 1 position
for sid in range(1, 4):
    packet = _make_packet(sid, CMD_READ_POS)
    padded = packet + bytes(HID_REPORT_SIZE - len(packet))
    os.write(arm._fd, padded)
    time.sleep(0.05)
    r, _, _ = select.select([arm._fd], [], [], 0.3)
    if r:
        data = os.read(arm._fd, 64)
        print(f'Servo {sid}: raw={data[:10].hex()} len={len(data)}')
        if len(data) >= 8 and data[0]==0x55 and data[1]==0x55:
            pos = data[5] | (data[6] << 8)
            print(f'  Position: {pos} ({pos*240/1000:.1f} deg)')
        else:
            print(f'  No valid response (first bytes: {data[:4].hex()})')
    else:
        print(f'Servo {sid}: no response')
arm.disconnect()
EOF
""")
print(r)

print("\n=== Ollama speed test ===")
r = run("""
/opt/neurolinux/venv/bin/python3 -c "
import urllib.request, json, time
start = time.time()
data = json.dumps({'model':'qwen2.5:0.5b','prompt':'Say OK','stream':False}).encode()
req = urllib.request.Request('http://127.0.0.1:11434/api/generate', data=data, headers={'Content-Type':'application/json'})
r = json.loads(urllib.request.urlopen(req, timeout=20).read())
print(f'Response: {r[\"response\"].strip()!r}  time={time.time()-start:.1f}s')
"
""")
print(r)

print("\n=== What's missing / next opportunities ===")
print("1. Servo position feedback (read_pos returning None)")
print("2. Move sequence recorder + playback")
print("3. Voice control (Web Speech API in browser)")
print("4. Kinematic presets (reach left/right/center)")
print("5. NIS Protocol: expose arm as proper agent tool")
print("6. Real-time servo angle display in dashboard")

ssh.close()
