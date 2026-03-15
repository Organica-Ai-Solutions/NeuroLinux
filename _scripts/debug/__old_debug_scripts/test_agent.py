"""Test the new NeuroLinux Agent from Windows"""
import urllib.request, json, time

PI = "http://192.168.1.163"
PORT = 8085

def get(path):
    try:
        r = urllib.request.urlopen(f"{PI}:{PORT}{path}", timeout=8)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

def post(path, data):
    try:
        req = urllib.request.Request(
            f"{PI}:{PORT}{path}",
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        r = urllib.request.urlopen(req, timeout=15)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

print("=" * 60)
print("  NeuroLinux Agent API Test")
print("=" * 60)

# Health
h = get("/health")
print("\n[HEALTH]", json.dumps(h, indent=2))

# System info
s = get("/system")
if "error" not in s:
    print("\n[SYSTEM]")
    print(f"  Host  : {s.get('hostname')}")
    print(f"  CPU   : {s.get('cpu_pct', 0):.0f}%")
    print(f"  Mem   : {s.get('mem_str')}")
    print(f"  Disk  : {s.get('disk')}")
    print(f"  Temp  : {s.get('temp')}")
    print(f"  Camera: {s.get('camera', {}).get('detected')}")
    print(f"  xArm  : {s.get('xarm', {}).get('detected')} ({s.get('xarm',{}).get('port')})")
    print(f"  Services: {s.get('services')}")
else:
    print("[SYSTEM ERROR]", s)

# Chat: status
print("\n[CHAT - status]")
r = post("/agent/chat", {"message": "system status"})
print(f"  {r.get('response', r.get('error'))}")

# Chat: devices
print("\n[CHAT - devices]")
r = post("/agent/chat", {"message": "list devices"})
print(f"  {r.get('response', r.get('error'))}")

# Chat: unknown
print("\n[CHAT - hello]")
r = post("/agent/chat", {"message": "hello what can you do"})
print(f"  {r.get('response', r.get('error'))[:200]}")
