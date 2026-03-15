import urllib.request, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
BASE = 'http://192.168.1.163:8085'

def get(p, t=8):
    try:
        r = urllib.request.urlopen(BASE+p, timeout=t)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

h = get('/health')
cam = h.get('camera', {})
offline = h.get('offline_llm', {})
print('=== NeuroLinux v2.1 Current State ===')
print('Agent:   v%s | %s' % (h.get('version','?'), h.get('status','?')))
print('Camera:  available=%s frame=%sKB type=%s' % (cam.get('available'), cam.get('last_frame_size',0)//1024, cam.get('type','?')))
print('xArm:   ', h.get('xarm'))
print('Offline: model_ready=%s model=%s' % (offline.get('model_ready'), offline.get('model')))
print('Skills: ', h.get('skills_loaded'))
print()
d = get('/system', 10)
if 'services' in d:
    print('Services:')
    for k, v in d['services'].items():
        print('  %-25s %s' % (k, v))
    print()
    print('System:  CPU=%s%% Mem=%s Temp=%s Disk=%s' % (
        d.get('cpu_pct','?'), d.get('mem_str','?'), d.get('temp','?'), d.get('disk','?')))
else:
    print('System error:', d.get('error','?'))

# Check NIS Protocol
print()
print('=== NIS Protocol (192.168.1.160:8000) ===')
try:
    r = urllib.request.urlopen('http://192.168.1.160:8000/health', timeout=6)
    nis = json.loads(r.read())
    print('NIS health:', nis.get('status'), 'v'+str(nis.get('version','?')))
except Exception as e:
    print('NIS unreachable:', e)

# Check what routes exist
try:
    import urllib.request
    r = urllib.request.urlopen('http://192.168.1.160:8000/openapi.json', timeout=6)
    spec = json.loads(r.read())
    paths = list(spec.get('paths', {}).keys())
    chat_paths = [p for p in paths if 'chat' in p or 'agent' in p or 'cosmos' in p]
    print('Chat/Agent/Cosmos routes:', chat_paths[:10])
except Exception as e:
    print('OpenAPI error:', e)
