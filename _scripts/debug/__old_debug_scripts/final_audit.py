"""Final clean audit — fast timeouts, no blocking calls."""
import paramiko, time, sys, urllib.request, json, threading
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10)

def run(cmd, timeout=12):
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

def get(p, t=6):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)[:60]}

def post(p, body, t=15):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)[:60]}

results = []
def test(name, ok, detail=""):
    emoji = "✅" if ok else "❌"
    detail = str(detail) if detail is not None else ""
    results.append((ok, name, detail))
    print(f"  {emoji} {name}: {detail[:70]}")

time.sleep(2)  # settle after restart

print("\n=== SYSTEM ===")
h = get('/health')
s = get('/system')
test("Health",        h.get('status')=='ok',              f"v{h.get('version')}")
test("Hostname",      'hostname' in s,                    s.get('hostname'))
test("CPU metric",    isinstance(s.get('cpu_pct'),(int,float)), f"{s.get('cpu_pct')}%")
test("Memory",        isinstance(s.get('mem_pct'),(int,float)), s.get('mem_str'))
test("Temperature",   isinstance(s.get('temp'),str),      s.get('temp'))
test("Disk",          'disk' in s,                        s.get('disk'))
test("Services",      isinstance(s.get('services'),dict), str(list(s.get('services',{}).items())[:3]))
test("NIS URL",       'nis_url' in s,                     s.get('nis_url'))

print("\n=== CAMERA ===")
cam = get('/camera/info')
test("Camera info",     'available' in cam,           f"available={cam.get('available')} type={cam.get('type')}")
test("Camera up",       cam.get('available'),          cam.get('type'))
# Snapshot via curl on Pi (avoids Windows timeout issue with large b64)
snap_check = run("curl -s --max-time 5 http://127.0.0.1:8085/camera/snapshot.json 2>&1 | python3 -c \"import sys,json; d=json.load(sys.stdin); print('ok='+str(d.get('ok')),'len='+str(len(d.get('image_base64','')[:10])))\" 2>&1")
test("Snapshot JSON",   'ok=True' in snap_check,      snap_check[:60])
stream_check = run("curl -v --max-time 2 http://127.0.0.1:8085/camera/stream 2>&1")
test("MJPEG stream",    '200' in stream_check or 'boundary' in stream_check or 'multipart' in stream_check, stream_check[:80])

print("\n=== xARM ===")
xs = get('/xarm/status')
test("xArm status",   xs.get('connected'),             f"device={xs.get('device')}")
xp = get('/xarm/positions')
test("Positions",     'positions' in xp,               str(xp.get('positions',{}))[:50])
pr = get('/xarm/presets')
test("Presets",       len(pr.get('presets',[]))>=5,    f"{len(pr.get('presets',[]))} presets")

# Test arm commands with delay between
move_r  = post('/xarm/move',    {'servo_id':2,'angle':90,'speed':800})
test("Move servo",    move_r.get('ok'),                f"ok={move_r.get('ok')}")
time.sleep(1.5)
grip_r  = post('/xarm/gripper', {'action':'open'})
test("Gripper open",  grip_r.get('ok'),                f"ok={grip_r.get('ok')}")
time.sleep(1.5)
grip_r2 = post('/xarm/gripper', {'action':'close'})
test("Gripper close", grip_r2.get('ok'),               f"ok={grip_r2.get('ok')}")
time.sleep(1.5)
home_r  = post('/xarm/home',    {})
test("Home",          home_r.get('ok'),                f"ok={home_r.get('ok')}")
time.sleep(1.5)
stop_r  = post('/xarm/stop',    {})
test("Stop",          stop_r.get('ok') or stop_r.get('status')=='stopped', f"status={stop_r.get('status')}")

# Sequences
time.sleep(1)
rec = post('/xarm/record/start', {})
test("Rec start",     'status' in rec,                 rec.get('status'))
kf  = post('/xarm/record/keyframe', {'speed':800})
test("Keyframe",      kf.get('ok'),                    f"kf={kf.get('keyframes')}")
rs  = post('/xarm/record/stop', {'name':'final_test'})
test("Rec stop",      rs.get('ok'),                    f"kf={rs.get('keyframes')}")
seqs = get('/xarm/sequences')
test("Sequences list", 'sequences' in seqs,            f"{len(seqs.get('sequences',{}))} seqs")
time.sleep(1)
pl  = post('/xarm/sequence/play', {'name':'final_test'})
test("Play seq",      pl.get('ok'),                    f"steps={pl.get('steps_played')}")

