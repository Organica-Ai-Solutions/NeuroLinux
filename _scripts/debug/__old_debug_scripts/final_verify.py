"""Final verification of all overnight work."""
import paramiko, time, json, sys, base64
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import urllib.request, urllib.error

PI = "192.168.1.163"
BASE = f"http://{PI}:8085"

def http_get(path, timeout=10):
    try:
        r = urllib.request.urlopen(f"{BASE}{path}", timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

def http_post(path, body, timeout=20):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f"{BASE}{path}", data=data, headers={"Content-Type":"application/json"}, method="POST")
        r = urllib.request.urlopen(req, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}

print("="*60)
print("  NeuroLinux v2.1 - Final Verification")
print("="*60)

# Health
d = http_get("/health", 10)
cam = d.get("camera", {})
offline = d.get("offline_llm", {})
print(f"\n Agent v{d.get('version')} | {d.get('status')}")
print(f"  Camera: {cam.get('available')} ({cam.get('type','?')})")
print(f"  Skills: {d.get('skills_loaded')} loaded")
print(f"  Ollama: installed={offline.get('ollama_installed')} model_ready={offline.get('model_ready')}")

# Force recheck by hitting offline/status
d2 = http_get("/offline/status", 8)
print(f"\n Offline LLM status:")
print(f"  ollama_installed: {d2.get('ollama_installed')}")
print(f"  ollama_running:   {d2.get('ollama_running')}")
print(f"  model_ready:      {d2.get('model_ready')}")
print(f"  model:            {d2.get('model')}")
print(f"  kb_entries:       {d2.get('kb_entries')}")

# Camera snapshot
print(f"\n Camera snapshot:")
d3 = http_get("/camera/snapshot.json", 10)
if "image_base64" in d3:
    b64 = d3["image_base64"]
    raw = base64.b64decode(b64)
    magic = raw[:3].hex()
    print(f"  OK - {len(raw)//1024}KB JPEG (magic: {magic}, expect: ffd8ff)")
else:
    print(f"  Error: {d3}")

# Cosmos
print(f"\n Cosmos vision:")
d4 = http_post("/camera/cosmos", {}, 25)
if "image_base64" in d4:
    recs = d4.get("action_recommendations", [])
    conf = d4.get("confidence", 0)
    b64 = d4["image_base64"]
    raw = base64.b64decode(b64)
    print(f"  Frame: {len(raw)//1024}KB | confidence: {conf:.0%}")
    print(f"  Recommendations: {recs}")
    print(f"  Response: {d4.get('response','')[:100]}")
else:
    print(f"  Error: {d4}")

# Offline chat
print(f"\n Offline chat (what is a servo):")
d5 = http_post("/offline/chat", {"message": "what is a servo"}, 30)
if "response" in d5 and not d5.get("error"):
    print(f"  model_ready={d5.get('offline')} | response: {d5.get('response','')[:120]}")
else:
    print(f"  Error/timeout: {d5}")

print(f"\n Offline chat (wave hello with arm):")
d6 = http_post("/offline/chat", {"message": "how do I make the robot arm wave"}, 30)
if "response" in d6 and not d6.get("error"):
    print(f"  {d6.get('response','')[:150]}")
else:
    print(f"  Error: {d6}")

# Agent chat with real AI routing
print(f"\n Agent chat (NIS Protocol):")
d7 = http_post("/agent/chat", {"message": "what do you see through the camera", "session": "verify"}, 25)
print(f"  action={d7.get('action')} | skill={d7.get('skill')}")
print(f"  {d7.get('response','')[:120]}")

# Skills
print(f"\n Skills:")
d8 = http_get("/skills", 8)
for s in d8.get("skills", []):
    print(f"  [{s['name']}] {s.get('description','')[:60]}")

# Camera stream headers
print(f"\n Camera stream (MJPEG):")
try:
    r = urllib.request.urlopen(f"{BASE}/camera/stream", timeout=5)
    ct = r.headers.get("Content-Type","")
    print(f"  Content-Type: {ct}")
    # Read first chunk
    chunk = r.read(500)
    if b"Content-Type: image/jpeg" in chunk:
        print(f"  First frame: {len(chunk)} bytes | MJPEG confirmed!")
    else:
        print(f"  First chunk: {chunk[:60]}")
    r.close()
except Exception as e:
    print(f"  Stream error: {e}")

print()
print("="*60)
print("  SUMMARY")
print("="*60)
print(f"  Dashboard:     http://{PI}:8085/")
print(f"  Camera stream: http://{PI}:8085/camera/stream")
print(f"  Cosmos:        POST http://{PI}:8085/camera/cosmos")
print(f"  Offline AI:    POST http://{PI}:8085/offline/chat")
print(f"  WS Gateway:    ws://{PI}:8085/ws")
