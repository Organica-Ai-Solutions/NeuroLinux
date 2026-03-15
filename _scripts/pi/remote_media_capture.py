"""
Configure Pi5 CSI pipeline via media-ctl and capture a frame.
Pi5 uses rp1-cfe + pisp-be pipeline, needs media controller setup.
"""
import subprocess, os, base64

PASS = "neurolinux"

def sh(cmd, t=30):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

print("=== media1 topology (rp1-cfe / CSI) ===")
topo = sh("media-ctl -d /dev/media1 --print-dot 2>/dev/null")
print(topo[:2000])

print()
print("=== media1 entities ===")
print(sh("media-ctl -d /dev/media1 --print-topology 2>/dev/null | head -60"))

print()
print("=== imx708 subdevice check ===")
print(sh("v4l2-ctl --list-subdevs 2>/dev/null || find /sys -name 'imx708*' 2>/dev/null | head -5"))

print()
# Try to set up links and capture
# For Pi5 rp1-cfe: imx708 -> csi -> fe -> video0
print("=== media-ctl link setup ===")
# First find entity names
entities = sh("media-ctl -d /dev/media1 --print-topology 2>/dev/null | grep 'entity\\|imx\\|csi\\|cfe' | head -20")
print(entities)

print()
# Try to enable the link from sensor to csi2_ch0
link_out = sh("media-ctl -d /dev/media1 -l \"'imx708 4-001a':0 -> 'rp1-cfe-csi2_ch0':0 [1]\" 2>&1")
print("link setup:", link_out)

# Set format on sensor
fmt_out = sh("media-ctl -d /dev/media1 --set-v4l2 \"'imx708 4-001a':0 [fmt:SBGGR10_1X10/1920x1080]\" 2>&1")
print("fmt setup:", fmt_out)

# Set format on csi output
fmt_out2 = sh("v4l2-ctl -d /dev/video0 --set-fmt-video=width=640,height=480,pixelformat=RG10 2>&1")
print("video0 fmt:", fmt_out2)

# Capture
cap_out = sh("v4l2-ctl -d /dev/video0 --stream-mmap --stream-count=1 --stream-to=/tmp/csi_frame.bin 2>&1")
print("capture:", cap_out)
size = os.path.getsize("/tmp/csi_frame.bin") if os.path.exists("/tmp/csi_frame.bin") else 0
print(f"frame size: {size} bytes")

print()
print("=== Install rpicam-apps via snap (with sudo) ===")
snap_out = sh(f"echo '{PASS}' | sudo -S snap install rpicam-apps 2>&1 | tail -3", t=60)
print(snap_out)
rpicam = sh("which rpicam-jpeg 2>/dev/null || ls /snap/bin/rpicam-jpeg 2>/dev/null || echo not_found")
print("rpicam-jpeg:", rpicam)

if "not_found" not in rpicam:
    out = sh(f"{rpicam} -o /tmp/rpicam_test.jpg --width 640 --height 480 --timeout 2000 2>&1")
    print("rpicam capture:", out)
    sz2 = os.path.getsize("/tmp/rpicam_test.jpg") if os.path.exists("/tmp/rpicam_test.jpg") else 0
    if sz2 > 1000:
        b64 = base64.b64encode(open("/tmp/rpicam_test.jpg","rb").read()).decode()
        print(f"RPICAM FRAME OK: {len(b64)} chars")
