"""
Test v4l2-ctl raw capture on Pi CSI camera (/dev/video0).
Falls back through multiple video devices and capture methods.
"""
import subprocess, os, base64, struct

def sh(cmd, t=15):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

def sh_bytes(cmd, t=15):
    r = subprocess.run(cmd, shell=True, capture_output=True, timeout=t)
    return r.stdout, r.returncode

print("=== v4l2-ctl formats on /dev/video0 ===")
print(sh("v4l2-ctl -d /dev/video0 --list-formats-ext 2>&1 | head -30"))

print()
print("=== fswebcam test ===")
print(sh("which fswebcam || echo not_installed"))
print(sh("fswebcam --version 2>&1 | head -2"))

print()
print("=== ffmpeg test (grab 1 frame) ===")
print(sh("which ffmpeg || echo not_installed"))
if sh("which ffmpeg") != "not_installed":
    out = sh("ffmpeg -f v4l2 -i /dev/video0 -frames:v 1 -f image2 /tmp/cam_test.jpg -y 2>&1 | tail -5")
    print(out)
    if os.path.exists("/tmp/cam_test.jpg") and os.path.getsize("/tmp/cam_test.jpg") > 1000:
        b64 = base64.b64encode(open("/tmp/cam_test.jpg", "rb").read()).decode()
        print(f"FFMPEG FRAME OK: {len(b64)} chars")

print()
print("=== v4l2-ctl raw capture ===")
# Try to grab a raw frame from video0 using v4l2-ctl
out = sh("v4l2-ctl -d /dev/video0 --stream-mmap --stream-count=1 --stream-to=/tmp/raw_frame.bin 2>&1")
print(out)
raw_size = os.path.getsize("/tmp/raw_frame.bin") if os.path.exists("/tmp/raw_frame.bin") else 0
print(f"raw frame: {raw_size} bytes")

print()
print("=== Install ffmpeg if missing ===")
if sh("which ffmpeg") == "":
    print("Installing ffmpeg...")
    print(sh("echo neurolinux | sudo -S apt-get install -y ffmpeg 2>&1 | tail -4", t=60))
    # Retry
    out2 = sh("ffmpeg -f v4l2 -input_format mjpeg -i /dev/video0 -frames:v 1 /tmp/cam_ffmpeg.jpg -y 2>&1 | tail -5")
    print(out2)
    if os.path.exists("/tmp/cam_ffmpeg.jpg") and os.path.getsize("/tmp/cam_ffmpeg.jpg") > 1000:
        b64 = base64.b64encode(open("/tmp/cam_ffmpeg.jpg", "rb").read()).decode()
        print(f"FFMPEG OK: {len(b64)} chars")

print()
print("=== Try all video devices with cv2 (including video2-video7) ===")
import cv2
for dev in ["/dev/video0","/dev/video2","/dev/video3","/dev/video4","/dev/video5"]:
    if not os.path.exists(dev):
        continue
    idx = int(dev.replace("/dev/video",""))
    cap = cv2.VideoCapture(idx)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    if not cap.isOpened():
        print(f"  {dev}: cannot open")
        cap.release()
        continue
    # Grab a few frames to let camera init
    for _ in range(5):
        cap.grab()
    ret, frame = cap.retrieve()
    if not ret:
        ret, frame = cap.read()
    cap.release()
    if ret and frame is not None and frame.shape[0] > 10:
        import io
        from PIL import Image
        img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=70)
        b64 = base64.b64encode(buf.getvalue()).decode()
        print(f"  {dev}: FRAME OK {frame.shape} → {len(b64)} chars JPEG")
    else:
        print(f"  {dev}: ret={ret}")
