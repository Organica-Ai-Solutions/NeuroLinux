"""
Runs ON the Pi.
Build the _libcamera Python extension against libcamera 0.3.2 for Python 3.12.
Strategy: use pip install git+https://git.libcamera.org/libcamera/libcamera.git
OR extract the python bindings from the Pi Foundation source deb and build them.
"""
import subprocess, os

PASS = "neurolinux"

def sh(cmd, t=300):
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

# Check what build tools we have
print("=== Build tools ===")
print(sh("which meson ninja python3-dev 2>/dev/null; dpkg -l python3.12-dev meson ninja-build 2>/dev/null | grep '^ii' | awk '{print $2, $3}'"))

# Install build deps
print()
print("=== Installing build deps ===")
deps = "python3.12-dev python3-pybind11 meson ninja-build libgnutls28-dev libudev-dev pkg-config"
print(sh(f"echo '{PASS}' | sudo -S apt-get install -y {deps} 2>&1 | tail -5"))

# Check libcamera 0.3 dev headers
print()
print("=== libcamera 0.3 headers ===")
print(sh("ls /usr/include/libcamera/ 2>/dev/null | head -5 || echo 'no headers'"))
print(sh("dpkg -l 'libcamera-dev' 2>/dev/null | grep '^ii' | awk '{print $2, $3}'"))

# Install libcamera-dev 0.3
print()
print("=== Install libcamera-dev 0.3 ===")
BASE = "https://archive.raspberrypi.com/debian/pool/main/libc/libcamera"
sh(f"wget -q --timeout=30 -O /tmp/lcdev.deb '{BASE}/libcamera-dev_0.3.2+rpt20240927-1_arm64.deb'")
sz = os.path.getsize("/tmp/lcdev.deb") if os.path.exists("/tmp/lcdev.deb") else 0
print(f"  libcamera-dev.deb: {sz} bytes")
if sz > 10000:
    print(sh(f"echo '{PASS}' | sudo -S dpkg -i --force-all /tmp/lcdev.deb 2>&1 | tail -3"))

# Check headers now
print(sh("ls /usr/include/libcamera/ 2>/dev/null | head -5"))

# Now build just the Python bindings from libcamera source
print()
print("=== Build _libcamera Python extension ===")
# Get libcamera 0.3.2 source
build_dir = "/tmp/lc_build"
sh(f"rm -rf {build_dir}; mkdir -p {build_dir}")

# Download source tarball
src_url = "https://github.com/raspberrypi/libcamera/archive/refs/tags/v0.3.2+rpt20240927.tar.gz"
print(f"Downloading source...")
dl = sh(f"wget -q --timeout=60 -O /tmp/lc_src.tar.gz '{src_url}' 2>&1")
sz2 = os.path.getsize("/tmp/lc_src.tar.gz") if os.path.exists("/tmp/lc_src.tar.gz") else 0
print(f"  source: {sz2} bytes")

if sz2 > 100000:
    sh(f"tar -xzf /tmp/lc_src.tar.gz -C {build_dir} 2>&1")
    src_dirs = sh(f"ls {build_dir}/")
    print(f"  extracted: {src_dirs}")
    src_dir = sh(f"ls {build_dir}/ | head -1")
    full_src = f"{build_dir}/{src_dir}"

    # Configure meson build — only Python bindings
    print("Configuring meson (Python bindings only)...")
    meson_out = sh(
        f"cd {full_src} && "
        f"PYTHON=/opt/neurolinux/venv/bin/python3 "
        f"meson setup build_py "
        f"--prefix=/opt/neurolinux/venv "
        f"-Dpycamera=enabled "
        f"-Dpipelines=rpi/pisp "
        f"-Dipas=rpi/pisp "
        f"-Dtest=false "
        f"-Dcam=disabled "
        f"-Dqcam=disabled "
        f"2>&1 | tail -20"
    )
    print(meson_out[:500])

    # Build
    print("Building...")
    build_out = sh(f"cd {full_src} && ninja -C build_py src/py/libcamera 2>&1 | tail -10")
    print(build_out[:300])

    # Find and install the .so
    so = sh(f"find {full_src}/build_py -name '_libcamera*.so' 2>/dev/null")
    print(f"  built .so: {so}")
    if so:
        venv_site = sh("find /opt/neurolinux/venv -type d -name 'libcamera' 2>/dev/null | head -1")
        dst = f"{venv_site}/{os.path.basename(so)}"
        sh(f"cp '{so}' '{dst}' 2>/dev/null || echo 'copy failed'")
        print(f"  installed to: {dst}")
        # ldd check
        print(sh(f"ldd '{dst}' | grep camera"))
else:
    print("Source download failed")
    print("Trying pip install of picamera2 with --no-deps to get fresh bindings...")
    print(sh("/opt/neurolinux/venv/bin/pip install --upgrade --force-reinstall picamera2 2>&1 | tail -5"))

# Final test
print()
print("=== Final camera test ===")
import sys
for mod in list(sys.modules.keys()):
    if "camera" in mod.lower() or "picamera" in mod.lower():
        del sys.modules[mod]

from picamera2 import Picamera2
import logging
logging.disable(logging.CRITICAL)
info = Picamera2.global_camera_info()
print(f"cameras: {info}")
if info:
    import io, time, base64
    from PIL import Image
    cam = Picamera2()
    cam.configure(cam.create_still_configuration(main={"size": (640, 480)}))
    cam.start(); time.sleep(2)
    arr = cam.capture_array(); cam.stop()
    img = Image.fromarray(arr)
    buf = io.BytesIO(); img.save(buf, format="JPEG", quality=70)
    b64 = base64.b64encode(buf.getvalue()).decode()
    print(f"REAL FRAME: {len(b64)} chars")
    open("/tmp/live_frame.jpg", "wb").write(buf.getvalue())
