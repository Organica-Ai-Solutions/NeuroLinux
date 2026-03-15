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
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

print("=== Camera devices ===")
print(run("ls -la /dev/video* 2>/dev/null"))
print(run("v4l2-ctl --list-devices 2>/dev/null | head -20"))

print("\n=== Camera formats (video20) ===")
print(run("v4l2-ctl -d /dev/video20 --list-formats-ext 2>/dev/null | head -30"))

print("\n=== Python OpenCV camera test ===")
print(run("""
/opt/neurolinux/venv/bin/python3 -c "
import cv2, os
# Try all video devices
for i in [0,1,2,20,21]:
    dev = f'/dev/video{i}'
    if not os.path.exists(dev): continue
    cap = cv2.VideoCapture(dev)
    if cap.isOpened():
        ret, f = cap.read()
        cap.release()
        print(f'{dev}: opened={True} frame={ret} shape={f.shape if ret else None}')
    else:
        print(f'{dev}: failed to open')
" 2>&1 | head -15
"""))

print("\n=== picamera2 test ===")
print(run("""
/opt/neurolinux/venv/bin/python3 -c "
try:
    from picamera2 import Picamera2
    cam = Picamera2()
    print('picamera2 available:', cam.camera_properties.get('Model','?'))
    cam.close()
except Exception as e:
    print('picamera2 error:', e)
" 2>&1 | head -5
"""))

print("\n=== BitNet check ===")
print(run("which bitnet-cpp 2>/dev/null || echo no-bitnet-cpp"))
print(run("find /opt/neurolinux -name '*.gguf' -o -name '*.bin' 2>/dev/null | head -5"))
print(run("ls /opt/neurolinux/models/ 2>/dev/null"))

print("\n=== NIS Protocol cosmos/vision endpoints ===")
print(run("curl -s --max-time 5 http://192.168.1.160:8000/cookoff/robot-plan -X POST -H 'Content-Type: application/json' -d '{\"query\":\"test\"}' 2>&1 | head -3"))
print(run("curl -s --max-time 5 http://192.168.1.160:8000/docs 2>/dev/null | grep -oP '\"path\":\"/[^\"]+\"' | head -20 | grep -i 'cook\\|cosmos\\|vision\\|bitnet'"))

print("\n=== NIS Protocol health ===")
print(run("curl -s --max-time 5 http://192.168.1.160:8000/health 2>/dev/null | head -3"))

print("\n=== neurolinux-camera service ===")
print(run("systemctl is-active neurolinux-camera"))
print(run("journalctl -u neurolinux-camera --no-pager -n 10 -o cat 2>/dev/null"))

print("\n=== Installed Python packages (vision) ===")
print(run("/opt/neurolinux/venv/bin/pip list 2>/dev/null | grep -i 'cv2\\|opencv\\|camera\\|picam\\|numpy'"))

ssh.close()
