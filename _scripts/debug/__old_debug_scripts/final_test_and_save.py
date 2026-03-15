"""Final comprehensive test + save updated agent."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=20):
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

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

def post(p, body):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=18).read())
    except Exception as e: return {'error': str(e)}

print("=" * 60)
print("NeuroLinux Full System Test")
print("=" * 60)

all_ok = True

TESTS = [
    ("GET",  "/health",                 None,                          lambda r: r.get('status')=='ok'),
    ("GET",  "/system",                 None,                          lambda r: 'hostname' in r),
    ("GET",  "/sessions",               None,                          lambda r: 'sessions' in r),
    ("GET",  "/session/main/history",   None,                          lambda r: 'messages' in r),
    ("GET",  "/skills",                 None,                          lambda r: len(r.get('skills',[]))>=3),
    ("GET",  "/xarm/status",            None,                          lambda r: r.get('connected')),
    ("GET",  "/xarm/positions",         None,                          lambda r: 'positions' in r),
    ("GET",  "/xarm/presets",           None,                          lambda r: len(r.get('presets',[]))>=5),
    ("GET",  "/xarm/sequences",         None,                          lambda r: 'sequences' in r),
    ("GET",  "/camera/info",            None,                          lambda r: 'available' in r),
    ("GET",  "/offline/status",         None,                          lambda r: r.get('model_ready')),
    ("POST", "/agent/chat",             {'message':'status'},          lambda r: r.get('action')=='status'),
    ("POST", "/agent/chat",             {'message':'wave'},            lambda r: r.get('ok')),
    ("POST", "/agent/chat",             {'message':'ready position'},  lambda r: 'preset' in r.get('action','')),
    ("POST", "/agent/chat",             {'message':'open gripper'},    lambda r: r.get('ok')),
    ("POST", "/agent/chat",             {'message':'reach'},           lambda r: r.get('ok')),
    ("POST", "/agent/chat",             {'message':'inspect'},         lambda r: r.get('ok')),
    ("POST", "/agent/chat",             {'message':'xarm home'},       lambda r: r.get('ok')),
    ("POST", "/skill/invoke",           {'skill':'xarm-control','command':'wave'}, lambda r: r.get('ok')),
    ("POST", "/skills/reload",          {},                            lambda r: r.get('ok')),
    ("POST", "/xarm/preset/ready",      {'speed':800},                 lambda r: r.get('ok')),
    ("POST", "/xarm/record/start",      {},                            lambda r: 'status' in r),
    ("POST", "/xarm/record/keyframe",   {'speed':800},                 lambda r: r.get('ok')),
    ("POST", "/xarm/record/stop",       {'name':'test_seq'},           lambda r: r.get('ok')),
    ("POST", "/xarm/sequence/play",     {'name':'test_seq'},           lambda r: r.get('ok')),
]

for method, path, body, check in TESTS:
    r = get(path) if method=='GET' else post(path, body)
    ok = check(r) if 'error' not in r else False
    if not ok: all_ok = False
    status = '✓' if ok else '✗'
    short = str(r.get('response') or r.get('action') or r.get('connected') or str(list(r.keys())[:3]))[:50]
    print(f"  {status} {method:4} {path:<35} {short}")

print()
print("Result:", "ALL PASS ✓" if all_ok else "SOME FAILURES - check above")

# Save to overlay
print("\nSaving to overlay...")
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent_content = f.read().decode('utf-8', errors='replace')
(OVERLAY / 'neurolinux_agent.py').write_text(agent_content, encoding='utf-8')
print(f"Saved agent ({len(agent_content)} chars)")

sftp.close()
ssh.close()
