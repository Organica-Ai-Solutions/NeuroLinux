"""Install ultralytics (YOLOv8n) on Pi venv and download model weights."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=20, allow_agent=False, look_for_keys=False)

def run(cmd, t=300):
    _, o, e = c.exec_command(cmd, timeout=t)
    out = (o.read() + e.read()).decode().strip()
    return out

# Install ultralytics (pulls torch-cpu for aarch64 automatically)
print("[1] Installing ultralytics (YOLOv8)...")
print("    This may take 2-3 minutes (torch CPU wheel for aarch64)...")
out = run(
    "/opt/neurolinux/venv/bin/pip install ultralytics --no-deps 2>&1 | tail -5",
    t=300
)
print(f"  {out[-300:]}")

# Install torch CPU (lightweight, aarch64)
print("\n[2] Installing torch CPU...")
out = run(
    "/opt/neurolinux/venv/bin/pip install torch torchvision --index-url "
    "https://download.pytorch.org/whl/cpu 2>&1 | tail -5",
    t=600
)
print(f"  {out[-300:]}")

# Verify
print("\n[3] Verifying...")
out = run(
    "/opt/neurolinux/venv/bin/python3 -c "
    "\"import ultralytics; print('ultralytics', ultralytics.__version__)\" 2>&1"
)
print(f"  {out}")

# Pre-download yolov8n weights to Pi
print("\n[4] Downloading yolov8n.pt weights...")
out = run(
    "/opt/neurolinux/venv/bin/python3 -c "
    "\"from ultralytics import YOLO; m=YOLO('yolov8n.pt'); print('model loaded, classes:', len(m.names))\" 2>&1",
    t=120
)
print(f"  {out[-400:]}")

# Move weights to standard location
run("mv /root/yolov8n.pt /opt/neurolinux/yolov8n.pt 2>/dev/null; "
    "mv ~/.config/Ultralytics/settings.json /opt/neurolinux/ 2>/dev/null; "
    "find / -name 'yolov8n.pt' 2>/dev/null | head -3")
print("\n[5] Weight location:")
print(run("find /opt /root /home -name 'yolov8n.pt' 2>/dev/null"))

c.close()
print("\nDone.")