# Preset
time.sleep(1)
pr_r = post('/xarm/preset/ready', {'speed':800})
test("Preset ready",  pr_r.get('ok'),                  str(pr_r.get('angles',{}))[:40])

print("\n=== AGENT CHAT ===")
chat_tests = [
    ('status',          lambda r: r.get('action')=='status',              6),
    ('what can you do', lambda r: r.get('action')=='help',                8),
    ('wave',            lambda r: r.get('ok') is True,                   10),
    ('ready position',  lambda r: 'preset' in r.get('action',''),        10),
    ('open gripper',    lambda r: r.get('ok') is True,                   10),
    ('xarm home',       lambda r: r.get('ok') is True,                   10),
    ('inspect',         lambda r: 'preset' in r.get('action',''),        10),
    ('reach',           lambda r: r.get('ok') is True,                   10),
    ('list devices',    lambda r: r.get('action')=='list_devices',        6),
    ('offline: what is ros', lambda r: r.get('action') in ('offline_llm','offline_status'), 20),
]
for msg, check, timeout in chat_tests:
    r = post('/agent/chat', {'message':msg,'session':'final_audit'}, t=timeout)
    ok = check(r) if 'error' not in r else False
    test(f"chat: '{msg}'", ok, f"action={r.get('action','ERR')} ok={r.get('ok','?')}")

print("\n=== SESSIONS ===")
sess = get('/sessions')
test("Sessions list", len(sess.get('sessions',[]))>0, f"{sess.get('count')} sessions")
hist = get('/session/final_audit/history')
test("History",       hist.get('count',0)>0,          f"{hist.get('count')} messages")

print("\n=== SKILLS ===")
sk = get('/skills')
test("Skills list",   sk.get('count',0)>=3,           f"{sk.get('count')} skills")
for s in sk.get('skills',[]):
    has_cmds = len(s.get('commands',[])) > 0
    has_desc = len(s.get('description','')) > 10
    test(f"Skill {s['name']}", has_cmds or has_desc, f"cmds={len(s.get('commands',[]))} desc={bool(s.get('description'))}")

invoke_r = post('/skill/invoke', {'skill':'system-monitor','command':'status'})
test("Skill invoke",  invoke_r.get('ok'),              f"action={invoke_r.get('result',{}).get('action','?')}")
reload_r = post('/skills/reload', {})
test("Skills reload", reload_r.get('ok') and reload_r.get('count',0)>0, f"{reload_r.get('count')} loaded")

print("\n=== OFFLINE AI ===")
ofs = get('/offline/status')
test("Ollama installed", ofs.get('ollama_installed'),  ofs.get('model','?'))
test("Model ready",      ofs.get('model_ready'),       ofs.get('model','?'))
test("KB topics",        bool(ofs.get('kb_topics')),   str(ofs.get('kb_topics',[][:3])))
off_r = post('/offline/chat', {'message':'what is inverse kinematics briefly?'}, t=20)
test("Offline chat",     bool(off_r.get('response')) and 'error' not in off_r,
     str(off_r.get('response',''))[:50])

print("\n=== WEBSOCKET ===")
ws_events = []
ws_done = threading.Event()
def _ws_test():
    try:
        import websocket as ws_lib
        ws = ws_lib.create_connection('ws://192.168.1.163:8085/ws', timeout=5)
        ws_events.append(json.loads(ws.recv()))
        ws.close()
    except Exception as e:
        ws_events.append({'error': str(e)})
    ws_done.set()
t = threading.Thread(target=_ws_test, daemon=True)
t.start()
ws_done.wait(timeout=8)
ev = ws_events[0] if ws_events else {}
test("WS connect",     ev.get('event')=='connected',  f"event={ev.get('event','?')}")
if ev.get('event')=='connected':
    sys_p = ev.get('payload',{}).get('system',{})
    test("WS payload",   'hostname' in sys_p,          f"host={sys_p.get('hostname')}")

print("\n=== NIS / GENERAL AI ===")
nis_r = post('/agent/chat', {'message':'explain briefly what a raspberry pi is'}, t=20)
test("AI routing",   bool(nis_r.get('response')),    f"via={nis_r.get('action','?')} skill={nis_r.get('skill','?')}")

print("\n" + "="*55)
passed = sum(1 for ok,_,_ in results if ok)
total  = len(results)
print(f"RESULT: {passed}/{total} tests passed")
failed = [(n,d) for ok,n,d in results if not ok]
if failed:
    print("\nFAILURES:")
    for n,d in failed:
        print(f"  ✗ {n}: {d}")
else:
    print("ALL TESTS PASSED ✅")
print("="*55)

ssh.close()
