"""Fix hidraw3 permissions permanently with udev rule."""
import paramiko, time, sys, json, urllib.request, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

print("=== Current permissions ===")
print(run("ls -la /dev/hidraw3"))
print("Service user:", run("systemctl show neurolinux-agent -p User 2>/dev/null"))

# 1. Write udev rule
print("\n=== Creating udev rule ===")
UDEV_RULE = 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="5750", MODE="0666", GROUP="plugdev", TAG+="uaccess"'

with sftp.open('/tmp/hiwonder.rules', 'w') as f:
    f.write(UDEV_RULE + '\n')

print(run("sudo cp /tmp/hiwonder.rules /etc/udev/rules.d/99-hiwonder-xarm.rules && echo OK"))
print(run("sudo udevadm control --reload-rules && echo reloaded"))
print(run("sudo udevadm trigger --subsystem-match=hidraw && echo triggered"))
time.sleep(2)
print("After udev:", run("ls -la /dev/hidraw3"))

# 2. Also chmod immediately
print(run("sudo chmod 666 /dev/hidraw3 && echo chmod OK"))

# 3. Fix the systemd service to chmod on start
print("\n=== Updating systemd service ===")
svc = run("cat /etc/systemd/system/neurolinux-agent.service 2>/dev/null || echo NOT_FOUND")
print("Service content:", svc[:600])

if "NOT_FOUND" in svc or not svc:
    # Find the service file
    svc_path = run("systemctl show neurolinux-agent -p FragmentPath 2>/dev/null | cut -d= -f2")
    print("Fragment path:", svc_path)
    if svc_path:
        svc = run(f"cat {svc_path}")
        print("Service at", svc_path, ":", svc[:400])

# Write updated service with ExecStartPre
SVC_CONTENT = """[Unit]
Description=NeuroLinux Agent Gateway (OpenClaw-style)
After=network.target neurolinux-camera.service
Wants=neurolinux-camera.service

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
ExecStartPre=/bin/chmod 666 /dev/hidraw3
ExecStartPre=/bin/bash -c 'chmod 666 /dev/hidraw* 2>/dev/null || true'
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=always
RestartSec=5
Environment=PYTHONPATH=/opt/neurolinux
Environment=NIS_URL=http://192.168.1.160:8000
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-agent

[Install]
WantedBy=multi-user.target
"""

with sftp.open('/tmp/neurolinux-agent.service', 'w') as f:
    f.write(SVC_CONTENT)

print(run("sudo cp /tmp/neurolinux-agent.service /etc/systemd/system/neurolinux-agent.service && echo copied"))
print(run("sudo systemctl daemon-reload && echo reloaded"))
print(run("sudo systemctl restart neurolinux-agent && echo restarted"))
time.sleep(8)

status = run("systemctl is-active neurolinux-agent")
print(f"Agent: {status}")

perms = run("ls -la /dev/hidraw3")
print(f"Permissions: {perms}")

# Save udev rule to overlay for future images
overlay_udev = OVERLAY.parent.parent.parent.parent / "image-builder" / "overlay" / "etc" / "udev" / "rules.d"
overlay_udev.mkdir(parents=True, exist_ok=True)
(overlay_udev / "99-hiwonder-xarm.rules").write_text(UDEV_RULE + "\n")
print("Saved udev rule to overlay ✓")

# Test presets
time.sleep(2)
print("\n=== Testing presets ===")
def post(p, b={}):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=d,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

for preset in ['ready', 'reach', 'inspect', 'pick_zone', 'home']:
    d = post(f'/xarm/preset/{preset}', {'speed': 1000})
    sym = "✓" if d.get('ok') else "✗"
    print(f"  {preset}: {sym}  {d.get('angles','') if d.get('ok') else d}")
    time.sleep(1.8)

sftp.close()
ssh.close()
print("\nPermissions fixed!")
