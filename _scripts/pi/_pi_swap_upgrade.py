import paramiko, time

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
    return (o.read() + e.read()).decode().strip()

c = connect()

# Upgrade swap 1GB -> 2GB
print("Upgrading swap 1GB -> 2GB...")
print(run(c, f"echo {PI_PASS} | sudo -S swapoff /swapfile 2>/dev/null; true"))
print(run(c, f"echo {PI_PASS} | sudo -S fallocate -l 2G /swapfile", t=30))
print(run(c, f"echo {PI_PASS} | sudo -S chmod 600 /swapfile"))
print(run(c, f"echo {PI_PASS} | sudo -S mkswap /swapfile", t=20))
print(run(c, f"echo {PI_PASS} | sudo -S swapon /swapfile"))
print(run(c, "free -h"))
print(run(c, "swapon --show"))

# Write Chromium lean desktop shortcut via sftp
shortcut = (
    "[Desktop Entry]\n"
    "Name=Chromium (Lean)\n"
    "Exec=chromium-browser --disable-gpu --disable-extensions "
    "--memory-pressure-off --no-sandbox %U\n"
    "Type=Application\n"
    "Icon=chromium-browser\n"
    "Terminal=false\n"
)
sftp = c.open_sftp()
with sftp.open("/home/neurolinux/Desktop/chromium-lean.desktop", "w") as f:
    f.write(shortcut)
sftp.close()
print(run(c, "chmod +x /home/neurolinux/Desktop/chromium-lean.desktop"))
print("Chromium lean shortcut created on Pi desktop")

# Set swappiness permanently
print(run(c, f"echo {PI_PASS} | sudo -S sysctl vm.swappiness=20"))

c.close()
print("\nDone - Pi now has 2GB swap. Chromium lean shortcut on desktop.")
