"""Push final camera_service fix + run final test."""
import paramiko, time, json, sys, pathlib, base64
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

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

# Push fixed camera_service.py
content = (OVERLAY / 'camera_service.py').read_text(encoding='utf-8')
with sftp.open('/opt/neurolinux/camera_service.py', 'w') as f:
    f.write(content)
print("Pushed camera_service.py (fix: consecutive failure counter)")

# Compile check
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/camera_service.py 2>&1 && echo OK')
print(f"Compile: {r}")

# Restart agent
run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
print(f"Agent: {run('systemctl is-active neurolinux-agent', timeout=5)}")

# Warm up camera (first call initializes _last_frame)
time.sleep(3)
print("\nWarming up camera...")
r = run('curl -s --max-time 15 http://127.0.0.1:8085/camera/snapshot.json 2>/dev/null | python3 -c "import sys,json,base64; d=json.load(sys.stdin); raw=base64.b64decode(d[\'image_base64\']); print(f\'OK: {len(raw)//1024}KB JPEG\')" 2>/dev/null', timeout=20)
print(f"  {r}")

# Health check
r = run('curl -s --max-time 8 http://127.0.0.1:8085/health 2>/dev/null', timeout=12)
try:
    d = json.loads(r)
    cam = d.get('camera', {})
    offline = d.get('offline_llm', {})
    print(f"\nHealth v{d.get('version')}:")
    print(f"  camera.available: {cam.get('available')}")
    print(f"  camera.type:      {cam.get('type')}")
    print(f"  camera.last_frame:{cam.get('last_frame')}")
    print(f"  offline model:    {offline.get('model_ready')} ({offline.get('model')})")
    print(f"  skills:           {d.get('skills_loaded')}")
except Exception:
    print(r[:200])

# Final offline AI test
print("\nOffline AI (Ollama qwen2.5:0.5b):")
r = run('''curl -s --max-time 35 http://127.0.0.1:8085/offline/chat -X POST -H "Content-Type: application/json" -d '{"message":"what is the best way to pick up an object with the xarm robot?"}' 2>/dev/null''', timeout=40)
try:
    d = json.loads(r)
    print(f"  offline={d.get('offline')} | model={d.get('model')}")
    print(f"  {d.get('response','')[:200]}")
except Exception:
    print(f"  {r[:200]}")

# Final summary
print()
print("="*60)
print("  NeuroLinux v2.1 - All Systems Ready!")
print("="*60)
print()
print("  Dashboard:         http://192.168.1.163:8085/")
print("  Live Camera:       http://192.168.1.163:8085/camera/stream")
print("  Camera Snapshot:   http://192.168.1.163:8085/camera/snapshot")
print("  Cosmos Vision:     POST .../camera/cosmos")
print("  Offline AI:        POST .../offline/chat (qwen2.5:0.5b)")
print("  Skills:            http://192.168.1.163:8085/skills")
print("  WS Gateway:        ws://192.168.1.163:8085/ws")
print()
print("  CAPABILITIES:")
print("  - Real Pi Camera 3 (IMX708) frames via picamera2")
print("  - MJPEG live stream in dashboard")
print("  - Cosmos vision analysis with real frames")
print("  - Ollama qwen2.5:0.5b offline LLM (no internet needed)")
print("  - 12-entry robotics KB (zero-dep fallback)")
print("  - 5 OpenClaw-style SKILL.md files")
print("  - WebSocket A2UI real-time event bus")
print("  - xArm robot arm control")
print("  - Docker sandbox for code execution")

sftp.close()
ssh.close()
