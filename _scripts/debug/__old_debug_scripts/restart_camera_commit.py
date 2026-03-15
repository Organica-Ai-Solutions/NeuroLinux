"""Restart camera, verify all, commit final state."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10)

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Restart camera service and wait for it
print("Restarting neurolinux-camera...")
run('sudo systemctl restart neurolinux-camera', timeout=15)
time.sleep(8)

for attempt in range(5):
    status = run('systemctl is-active neurolinux-camera')
    if status == 'active':
        print(f"Camera service active ✓")
        break
    print(f"  Attempt {attempt+1}: {status}")
    time.sleep(5)

# Wait for a frame to be captured
time.sleep(5)
cam_check = run('curl -s --max-time 5 http://127.0.0.1:8085/camera/info 2>&1')
print(f"Camera info: {cam_check[:150]}")

# Run comprehensive spot check
print("\n=== Final spot check ===")
checks = [
    ('/health',            'status',    'ok'),
    ('/camera/info',       'available', True),
    ('/xarm/status',       'connected', True),
    ('/xarm/positions',    'positions', None),
    ('/xarm/presets',      'presets',   None),
    ('/xarm/sequences',    'sequences', None),
    ('/sessions',          'count',     None),
    ('/skills',            'count',     None),
    ('/offline/status',    'model_ready', True),
]
all_ok = True
for path, key, expected in checks:
    r = run(f'curl -s --max-time 5 http://127.0.0.1:8085{path} 2>&1', timeout=8)
    try:
        d = json.loads(r)
        val = d.get(key)
        ok = (val == expected) if expected is not None else (val is not None)
        if not ok: all_ok = False
        print(f"  {'✅' if ok else '❌'} {path}: {key}={val}")
    except:
        all_ok = False
        print(f"  ❌ {path}: parse error {r[:50]}")

# Test chat
chat_r = run('''curl -s --max-time 10 -X POST http://127.0.0.1:8085/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"status"}' 2>&1''', timeout=15)
try:
    d = json.loads(chat_r)
    print(f"  {'✅' if d.get('action')=='status' else '❌'} /agent/chat: action={d.get('action')} resp={str(d.get('response',''))[:50]}")
except:
    all_ok = False
    print(f"  ❌ /agent/chat: {chat_r[:80]}")

print(f"\nOverall: {'✅ ALL GOOD' if all_ok else '⚠ SOME ISSUES'}")
ssh.close()
