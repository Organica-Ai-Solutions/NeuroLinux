import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# Get the actual crash reason - run it with full output
print("=== camera pipeline crash output ===")
out = sh("cd /opt/neurolinux && timeout 5 /opt/neurolinux/venv/bin/python3 camera_cosmos_pipeline.py 2>&1", t=10)
print(out[:2000])

# Check if picamera2 is available
print("\n=== picamera2 availability ===")
print(sh("/opt/neurolinux/venv/bin/python3 -c 'import picamera2; print(\"OK\")' 2>&1"))
print(sh("/opt/neurolinux/venv/bin/python3 -c 'from picamera2 import Picamera2; c=Picamera2(); print(c.camera_properties)' 2>&1 | head -5"))

# Check if camera device exists
print("\n=== camera devices ===")
print(sh("ls -la /dev/video* 2>/dev/null || echo 'no video devices'"))
print(sh("v4l2-ctl --list-devices 2>/dev/null | head -10 || echo 'v4l2-ctl not available'"))

# Check the camera_cosmos_pipeline.py startup section
print("\n=== pipeline startup code ===")
print(sh("sed -n '130,200p' /opt/neurolinux/camera_cosmos_pipeline.py"))

ssh.close()
