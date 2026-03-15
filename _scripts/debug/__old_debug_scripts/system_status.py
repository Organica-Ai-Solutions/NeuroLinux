"""Quick system status check."""
import urllib.request, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://192.168.1.163:8085'

def get(path):
    try:
        return json.loads(urllib.request.urlopen(f'{BASE}{path}', timeout=8).read())
    except Exception as e:
        return {'error': str(e)}

h = get('/health')
print("=== NeuroLinux Agent Status ===")
print(f"Agent:   v{h.get('version')} | {h.get('status')}")
print(f"xArm:    {h.get('xarm')}")
cam = h.get('camera', {})
print(f"Camera:  available={cam.get('available')} | type={cam.get('type','?')}")
ollama = h.get('offline_llm', {})
print(f"Ollama:  ready={ollama.get('model_ready')} | model={ollama.get('model','?')}")
print(f"NIS:     {h.get('nis_url')}")

print("\n=== xArm Status ===")
xs = get('/xarm/status')
print(f"Connected: {xs.get('connected')} | Device: {xs.get('device')} | Interface: {xs.get('interface')}")
print(f"Model: {xs.get('model')}")

print("\n=== Skills ===")
skills = get('/skills')
for s in skills.get('skills', []):
    print(f"  - {s.get('name')}: {s.get('description','')[:60]}")

print("\nDashboard: http://192.168.1.163:8085/")
