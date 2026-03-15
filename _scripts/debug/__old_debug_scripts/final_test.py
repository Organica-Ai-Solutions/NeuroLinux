import urllib.request, json

BASE = 'http://192.168.1.163:8085'

print('=== NeuroLinux Agent v2.0 - OpenClaw Integration ===')

r = urllib.request.urlopen(BASE+'/health', timeout=8)
h = json.loads(r.read())
print(f'Agent:    v{h["version"]} | skills={h["skills_loaded"]} | camera={h["camera"]} | xarm={h["xarm"]} | docker={h["docker"]}')

r = urllib.request.urlopen(BASE+'/skills', timeout=8)
sk = json.loads(r.read())
print(f'Skills:   {sk["count"]} loaded: {[s["name"] for s in sk["skills"]]}')

r = urllib.request.urlopen(BASE+'/sessions', timeout=8)
sess = json.loads(r.read())
print(f'Sessions: {len(sess["sessions"])} stored')

r = urllib.request.urlopen(BASE+'/', timeout=8)
html = r.read()
ws_enabled = b'WebSocket' in html
a2ui_enabled = b'A2UI' in html or b'a2ui' in html
print(f'Dashboard: {len(html)} bytes | WebSocket={ws_enabled} | A2UI={a2ui_enabled}')

print()
for msg in ['system status', 'list devices', 'skills']:
    req = urllib.request.Request(BASE+'/agent/chat',
        data=json.dumps({'message': msg}).encode(),
        headers={'Content-Type': 'application/json'}, method='POST')
    r = urllib.request.urlopen(req, timeout=10)
    d = json.loads(r.read())
    print(f'[{msg}] action={d.get("action")} skill={d.get("skill","—")}')
    print(f'  {d.get("response","")[:100]}')

print()
print('All endpoints working!')
print('Dashboard: http://192.168.1.163:8085/')
print('WS Gateway: ws://192.168.1.163:8085/ws')
print('Skill browser: http://192.168.1.163:8085/skills')
print('Session history: http://192.168.1.163:8085/sessions')
print('Sandbox: POST http://192.168.1.163:8085/sandbox/run')
