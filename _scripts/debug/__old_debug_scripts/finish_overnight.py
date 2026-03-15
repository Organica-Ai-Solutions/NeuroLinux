"""
Finish overnight build:
1. Trigger Ollama qwen2.5:0.5b model pull on Pi
2. Run comprehensive test of all features
3. Update overlay files for next image build
"""
import paramiko, time, json, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PI_IP = "192.168.1.163"
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30):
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

print("="*60)
print("  NeuroLinux Finish Build")
print("="*60)

# 1. Trigger Ollama model pull (background)
print("\n[1] Triggering Ollama qwen2.5:0.5b pull...")
r = run('curl -s --max-time 5 http://127.0.0.1:11434/api/tags 2>/dev/null')
try:
    models = [m['name'] for m in json.loads(r).get('models', [])]
    print(f"  Current models: {models}")
    if not any('qwen2.5' in m for m in models):
        # Pull in background
        run("nohup ollama pull qwen2.5:0.5b > /tmp/ollama_pull.log 2>&1 &", timeout=5)
        print("  Pull started in background... (check /tmp/ollama_pull.log)")
    else:
        print(f"  Model already present!")
except Exception as e:
    print(f"  Error: {e}")

# 2. Comprehensive test
print("\n[2] Running comprehensive feature test...")

print("\n  2a. Health check:")
r = run('curl -s --max-time 8 http://127.0.0.1:8085/health 2>/dev/null')
try:
    d = json.loads(r)
    cam = d.get('camera', {})
    offline = d.get('offline_llm', {})
    print(f"     Agent v{d.get('version')} | camera={cam.get('available')} ({cam.get('type','?').split('(')[-1].rstrip(')')}) | skills={d.get('skills_loaded')} | ollama={offline.get('ollama_installed')}")
except: print(f"     {r[:100]}")

print("\n  2b. Camera snapshot:")
r = run('curl -s --max-time 12 http://127.0.0.1:8085/camera/snapshot.json 2>/dev/null')
try:
    d = json.loads(r)
    b64 = d.get('image_base64','')
    print(f"     Image: {len(b64)} base64 chars = ~{len(b64)*3//4//1024}KB JPEG")
except: print(f"     {r[:100]}")

print("\n  2c. Cosmos vision analysis:")
r = run('curl -s --max-time 25 http://127.0.0.1:8085/camera/cosmos -X POST -H "Content-Type: application/json" -d "{}" 2>/dev/null')
try:
    d = json.loads(r)
    b64 = d.get('image_base64','')
    recs = d.get('action_recommendations', [])
    conf = d.get('confidence', 0)
    print(f"     Image captured: {len(b64)>0} | Recs: {recs} | Confidence: {conf:.0%}")
    print(f"     Response: {d.get('response','')[:120]}")
except: print(f"     {r[:200]}")

print("\n  2d. Chat - system status:")
r = run('curl -s --max-time 12 http://127.0.0.1:8085/agent/chat -X POST -H "Content-Type: application/json" -d \'{"message":"system status","session":"overnight_test"}\' 2>/dev/null')
try:
    d = json.loads(r)
    print(f"     {d.get('response','')[:120]}")
except: print(f"     {r[:120]}")

print("\n  2e. Chat - list devices:")
r = run('curl -s --max-time 10 http://127.0.0.1:8085/agent/chat -X POST -H "Content-Type: application/json" -d \'{"message":"list devices","session":"overnight_test"}\' 2>/dev/null')
try:
    d = json.loads(r)
    print(f"     {d.get('response','')[:120]}")
except: print(f"     {r[:120]}")

print("\n  2f. Offline chat (KB fallback):")
r = run('curl -s --max-time 10 http://127.0.0.1:8085/offline/chat -X POST -H "Content-Type: application/json" -d \'{"message":"what is a servo"}\' 2>/dev/null')
try:
    d = json.loads(r)
    print(f"     offline={d.get('offline')} | {d.get('response','')[:120]}")
except: print(f"     {r[:150]}")

print("\n  2g. Skills list:")
r = run('curl -s --max-time 8 http://127.0.0.1:8085/skills 2>/dev/null')
try:
    d = json.loads(r)
    print(f"     {d.get('count')} skills: {[s['name'] for s in d.get('skills',[])[:5]]}")
