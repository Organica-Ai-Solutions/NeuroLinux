"""
Pi fix after reboot:
1. Add 2GB swapfile (prevents OOM when browser + agent both running)
2. Configure Chromium with --disable-gpu flags
3. Free apt/pip cache
4. Report memory/disk status
"""
import paramiko, time, json

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=20, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=60):
    _, o, e = c.exec_command(cmd, timeout=t)
    out = (o.read() + e.read()).decode().strip()
    return out

# Wait for Pi to come back up
print("Waiting for Pi to come back up...")
for i in range(30):
    try:
        c = connect()
        print(f"Pi is up after {(i+1)*5}s")
        break
    except:
        print(f"  {(i+1)*5}s...")
        time.sleep(5)
else:
    print("Pi still down after 150s — give it more time"); exit(1)

# 1. Check current state
print("\n=== CURRENT STATE ===")
print(run(c, "free -h"))
print(run(c, "df -h /"))
print(run(c, "swapon --show"))

# 2. Add 2GB swapfile if not already present
print("\n=== ADDING SWAP ===")
swap_check = run(c, "test -f /swapfile && echo EXISTS || echo MISSING")
if "MISSING" in swap_check:
    print("Creating 2GB swapfile...")
    print(run(c, f"echo {PI_PASS} | sudo -S fallocate -l 2G /swapfile", t=30))
    print(run(c, f"echo {PI_PASS} | sudo -S chmod 600 /swapfile"))
    print(run(c, f"echo {PI_PASS} | sudo -S mkswap /swapfile", t=20))
    print(run(c, f"echo {PI_PASS} | sudo -S swapon /swapfile"))
    # Make permanent across reboots
    fstab = run(c, "grep swapfile /etc/fstab")
    if "swapfile" not in fstab:
        print(run(c, f"echo {PI_PASS} | sudo -S sh -c 'echo /swapfile none swap sw 0 0 >> /etc/fstab'"))
    print("Swap created ✅")
else:
    print("Swapfile already exists ✅")
    print(run(c, f"echo {PI_PASS} | sudo -S swapon /swapfile 2>/dev/null || true"))

# 3. Set swappiness lower (use RAM first)
print(run(c, f"echo {PI_PASS} | sudo -S sysctl vm.swappiness=20"))
print(run(c, f"echo {PI_PASS} | sudo -S sh -c 'echo vm.swappiness=20 >> /etc/sysctl.conf' 2>/dev/null || true"))

# 4. Configure Chromium with lean flags
print("\n=== CONFIGURING CHROMIUM ===")
chromium_flags = (
    "--disable-gpu "
    "--disable-software-rasterizer "
    "--disable-extensions "
    "--disable-background-networking "
    "--memory-pressure-off "
    "--max-old-space-size=256 "
    "--no-sandbox"
)
# Write chromium flags file
flags_cmd = f"echo {PI_PASS} | sudo -S sh -c 'echo \"{chromium_flags}\" > /etc/chromium-browser/customizations/00-flags'"
print(run(c, f"echo {PI_PASS} | sudo -S mkdir -p /etc/chromium-browser/customizations"))
print(run(c, flags_cmd))

# Also write a lean launch script
launch_script = f"""#!/bin/bash
chromium-browser {chromium_flags} "$@"
"""
print(run(c, f"cat > /tmp/chromium-lean.sh << 'EOF'\n{launch_script}\nEOF"))
print(run(c, "chmod +x /tmp/chromium-lean.sh"))

# 5. Free apt/pip cache
print("\n=== FREEING CACHE ===")
print(run(c, f"echo {PI_PASS} | sudo -S apt-get clean", t=30))
print(run(c, f"echo {PI_PASS} | sudo -S sh -c 'journalctl --vacuum-size=50M 2>/dev/null || true'", t=20))
print(run(c, "/opt/neurolinux/venv/bin/pip cache purge 2>/dev/null || true"))
print(run(c, f"echo {PI_PASS} | sudo -S sync && echo {PI_PASS} | sudo -S sh -c 'echo 3 > /proc/sys/vm/drop_caches'"))

# 6. Final state
print("\n=== FINAL STATE ===")
print(run(c, "free -h"))
print(run(c, "swapon --show"))
print(run(c, "df -h /"))

c.close()
print("\n✅ Pi fixed. Safe to open Chromium now.")
print("   OR just use your PC browser: http://192.168.1.163:8085/docs")
