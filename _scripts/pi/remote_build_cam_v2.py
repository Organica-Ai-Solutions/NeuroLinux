"""
Runs ON the Pi.
Fix deps, install meson/ninja, build _libcamera for Python 3.12.
"""
import subprocess, os

PASS = "neurolinux"

def sh(cmd, t=300):
    r = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

# Fix broken packages first
print("=== Fix broken deps ===")
print(sh(f"echo '{PASS}' | sudo -S apt-get install -f -y 2>&1 | tail -5"))

# Install meson via pip (avoids apt dep hell)
print()
print("=== Install meson + ninja via pip ===")
print(sh("/opt/neurolinux/venv/bin/pip install meson ninja 2>&1 | tail -3"))
MESON = "/opt/neurolinux/venv/bin/meson"
NINJA = "/opt/neurolinux/venv/bin/ninja"
print(f"  meson: {sh(f'{MESON} --version 2>/dev/null')}")
print(f"  ninja: {sh(f'{NINJA} --version 2>/dev/null')}")

# Install pybind11 via pip
print()
print("=== Install pybind11 ===")
print(sh("/opt/neurolinux/venv/bin/pip install pybind11 2>&1 | tail -3"))
PYBIND = sh("/opt/neurolinux/venv/bin/python3 -c \"import pybind11; print(pybind11.get_include())\" 2>/dev/null")
print(f"  pybind11 include: {PYBIND}")

# Check libcamera-dev headers
print()
print("=== libcamera headers ===")
print(sh("ls /usr/include/libcamera/ 2>/dev/null | head -5"))

# Build just the Python bindings
build_dir = "/tmp/lc_build"
src_dir = sh(f"ls {build_dir}/ 2>/dev/null | head -1")
full_src = f"{build_dir}/{src_dir}"

if not src_dir or not os.path.exists(full_src):
    print("Source not found — re-extracting...")
    if os.path.exists("/tmp/lc_src.tar.gz") and os.path.getsize("/tmp/lc_src.tar.gz") > 100000:
        sh(f"rm -rf {build_dir}; mkdir -p {build_dir}; tar -xzf /tmp/lc_src.tar.gz -C {build_dir}")
        src_dir = sh(f"ls {build_dir}/ | head -1")
        full_src = f"{build_dir}/{src_dir}"
    else:
        print("Source tarball missing — downloading...")
        sh("wget -q --timeout=60 -O /tmp/lc_src.tar.gz 'https://github.com/raspberrypi/libcamera/archive/refs/tags/v0.3.2+rpt20240927.tar.gz'")
        sh(f"rm -rf {build_dir}; mkdir -p {build_dir}; tar -xzf /tmp/lc_src.tar.gz -C {build_dir}")
        src_dir = sh(f"ls {build_dir}/ | head -1")
        full_src = f"{build_dir}/{src_dir}"

print(f"  source: {full_src}")

# Configure with meson
print()
print("=== meson configure ===")
PYTHON = "/opt/neurolinux/venv/bin/python3"
build_subdir = f"{full_src}/build_py"
sh(f"rm -rf '{build_subdir}'")

meson_cmd = (
    f"cd '{full_src}' && "
    f"PATH=/opt/neurolinux/venv/bin:$PATH "
    f"PKG_CONFIG_PATH=/usr/lib/aarch64-linux-gnu/pkgconfig:/usr/lib/pkgconfig "
    f"PYBIND11_HOME={PYBIND}/.. "
    f"{MESON} setup '{build_subdir}' "
    f"--prefix=/tmp/lc_install "
    f"-Dpycamera=enabled "
    f"-Dpipelines=rpi/pisp "
    f"-Dipas=rpi/pisp "
    f"-Dtest=false "
    f"-Dcam=disabled "
    f"-Dqcam=disabled "
    f"-Ddocumentation=disabled "
    f"-Dlc-compliance=disabled "
    f"2>&1 | tail -20"
)
meson_out = sh(meson_cmd, t=120)
print(meson_out[:800])

# Build just the Python module target
print()
print("=== ninja build ===")
build_out = sh(
    f"cd '{full_src}' && "
    f"PATH=/opt/neurolinux/venv/bin:$PATH "
    f"{NINJA} -C '{build_subdir}' src/py/libcamera/_libcamera 2>&1 | tail -15",
    t=300
)
print(build_out[:600])

# Find the .so
so = sh(f"find '{build_subdir}' -name '_libcamera*.so' 2>/dev/null | head -1")
print(f"\nbuilt .so: {so}")

if so and os.path.exists(so):
    # Install into venv's libcamera package
    venv_site = sh("find /opt/neurolinux/venv -type d -name 'libcamera' 2>/dev/null | head -1")
    dst = f"{venv_site}/{os.path.basename(so)}"
    sh(f"cp -f '{so}' '{dst}'")
    print(f"Installed: {dst}")
    print(f"ldd: {sh(f'ldd {dst!r} | grep camera')}")

    # Test
    print()
    print("=== Camera test ===")
    import sys
    for mod in list(sys.modules.keys()):
        if "camera" in mod.lower() or "picamera" in mod.lower():
            del sys.modules[mod]
    from picamera2 import Picamera2
    import logging; logging.disable(logging.CRITICAL)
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
        print("Saved: /tmp/live_frame.jpg")
else:
    print("Build failed — checking errors above")
    # Try alternative: just copy system python3-libcamera and patch ABI
    sys_so = sh("find /usr/lib/python3 -name '_libcamera*.cpython-3*.so' 2>/dev/null")
    print(f"System SOs: {sys_so}")