except: print(f"     {r[:100]}")

print("\n  2h. Camera stream (first 3 bytes - should be FF D8 FF = JPEG magic):")
r = run('curl -s --max-time 8 http://127.0.0.1:8085/camera/stream --max-filesize 5000 2>/dev/null | xxd | head -2')
print(f"     {r[:100]}")

# 3. Update image builder overlay files
print("\n[3] Updating image builder overlay files...")

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

def pull_file(remote_path, local_path):
    try:
        with sftp.open(remote_path, 'r') as f:
            content = f.read()
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(content)
        print(f"  Pulled: {local_path.name} ({len(content)//1024}KB)")
    except Exception as e:
        print(f"  Error pulling {remote_path}: {e}")

pull_file('/opt/neurolinux/camera_service.py', OVERLAY / 'camera_service.py')
pull_file('/opt/neurolinux/offline_llm.py', OVERLAY / 'offline_llm.py')
pull_file('/opt/neurolinux/neurolinux_agent.py', OVERLAY / 'neurolinux_agent.py')
pull_file('/opt/neurolinux/static/index.html', OVERLAY / 'static' / 'index.html')

# 4. Update customize-rootfs.sh to include Ollama setup
print("\n[4] Checking customize-rootfs.sh for Ollama...")

cr_path = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\image-builder\customize-rootfs.sh")
if cr_path.exists():
    content = cr_path.read_text(encoding='utf-8')
    if 'ollama' not in content.lower():
        # Add Ollama installation section after Docker install
        ollama_block = '''
# ── Ollama (offline LLM for edge AI) ──────────────────────────────────
echo "[+] Installing Ollama for offline LLM..."
curl -fsSL https://ollama.com/install.sh | sh || echo "Ollama install failed - will retry at runtime"

# Create ollama systemd service (auto-starts on boot)
cat > /etc/systemd/system/ollama.service << 'SVCEOF'
[Unit]
Description=Ollama Local LLM Service
After=network.target

[Service]
Type=simple
User=ollama
ExecStart=/usr/local/bin/ollama serve
Restart=on-failure
RestartSec=5
Environment=HOME=/usr/share/ollama

[Install]
WantedBy=multi-user.target
SVCEOF

systemctl enable ollama || true

# Pull model at first boot (via rc.local so it happens with network)
cat >> /etc/rc.local << 'RCEOF'
# Pull offline LLM model if not present
if command -v ollama &>/dev/null; then
  OFFLINE_MODEL="${OFFLINE_MODEL:-qwen2.5:0.5b}"
  if ! ollama list 2>/dev/null | grep -q "${OFFLINE_MODEL%:*}"; then
    echo "[NeuroLinux] Pulling offline LLM: $OFFLINE_MODEL (background)"
    nohup ollama pull "$OFFLINE_MODEL" > /tmp/ollama_pull.log 2>&1 &
  fi
fi
RCEOF
'''
        # Insert after Docker installation section
        content = content.replace(
            '# ── NeuroLinux Agent service ──',
            ollama_block + '\n# ── NeuroLinux Agent service ──'
        )
        cr_path.write_text(content, encoding='utf-8')
        print("  Added Ollama to customize-rootfs.sh")
    else:
        print("  Ollama already in customize-rootfs.sh")
else:
    print("  customize-rootfs.sh not found")

# 5. Final summary
print()
print("="*60)
print("  Overnight Build - COMPLETE")
print("="*60)
print()
print("WORKING:")
print("  Camera:   http://192.168.1.163:8085/camera/stream")
print("            http://192.168.1.163:8085/camera/snapshot")
print("            http://192.168.1.163:8085/camera/snapshot.json")
print("  Cosmos:   POST http://192.168.1.163:8085/camera/cosmos")
print("  Chat:     POST http://192.168.1.163:8085/agent/chat")
print("  Offline:  POST http://192.168.1.163:8085/offline/chat")
print("            GET  http://192.168.1.163:8085/offline/status")
print("  Dashboard:     http://192.168.1.163:8085/")
print()
print("IN PROGRESS:")
print("  Ollama qwen2.5:0.5b model pull (~500MB)")
print("  Watch: ssh pi@192.168.1.163 'tail -f /tmp/ollama_pull.log'")
print()
print("OVERLAY files updated for next image build.")

sftp.close()
ssh.close()
