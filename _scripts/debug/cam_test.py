"""Test Pi camera capture and fix agent snapshot."""
import paramiko

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

CAM_TEST = '''
import subprocess, sys

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=15)
    return (r.stdout + r.stderr).strip()

# 1. picamera2 in venv?
print("=== picamera2 in venv ===")
out = sh("/opt/neurolinux/venv/bin/python3 -c 'import picamera2; print(picamera2.__version__)'")
print(out)

# 2. picamera2 in system python?
print("=== picamera2 system ===")
out2 = sh("python3 -c 'import picamera2; print(picamera2.__version__)'")
print(out2)

# 3. What does current agent snapshot code look like?
print("=== agent snapshot section ===")
print(sh("grep -n 'snapshot\\|picamera\\|VideoCapture\\|camera' /opt/neurolinux/neurolinux_agent.py | head -20"))

# 4. Try actual capture with picamera2 using system python
print("=== live frame test (system python) ===")
print(sh("python3 -c \\"from picamera2 import Picamera2; import base64,io; from PIL import Image; cam=Picamera2(); cam.configure(cam.create_still_configuration(main={'size':(640,480)})); cam.start(); import time; time.sleep(1.5); arr=cam.capture_array(); cam.stop(); img=Image.fromarray(arr); buf=io.BytesIO(); img.save(buf,format='JPEG',quality=70); b64=base64.b64encode(buf.getvalue()).decode(); print(f'OK {len(b64)} chars')\\""))

# 5. Check current /camera/snapshot response from agent
print("=== agent /camera/snapshot ===")
import urllib.request, json
try:
    r = urllib.request.urlopen("http://localhost:8085/camera/snapshot", timeout=8)
    d = json.loads(r.read())
    img = d.get("image_base64") or d.get("image")
    print(f"ok={d.get('ok')} image={'YES '+str(len(img))+' chars' if img else 'NO'}")
    print(f"full keys: {list(d.keys())}")
except Exception as e:
    print(f"ERROR: {e}")
'''

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
          timeout=20, allow_agent=False, look_for_keys=False)

sftp = c.open_sftp()
with sftp.open("/tmp/cam_test.py", "w") as f:
    f.write(CAM_TEST)
sftp.close()

_, o, e = c.exec_command(
    "/opt/neurolinux/venv/bin/python3 /tmp/cam_test.py", timeout=40)
print(o.read().decode())
err = e.read().decode()
if err.strip():
    print("STDERR:", err[:300])
c.close()
