import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# Direct proxy test
print("=== Proxy direct ===")
print("/snapshot HTTP:", sh("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8009/snapshot"))
print("/snapshot size:", sh("curl -s --max-time 5 http://127.0.0.1:8009/snapshot | wc -c"))
print("/stream HTTP:", sh("curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://127.0.0.1:8009/stream"))

# Agent snapshot
print("\n=== Agent snapshot ===")
print("/camera/snapshot HTTP:", sh("curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1:8085/camera/snapshot"))
r = sh("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
try:
    d = json.loads(r)
    print("/camera/snapshot.json:", "ok=%s has_img=%s" % (d.get('ok'), 'image_base64' in d and bool(d.get('image_base64'))))
except:
    print("/camera/snapshot.json raw:", r[:150])

# Check camera_service _last_frame via a quick Python test
print("\n=== camera_service probe ===")
out = sh("""cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 -c "
import sys; sys.path.insert(0,'/opt/neurolinux')
from camera_service import capture_b64, get_camera_info
info = get_camera_info()
print('info:', info)
b64 = capture_b64(quality=70)
print('b64 len:', len(b64) if b64 else 0)
" 2>&1""", t=12)
print(out[:500])

ssh.close()
