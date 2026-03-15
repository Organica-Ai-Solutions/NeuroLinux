import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

def sh(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print("=" * 55)
print("  NeuroLinux Final Status Check")
print("=" * 55)

# 1. Services
print("\n[1] Services")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/system")
try:
    d = json.loads(r)
    svcs = d.get('services', {})
    for name, status in svcs.items():
        icon = "✅" if status == "active" else ("⚫" if status == "not-installed" else "🔴")
        print(f"  {icon} {name}: {status}")
    print(f"  NIS reachable: {'✅' if d.get('nis_reachable') else '🔴'} ({d.get('nis_url','')})")
    print(f"  Docker installed: {'✅' if d.get('docker_installed') else '⚫ no'}")
except:
    print("  ERROR:", r[:100])

# 2. Camera
print("\n[2] Camera")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
try:
    d = json.loads(r)
    print(f"  Available: {'✅' if d.get('available') else '🔴'} | Type: {d.get('type')} | Last frame: {d.get('last_frame')}")
except:
    print("  ERROR:", r[:100])

r = curl("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8085/camera/stream")
print(f"  MJPEG stream: {'✅' if r.strip()=='200' else '🔴'} HTTP {r.strip()}")

r = curl("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
try:
    d = json.loads(r)
    has_img = 'image_base64' in d and bool(d['image_base64'])
    print(f"  Snapshot JSON: {'✅' if has_img else '🔴'} ok={d.get('ok')} has_image={has_img}")
except:
    print("  ERROR:", r[:80])

# 3. xArm
print("\n[3] xArm")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/xarm/status")
try:
    d = json.loads(r)
    print(f"  Connected: {'✅' if d.get('connected') else '🔴'} | Device: {d.get('device')} | Interface: {d.get('interface')}")
except:
    print("  ERROR:", r[:100])

# 4. Offline LLM
print("\n[4] Offline LLM")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/offline/status")
try:
    d = json.loads(r)
    print(f"  Ready: {'✅' if d.get('model_ready') else '🔴'} | Model: {d.get('model')} | Ollama: {d.get('ollama_installed')}")
except:
    print("  ERROR:", r[:100])

# 5. Cosmos Cookoff
print("\n[5] Cosmos Cookoff")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/cookoff/status")
try:
    d = json.loads(r)
    print(f"  Mode: {d.get('mode')} | Agent: {d.get('agent_active')} | Live: {d.get('live_active')}")
    print(f"  Frames analyzed: {d.get('total_frames_analyzed')} | Reasoning calls: {d.get('total_reasoning_calls')}")
    print(f"  Video frames: {d.get('video_frames')} | Actions executed: {d.get('total_actions_executed')}")
except:
    print("  ERROR:", r[:100])

# 6. NIS Protocol
print("\n[6] NIS Protocol")
r = curl("curl -s --max-time 5 http://192.168.1.160:8000/health")
try:
    d = json.loads(r)
    print(f"  Status: {'✅' if d.get('status')=='healthy' else '🔴'} | Version: {d.get('version')} | Routes: {d.get('modular_routes')}")
except:
    print("  ERROR:", r[:100])

# 7. WebSocket
print("\n[7] WebSocket")
ws_status = sh("ss -tlnp | grep 8085")
print(f"  Port 8085: {'✅ listening' if '8085' in ws_status else '🔴 not found'}")

# 8. Dashboard HTML
print("\n[8] Dashboard")
r = curl("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8085/")
print(f"  Dashboard UI: {'✅' if r.strip()=='200' else '🔴'} HTTP {r.strip()}")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/ | grep -c 'panel-cookoff'")
print(f"  Cookoff panel in HTML: {'✅' if r.strip()=='1' else '🔴'} (count={r.strip()})")

# 9. Camera service stability
print("\n[9] Camera service stability")
status = sh("systemctl is-active neurolinux-camera")
restarts = sh("systemctl show neurolinux-camera --property=NRestarts --value 2>/dev/null || echo '?'")
print(f"  Status: {'✅' if status=='active' else '🔴'} {status} | Restarts: {restarts}")

print("\n" + "=" * 55)
print("  Git log (last 3 commits):")
print("=" * 55)
ssh.close()
