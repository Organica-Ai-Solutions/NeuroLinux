import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=20, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=20):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

c = connect()

# Check agent logs for camera probe failure
print("=== AGENT CAMERA LOGS ===")
print(run(c, "journalctl -u neurolinux-agent --no-pager -n 30 2>/dev/null | grep -i 'cam\\|video\\|probe\\|webcam\\|cv2'"))

# Check if neurolinux user is in video group
print("\n=== VIDEO GROUP ===")
print(run(c, "groups neurolinux"))
print(run(c, "ls -la /dev/video0"))

# Check if opencv can open the camera as the neurolinux user
print("\n=== OPENCV PROBE AS NEUROLINUX ===")
# Use sudo -u to run as neurolinux
probe_result = run(c,
    "sudo -u neurolinux /opt/neurolinux/venv/bin/python3 -c \""
    "import cv2; "
    "cap = cv2.VideoCapture(0, cv2.CAP_V4L2); "
    "print('opened:', cap.isOpened()); "
    "cap.release()"
    "\" 2>&1", t=10)
print(probe_result)

# Check WEBCAM_DEVICE in deployed agent
print("\n=== DEPLOYED WEBCAM_DEVICE ===")
print(run(c, "grep WEBCAM_DEVICE /opt/neurolinux/neurolinux_agent.py | head -3"))

# Add neurolinux user to video group if missing
groups = run(c, "groups neurolinux")
if "video" not in groups:
    print("\n=== ADDING TO VIDEO GROUP ===")
    print(run(c, f"echo {PI_PASS} | sudo -S usermod -aG video neurolinux"))
    print("Added to video group — restart needed")
else:
    print("\nneurolinux already in video group")

# Check if hidraw0 (arm) is accessible
print("\n=== ARM HID PERMISSIONS ===")
print(run(c, "ls -la /dev/hidraw*"))
print(run(c, "groups neurolinux"))

c.close()
