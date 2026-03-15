#!/usr/bin/env python3
"""Find correct venv, install fastapi, fix services, start everything."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)
print(f"Connected to {HOST}")

def run(cmd, timeout=180):
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return out + ("\n" + err if err else "")

def sudo(cmd, timeout=180):
    stdin, stdout, stderr = c.exec_command("sudo -S bash -c " + repr(cmd), timeout=timeout)
    stdin.write(PASS + "\n"); stdin.flush()
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()

def write_file_sudo(remote_path, content):
    stdin, stdout, stderr = c.exec_command(f"sudo -S tee {remote_path}", timeout=30)
    stdin.write(PASS + "\n")
    stdin.write(content)
    stdin.channel.shutdown_write()
    stdout.read(); stderr.read()

# ── Find the real Python / venv ───────────────────────────────────────────────
print("\n[1] Finding Python and venv...")
print("  python3:", run("which python3"))
print("  python3 version:", run("python3 --version"))
print("  venv exists:", run("ls /opt/neurolinux/venv/bin/ 2>/dev/null | head -5 || echo MISSING"))
print("  system site-packages:", run("python3 -c 'import site; print(site.getsitepackages())'"))

# Check if fastapi is in system packages
print("  fastapi in system:", run("python3 -c 'import fastapi; print(fastapi.__version__)' 2>&1"))

# ── Create fresh venv if needed ───────────────────────────────────────────────
print("\n[2] Creating/fixing venv...")
venv_ok = run("test -f /opt/neurolinux/venv/bin/python3 && echo yes || echo no")
if "no" in venv_ok:
    print("  Creating venv...")
    out = run("python3 -m venv /opt/neurolinux/venv --system-site-packages 2>&1")
    print(f"  {out}")
else:
    print("  venv exists")

# ── Install fastapi into venv ─────────────────────────────────────────────────
print("\n[3] Installing fastapi + deps into venv...")
pkgs = "fastapi uvicorn[standard] pydantic httpx python-dotenv websockets aiofiles pillow pyserial"
out = run(f"/opt/neurolinux/venv/bin/pip install --quiet {pkgs} 2>&1 | tail -10", timeout=300)
print(f"  {out}")

# Verify
check = run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(\"fastapi OK:\", fastapi.__version__)' 2>&1")
print(f"  {check}")

# ── Get the actual venv python path ──────────────────────────────────────────
venv_python = run("readlink -f /opt/neurolinux/venv/bin/python3")
print(f"  venv python: {venv_python}")

# ── Write service files with correct venv path ───────────────────────────────
print("\n[4] Writing service files...")
VENV = "/opt/neurolinux/venv"

write_file_sudo("/etc/systemd/system/neurolinux-agent.service", f"""[Unit]
Description=NeuroLinux Agent (xArm + Chat, port 8085)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
ExecStart={VENV}/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")
print("  neurolinux-agent.service")

write_file_sudo("/etc/systemd/system/nis-protocol.service", f"""[Unit]
Description=NIS Protocol v4.0 Pi (port 8000)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/nis-protocol
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/nis-protocol
EnvironmentFile=-/opt/nis-protocol/.env
EnvironmentFile=-/opt/neurolinux/.env
ExecStart={VENV}/bin/python3 /opt/nis-protocol/main_pi.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")
print("  nis-protocol.service")

write_file_sudo("/etc/systemd/system/neurostore.service", f"""[Unit]
Description=NeuroStore Package Manager (port 8006)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
Environment=NEUROSTORE_SERVICE_PORT=8006
EnvironmentFile=-/opt/neurolinux/.env
ExecStart={VENV}/bin/python3 /opt/neurolinux/neurostore_service.py
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
""")
print("  neurostore.service")

# ── Fix ownership ─────────────────────────────────────────────────────────────
print("\n[5] Fixing ownership...")
sudo("chown -R neurolinux:neurolinux /opt/neurolinux /opt/nis-protocol")

# ── Reload + restart ──────────────────────────────────────────────────────────
print("\n[6] Reloading + starting services...")
sudo("systemctl daemon-reload")
time.sleep(2)
sudo("systemctl stop neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
time.sleep(2)
sudo("systemctl start neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
print("  Waiting 15s...")
time.sleep(15)

# ── Status ────────────────────────────────────────────────────────────────────
print("\n[7] Service status:")
all_ok = True
for svc in ["neurolinux-agent", "nis-protocol", "neurostore"]:
    status = run(f"systemctl is-active {svc}")
    sym = "OK  " if status == "active" else "FAIL"
    print(f"  {sym} {svc}: {status}")
    if status != "active":
        all_ok = False
        logs = run(f"journalctl -u {svc} -n 6 --no-pager 2>/dev/null")
        for line in logs.split("\n")[-6:]:
            if line.strip():
                print(f"       {line}")

# ── Health checks via python (no curl) ───────────────────────────────────────
print("\n[8] Health checks:")
health_script = """
import urllib.request, json
for label, url in [('Agent :8085','http://localhost:8085/health'),('NIS :8000','http://localhost:8000/health'),('NeuroStore :8006','http://localhost:8006/health')]:
    try:
        r = urllib.request.urlopen(url, timeout=5)
        print(label + ': ' + r.read().decode()[:100])
    except Exception as e:
        print(label + ': ' + str(e))
"""
out = run(f"python3 -c {repr(health_script)}", timeout=30)
print(f"  {out}")

# ── xArm test ────────────────────────────────────────────────────────────────
print("\n[9] xArm HOME test:")
xarm_script = """
import urllib.request, json
try:
    req = urllib.request.Request('http://localhost:8085/arm/home', method='POST', headers={'Content-Type':'application/json'}, data=b'{}')
    r = urllib.request.urlopen(req, timeout=5)
    print(r.read().decode())
except Exception as e:
    print('xArm error:', e)
"""
out = run(f"python3 -c {repr(xarm_script)}", timeout=15)
print(f"  {out}")

c.close()
print("\n" + "="*55)
print("  DONE")
print("="*55)
print(f"  Agent:      http://{HOST}:8085/health")
print(f"  NIS:        http://{HOST}:8000/health")
print(f"  NeuroStore: http://{HOST}:8006/health")
