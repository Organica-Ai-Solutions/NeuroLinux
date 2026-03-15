"""
Fix Pi5 camera on Ubuntu 24.04.
Strategy: download the Pi Foundation's full libcamera stack as individual debs
and force-install with --ignore-depends to bypass Ubuntu's version lock.
Then test camera capture.
"""
import paramiko

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

REMOTE = """
import subprocess, os, base64

PASS = "neurolinux"

def sh(cmd, t=120):
    r = subprocess.run(["bash","-c",cmd], capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

BASE = "https://archive.raspberrypi.com/debian/pool/main/libc/libcamera"

# Download all Pi Foundation libcamera debs needed for pisp pipeline
DEBS = {
    "lc_base.deb":  f"{BASE}/libcamera0.3_0.3.2+rpt20240927-1_arm64.deb",
    "lc_ipa.deb":   f"{BASE}/libcamera-ipa_0.3.2+rpt20240927-1_arm64.deb",
}

print("=== Downloading Pi Foundation libcamera 0.3.2 debs ===")
for fname, url in DEBS.items():
    dest = f"/tmp/{fname}"
    sh(f"wget -q --timeout=30 -O '{dest}' '{url}' 2>&1")
    sz = os.path.getsize(dest) if os.path.exists(dest) else 0
    print(f"  {fname}: {sz} bytes")

# Check what's missing as dependencies
print()
print("=== Dependency check ===")
print(sh("dpkg -I /tmp/lc_base.deb | grep Depends"))

# Force install bypassing dependency version checks
print()
print("=== Force installing libcamera 0.3.2 ===")
# Use --ignore-depends to bypass Ubuntu's libcamera0.2 conflict
out = sh(f"echo '{PASS}' | sudo -S dpkg -i --force-all /tmp/lc_base.deb 2>&1 | tail -5")
print(f"libcamera0.3: {out}")
out2 = sh(f"echo '{PASS}' | sudo -S dpkg -i --force-all /tmp/lc_ipa.deb 2>&1 | tail -5")
print(f"libcamera-ipa: {out2}")

# ldconfig to pick up new .so
sh(f"echo '{PASS}' | sudo -S ldconfig 2>/dev/null")

# Check new version
print()
print("=== Installed libcamera ===")
print(sh("dpkg -l 'libcamera*' 2>/dev/null | grep ^ii"))
print(sh("ls /usr/lib/aarch64-linux-gnu/libcamera/ | grep pisp"))

# Test picamera2 with new libcamera
print()
print("=== picamera2 camera detection ===")
result = sh("/opt/neurolinux/venv/bin/python3 -c \\"
            "from picamera2 import Picamera2; "
            "import logging; logging.disable(logging.CRITICAL); "
            "info = Picamera2.global_camera_info(); "
            "print('cameras:', info)\\" 2>&1 | tail -3")
print(result)

# If cameras found, capture a real frame
if "imx" in result.lower() or "'id'" in result or "Model" in result:
    print()
    print("=== Capturing real frame ===")
    cap_result = sh("/opt/neurolinux/venv/bin/python3 -c \\"
                    "from picamera2 import Picamera2; "
                    "import base64, io, time, logging; "
                    "logging.disable(logging.CRITICAL); "
                    "cam = Picamera2(); "
                    "cam.configure(cam.create_still_configuration(main={'size':(640,480)})); "
                    "cam.start(); time.sleep(1.5); "
                    "arr = cam.capture_array(); cam.stop(); "
                    "from PIL import Image; "
                    "img = Image.fromarray(arr); "
                    "buf = io.BytesIO(); img.save(buf, format='JPEG', quality=70); "
                    "b64 = base64.b64encode(buf.getvalue()).decode(); "
                    "print(f'FRAME OK: {len(b64)} chars')\\" 2>&1 | tail -3")
    print(cap_result)
else:
    print("Still no cameras detected after libcamera upgrade")
    # Check what's in the log
    print(sh("/opt/neurolinux/venv/bin/python3 -c \\"
             "from picamera2 import Picamera2; "
             "info = Picamera2.global_camera_info(); print(info)\\" 2>&1 | grep -iE 'camera|pisp|error|warn' | head -10"))
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
          timeout=20, allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()
with sftp.open("/tmp/fix_camera_final.py", "w") as f:
    f.write(REMOTE)
sftp.close()
_, o, e = c.exec_command(
    "/opt/neurolinux/venv/bin/python3 /tmp/fix_camera_final.py", timeout=180)
print(o.read().decode())
err = e.read().decode()
if err.strip():
    print("STDERR:", err[:200])
c.close()
