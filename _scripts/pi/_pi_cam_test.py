import paramiko, time, urllib.request, json, base64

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

# Test each video device with python-opencv to find which one gives real frames
test_script = """
import cv2, sys
for idx in [0, 1, 2, 19, 20]:
    cap = cv2.VideoCapture(idx)
    if not cap.isOpened():
        print(f"  /dev/video{idx}: cannot open")
        continue
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    # Flush a few frames
    for _ in range(5):
        cap.read()
    ret, frame = cap.read()
    if ret and frame is not None:
        mean = frame.mean()
        print(f"  /dev/video{idx}: mean={mean:.1f} shape={frame.shape}  {'OK' if mean > 5 else 'BLACK'}")
    else:
        print(f"  /dev/video{idx}: read failed")
    cap.release()
"""
print("Testing video devices:")
print(run(c, f"/opt/neurolinux/venv/bin/python3 -c \"{test_script}\"", t=30))

# Check what CAMERA_INDEX the agent is configured with
print("\nAgent camera config:")
print(run(c, "grep -n CAMERA /opt/neurolinux/neurolinux_agent.py | head -10"))
print(run(c, "grep -n 'VideoCapture\|video_device\|camera_index\|/dev/video' /opt/neurolinux/neurolinux_agent.py | head -10"))

c.close()
