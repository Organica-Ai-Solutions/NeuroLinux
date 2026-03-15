import paramiko, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)

def run(cmd, wait=True):
    _, out, err = ssh.exec_command(cmd)
    if wait:
        o = out.read().decode().strip()
        e = err.read().decode().strip()
        return (o + ('\n' + e if e else '')).strip()
    return None

print("=" * 60)
print("NEUROLINUX FIX SCRIPT")
print("=" * 60)

# ── 1. Camera service: check what's actually failing ──
print("\n── CAMERA SERVICE DEBUG ──")
print(run('systemctl status neurolinux-camera 2>&1 | tail -20'))
print("journalctl:", run('journalctl -u neurolinux-camera -n 10 --no-pager 2>/dev/null'))
print("cat unit:", run('cat /etc/systemd/system/neurolinux-camera.service'))
print("port check:", run('ss -tlnp | grep 8009 || echo not listening'))
print("camera script:", run('ls -la /opt/neurolinux/*.py | grep -i cam'))

# ── 2. Install missing Python packages ──
print("\n── INSTALLING MISSING PYTHON PACKAGES ──")
pkgs = ['redis', 'python-can', 'pyserial']
for pkg in pkgs:
    print(f"  installing {pkg}...")
    r = run(f'/opt/neurolinux/venv/bin/pip install {pkg} -q 2>&1 | tail -2')
    print(f"  {r}")

# ── 3. Install can-utils ──
print("\n── INSTALLING CAN-UTILS ──")
print(run('sudo apt-get install -y can-utils 2>&1 | tail -3'))

# ── 4. Check xarm_hid driver ──
print("\n── XARM HID DRIVER ──")
print("drivers dir:", run('ls /opt/neurolinux/drivers/ 2>/dev/null || echo empty'))
print("xarm_hid.py:", run('find /opt/neurolinux -name "xarm_hid*" 2>/dev/null || echo not found'))
print("hiwonder:   ", run('find /opt/neurolinux -name "hiwonder*" 2>/dev/null || echo not found'))
print("sys path:   ", run('/opt/neurolinux/venv/bin/python3 -c "import sys; print(sys.path)"'))

# ── 5. Check NIS env var ──
print("\n── NIS ENV ──")
print(run('systemctl show neurolinux-agent --property=Environment'))
print(run('grep -r NIS /etc/neurolinux/ 2>/dev/null || echo not in config'))

# ── 6. Check what neurolinux-camera actually runs ──
print("\n── CAMERA SERVICE SCRIPT ──")
print(run('systemctl cat neurolinux-camera 2>/dev/null | grep ExecStart'))
print(run('cat /opt/neurolinux/neurolinux_camera.py 2>/dev/null | head -30 || echo not found'))

ssh.close()
print("\nDone.")
