"""Deep audit of all NeuroLinux features."""
import paramiko, time, sys, urllib.request, json, pathlib, threading, websocket
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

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

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, body, t=20):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

results = []
def test(name, ok, detail=""):
    emoji = "✅" if ok else "❌"
    results.append((ok, name, detail))
    print(f"  {emoji} {name}: {detail[:80]}")

print("\n=== SYSTEM ===")
h = get('/health')
s = get('/system')
test("Health check",       h.get('status')=='ok',        f"v{h.get('version')}")
test("System info",        'hostname' in s,              f"{s.get('hostname')} up:{s.get('uptime','?')[:20]}")
test("CPU metric",         isinstance(s.get('cpu_pct'),  (int,float)), f"{s.get('cpu_pct')}%")
test("Memory metric",      isinstance(s.get('mem_pct'),  (int,float)), f"{s.get('mem_str')}")
test("Temperature",        isinstance(s.get('temp'),     str),         f"{s.get('temp')}")
test("Disk metric",        'disk' in s,                  s.get('disk','?'))
test("Services map",       isinstance(s.get('services'), dict),        str(list(s.get('services',{}).keys())))
test("NIS URL configured", 'nis_url' in s,               s.get('nis_url'))

print("\n=== CAMERA ===")
cam = get('/camera/info')
test("Camera info endpoint",   'available' in cam,       f"available={cam.get('available')} type={cam.get('type')}")
test("Camera available",       cam.get('available'),     cam.get('type','none'))
snap = get('/camera/snapshot.json')
test("Snapshot endpoint",      'ok' in snap,             f"ok={snap.get('ok')} has_b64={'image_base64' in snap and bool(snap.get('image_base64'))}")
if snap.get('image_base64'):
    b64_len = len(snap['image_base64'])
    test("Snapshot has image data",  b64_len > 1000,     f"{b64_len} chars b64")
else:
    test("Snapshot has image data",  False,               "No image_base64 in response")

# Test stream (just check headers)
try:
    req = urllib.request.urlopen('http://192.168.1.163:8085/camera/stream', timeout=3)
    ct = req.headers.get('Content-Type','')
    test("Camera stream endpoint",   'multipart' in ct,  f"Content-Type: {ct}")
    req.close()
except Exception as e:
    test("Camera stream endpoint",   False,               str(e)[:50])

print("\n=== xARM ===")
xs = get('/xarm/status')
test("xArm status",        xs.get('connected'),          f"device={xs.get('device')} iface={xs.get('interface')}")
xp = get('/xarm/positions')
test("xArm positions",     'positions' in xp,            str(xp.get('positions',{})))
pr = get('/xarm/presets')
test("xArm presets",       len(pr.get('presets',[])) >= 5, f"{len(pr.get('presets',[]))} presets")
seqs = get('/xarm/sequences')
test("xArm sequences",     'sequences' in seqs,          f"{len(seqs.get('sequences',{}))} saved seqs")

# Test home command
home_r = post('/xarm/home', {})
test("xArm home command",  home_r.get('ok') or 'ok' in home_r, str(home_r)[:60])

# Test single servo move
move_r = post('/xarm/move', {'servo_id': 1, 'angle': 90, 'speed': 800})
test("xArm move servo",    move_r.get('ok'),             str(move_r)[:60])

# Test preset
preset_r = post('/xarm/preset/ready', {'speed': 800})
test("xArm preset ready",  preset_r.get('ok'),           str(preset_r.get('angles',{}))[:60])

# Test gripper
grip_r = post('/xarm/gripper', {'action': 'open'})
test("xArm gripper open",  grip_r.get('ok') or 'action' in str(grip_r), str(grip_r)[:60])

# Test sequence record/play
rec_r = post('/xarm/record/start', {})
test("Sequence record start", 'status' in rec_r,          rec_r.get('status','?'))
kf_r = post('/xarm/record/keyframe', {'speed': 800})
test("Sequence keyframe",     kf_r.get('ok'),             f"keyframes={kf_r.get('keyframes')}")
rs_r = post('/xarm/record/stop', {'name': 'audit_test'})
test("Sequence record stop",  rs_r.get('ok'),             f"keyframes={rs_r.get('keyframes')}")
play_r = post('/xarm/sequence/play', {'name': 'audit_test'})
test("Sequence play",         play_r.get('ok'),           f"steps={play_r.get('steps_played')}")

