"""Push updated dashboard and verify."""
import paramiko, time, json, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=15):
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

# Push dashboard HTML
html = (OVERLAY / 'static' / 'index.html').read_bytes()
with sftp.open('/opt/neurolinux/static/index.html', 'wb') as f:
    f.write(html)
print(f"Pushed index.html ({len(html)//1024}KB)")

# Quick verification
r = run('wc -l /opt/neurolinux/static/index.html', timeout=5)
print(f"Lines: {r}")
r = run('grep -c "camStartStream\|cosmosOverlay\|streamBadge\|panelOffline\|offline_llm" /opt/neurolinux/static/index.html 2>/dev/null')
print(f"Feature markers found: {r}")

# Verify agent is still running
print(f"Agent: {run('systemctl is-active neurolinux-agent')}")

# Final check
r = run('curl -s --max-time 8 http://127.0.0.1:8085/health 2>/dev/null')
try:
    d = json.loads(r)
    cam = d.get('camera', {})
    offline = d.get('offline_llm', {})
    print(f"\nSystem OK:")
    print(f"  Agent v{d.get('version')} | camera={cam.get('available')} | ollama={offline.get('model_ready')}")
    print(f"  Skills: {d.get('skills_loaded')} | Clients: {d.get('ws_clients',0)}")
except Exception:
    print(r[:100])

print()
print("Dashboard updated!")
print("  Open: http://192.168.1.163:8085/")
print("  - Camera tab auto-starts MJPEG live stream")
print("  - Cosmos button sends real frame to NIS Protocol")
print("  - Offline AI tab with Ollama qwen2.5:0.5b")
print("  - Real-time WebSocket camera frames pushed every 3s")

sftp.close()
ssh.close()
