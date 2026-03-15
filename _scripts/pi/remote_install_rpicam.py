"""
Install Pi Foundation's full libcamera stack (with pisp pipeline handler)
by downloading their .deb packages directly from archive.raspberrypi.com
"""
import subprocess, os

PASS = "neurolinux"

def sh(cmd, t=120):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

# Pi Foundation packages for Ubuntu arm64 (bookworm-compatible)
# These are the correct packages for Pi5 + Ubuntu 24.04
BASE = "https://archive.raspberrypi.com/debian/pool/main/libc/libcamera/"
PKGS = [
    "libcamera0.3_0.3.2+rpt20240927-1_arm64.deb",
    "libcamera-ipa_0.3.2+rpt20240927-1_arm64.deb",
    "libcamera-dev_0.3.2+rpt20240927-1_arm64.deb",
]

# Alternative: use rpicam-apps snap (quick and dirty)
print("=== Try snap install rpicam-apps ===")
snap_out = sh("which snap && snap install rpicam-apps 2>&1 | tail -3", t=30)
print(snap_out or "snap not available")

# Check if rpicam-jpeg exists after snap  
print("rpicam-jpeg:", sh("which rpicam-jpeg 2>/dev/null || ls /snap/rpicam-apps/current/usr/bin/rpicam-jpeg 2>/dev/null || echo not_found"))

print()
print("=== Try installing python3-picamera2 via pip with system deps ===")
# Check if system has the pisp pipeline in its libcamera
print(sh("strings /usr/lib/aarch64-linux-gnu/libcamera.so.0.2 2>/dev/null | grep -i pisp | head -5 || echo no_pisp_pipeline"))

print()
print("=== Check if rpi-imx708 dtb overlay is loaded ===")
print(sh("ls /sys/class/video4linux/ 2>/dev/null"))
print(sh("cat /sys/class/video4linux/video0/name 2>/dev/null || echo no_name"))
print(sh("v4l2-ctl --device /dev/video0 --info 2>/dev/null | head -10"))

print()
print("=== Try media-ctl to configure pipeline ===")
print(sh("media-ctl --print-dot 2>/dev/null | head -20 || echo no_media-ctl"))

print()
print("=== Direct attempt: configure CSI + capture with media-ctl + v4l2-ctl ===")
# Get media devices
print(sh("ls /dev/media*"))
print(sh("media-ctl -d /dev/media1 --print-dot 2>/dev/null | head -30"))

print()
# Try OpenCV with explicit backend  
print("=== OpenCV with CAP_V4L2 ===")
import cv2
cap = cv2.VideoCapture("/dev/video0", cv2.CAP_V4L2)
cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc('Y', 'U', 'Y', 'V'))
cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
opened = cap.isOpened()
print(f"opened: {opened}")
if opened:
    import time
    time.sleep(0.5)
    for _ in range(10):
        ret, frame = cap.read()
        if ret and frame is not None and frame.shape[0] > 10:
            import base64, io
            from PIL import Image
            img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=70)
            b64 = base64.b64encode(buf.getvalue()).decode()
            print(f"FRAME OK {frame.shape}: {len(b64)} chars")
            break
    else:
        print("No frames after 10 attempts")
cap.release()