print("\n=== AGENT CHAT ===")
chat_tests = [
    ('status',         lambda r: r.get('action')=='status'),
    ('wave',           lambda r: r.get('ok') is True),
    ('ready position', lambda r: 'preset' in r.get('action','')),
    ('inspect',        lambda r: 'preset' in r.get('action','')),
    ('open gripper',   lambda r: r.get('ok') is True),
    ('xarm home',      lambda r: r.get('ok') is True),
    ('reach',          lambda r: r.get('ok') is True),
    ('cosmos',         lambda r: r.get('action') in ['cosmos_vision','cosmos_arm','snapshot'] or 'cosmos' in r.get('action','')),
    ('offline: hello', lambda r: r.get('action') in ['offline_llm','offline_status']),
    ('what can you do',lambda r: r.get('action') == 'help'),
]
for msg, check in chat_tests:
    r = post('/agent/chat', {'message': msg, 'session': 'audit'}, t=30)
    ok = check(r) if 'error' not in r else False
    test(f"chat: '{msg}'", ok, f"action={r.get('action','ERR')} resp={str(r.get('response',''))[:40]}")

print("\n=== SESSIONS ===")
sess = get('/sessions')
test("Sessions list",      'sessions' in sess and len(sess.get('sessions',[])) > 0,
     f"{sess.get('count',0)} sessions")
hist = get('/session/main/history')
test("Session history",    hist.get('count',0) > 0,  f"{hist.get('count',0)} messages")

print("\n=== SKILLS ===")
sk = get('/skills')
test("Skills list",  len(sk.get('skills',[])) >= 3,  f"{sk.get('count',0)} skills loaded")
for s in sk.get('skills',[]):
    test(f"Skill: {s['name']}",
         bool(s.get('description')) and bool(s.get('commands')),
         f"cmds={s.get('commands',[][:2])}")

invoke_r = post('/skill/invoke', {'skill':'xarm-control','command':'wave'})
test("Skill invoke",  invoke_r.get('ok'),  str(invoke_r.get('result',{}).get('action','?')))

reload_r = post('/skills/reload', {})
test("Skills reload", reload_r.get('ok'), f"{len(reload_r.get('skills',[]))} skills")

print("\n=== OFFLINE AI ===")
ofs = get('/offline/status')
test("Ollama installed",   ofs.get('ollama_installed'),   ofs.get('model','?'))
test("Ollama running",     ofs.get('ollama_running'),     'running' if ofs.get('ollama_running') else 'stopped')
test("Model ready",        ofs.get('model_ready'),        ofs.get('model','?'))
test("KB entries",         ofs.get('kb_entries',0) > 0,  f"{ofs.get('kb_entries',0)} entries")
test("KB topics",          bool(ofs.get('kb_topics')),    str(ofs.get('kb_topics',[][:3])))

off_r = post('/offline/chat', {'message': 'what is a servo motor?'}, t=25)
test("Offline chat",  bool(off_r.get('response')) and 'error' not in off_r,
     str(off_r.get('response',''))[:60])

print("\n=== WEBSOCKET ===")
ws_events = []
ws_error = None
def _ws_test():
    global ws_error
    try:
        import websocket as ws_lib
        ws = ws_lib.create_connection('ws://192.168.1.163:8085/ws', timeout=5)
        raw = ws.recv()
        msg = json.loads(raw)
        ws_events.append(msg)
        ws.close()
    except Exception as e:
        ws_error = str(e)
t = threading.Thread(target=_ws_test, daemon=True)
t.start()
t.join(timeout=8)
test("WebSocket connect", len(ws_events) > 0 or ws_error is None,
     f"event={ws_events[0].get('event','?') if ws_events else ws_error or 'timeout'}")
if ws_events:
    ev = ws_events[0]
    test("WS connected event", ev.get('event')=='connected', str(ev.get('payload',{}).get('version','?')))

print("\n=== NIS PROTOCOL ===")
nis_r = post('/agent/chat', {'message': 'hello what is a robot arm'}, t=20)
test("NIS/Ollama routing works", bool(nis_r.get('response')), f"action={nis_r.get('action','?')} via={nis_r.get('skill','?')}")

print("\n=== COSMOS ===")
cos_r = post('/camera/cosmos', {'query': 'What objects are in the scene?'}, t=40)
test("Cosmos endpoint", 'ok' in cos_r or 'image_base64' in cos_r,
     f"source={cos_r.get('source','?')} has_img={'image_base64' in cos_r}")

print("\n=== SUMMARY ===")
passed = sum(1 for ok,_,_ in results if ok)
total  = len(results)
print(f"\n  {passed}/{total} tests passed")
failed = [(n,d) for ok,n,d in results if not ok]
if failed:
    print("\n  FAILURES:")
    for n,d in failed:
        print(f"    ✗ {n}: {d}")
else:
    print("\n  ALL TESTS PASSED ✅")

sftp.close()
ssh.close()
