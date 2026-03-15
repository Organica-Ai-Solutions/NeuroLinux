"""Fix camera - check neurolinux-camera endpoints then fix agent to proxy it."""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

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

# Check camera service
print("=== neurolinux-camera status ===")
print(run("systemctl is-active neurolinux-camera"))
print(run("journalctl -u neurolinux-camera --no-pager -n 5 -o cat"))

print("\n=== Camera service endpoints ===")
print(run("curl -s --max-time 5 http://127.0.0.1:8009/health 2>/dev/null"))
print(run("curl -s --max-time 5 http://127.0.0.1:8009/ 2>/dev/null | head -3"))

print("\n=== Try snapshot from camera service ===")
r = run("curl -s --max-time 10 http://127.0.0.1:8009/snapshot 2>/dev/null | python3 -c \"import sys,json; d=json.load(sys.stdin); print('image_b64:', bool(d.get('image_base64','')[:5]))\" 2>/dev/null")
print(r or "No response from /snapshot")

print("\n=== Try /frame endpoint ===")
r2 = run("curl -s --max-time 10 http://127.0.0.1:8009/frame 2>/dev/null | head -1")
print(f"Frame endpoint: {r2[:100]}")

print("\n=== neurolinux_camera.py routes ===")
print(run("grep -n '@app\\|def ' /opt/neurolinux/neurolinux_camera.py 2>/dev/null | head -30"))

print("\n=== Can camera be restarted to fix timeout? ===")
print(run("sudo systemctl restart neurolinux-camera && sleep 4 && systemctl is-active neurolinux-camera"))
print(run("journalctl -u neurolinux-camera --no-pager -n 8 -o cat"))

print("\n=== After restart - try snapshot ===")
time.sleep(2)
r = run("curl -s --max-time 10 http://127.0.0.1:8009/snapshot 2>/dev/null")
try:
    d = json.loads(r)
    has_img = bool(d.get('image_base64', ''))
    print(f"Snapshot: keys={list(d.keys())} has_image={has_img}")
except Exception:
    print(f"Raw response: {r[:200]}")

ssh.close()
