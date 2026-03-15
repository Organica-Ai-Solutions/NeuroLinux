#!/usr/bin/env python3
"""Diagnose venv, fix pip, start all services."""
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
    return (out + "\n" + err).strip() if err else out

def sudo(cmd, timeout=180):
    stdin, stdout, stderr = c.exec_command("sudo -S bash -c " + repr(cmd), timeout=timeout)
    stdin.write(PASS + "\n"); stdin.flush()
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()

def write_svc(name, content):
    stdin, stdout, stderr = c.exec_command(f"sudo -S tee /etc/systemd/system/{name}.service", timeout=30)
    stdin.write(PASS + "\n")
    stdin.write(content)
    stdin.channel.shutdown_write()
    stdout.read(); stderr.read()
    print(f"  wrote {name}.service")

# ── Diagnose ──────────────────────────────────────────────────────────────────
print("\n[DIAG] Python environment:")
print("  which python3:", run("which python3"))
print("  python3 ver:", run("python3 --version"))
print("  venv python:", run("ls -la /opt/neurolinux/venv/bin/python* 2>/dev/null || echo NONE"))
print("  venv pip:", run("ls -la /opt/neurolinux/venv/bin/pip* 2>/dev/null || echo NONE"))
print("  fastapi in venv:", run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi' 2>&1 || echo MISSING"))
print("  fastapi in sys:", run("python3 -c 'import fastapi' 2>&1 || echo MISSING"))
print("  pip list fastapi:", run("/opt/neurolinux/venv/bin/pip list 2>/dev/null | grep -i fastapi || echo not_found"))

# ── Nuclear option: delete venv, recreate, install ───────────────────────────
print("\n[1] Recreating venv from scratch...")
sudo("rm -rf /opt/neurolinux/venv")
out = run("python3 -m venv /opt/neurolinux/venv 2>&1")
print(f"  venv create: {out}")

print("\n[2] Installing packages into fresh venv...")
pip = "/opt/neurolinux/venv/bin/pip"
out = run(f"{pip} install --upgrade pip 2>&1 | tail -2", timeout=120)
print(f"  pip upgrade: {out}")

pkgs = "fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial"
out = run(f"{pip} install {pkgs} 2>&1 | tail -5", timeout=300)
print(f"  install: {out}")

# Verify
check = run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(\"fastapi\", fastapi.__version__)' 2>&1")
print(f"  verify: {check}")

if "fastapi" not in check:
    print("  FALLBACK: installing system-wide with apt...")
    sudo("apt-get install -y python3-fastapi python3-uvicorn 2>&1 | tail -5", timeout=300)
    # Use system python directly
    PYTHON = "python3"
else:
    PYTHON = "/opt/neurolinux/venv/bin/python3"

print(f"  Using python: {PYTHON}")

# ── Fix ownership ─────────────────────────────────────────────────────────────
print("\n[3] Fixing ownership...")
sudo("chown -R neurolinux:neurolinux /opt/neurolinux /opt/nis-protocol")

# ── Write service files ───────────────────────────────────────────────────────
print("\n[4] Writing service files...")

write_svc("neurolinux-agent", f"""[Unit]
Description=NeuroLinux Agent (xArm + Chat, port 8085)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
ExecStart={PYTHON} /opt/neurolinux/neurolinux_agent.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")

write_svc("nis-protocol", f"""[Unit]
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
ExecStart={PYTHON} /opt/nis-protocol/main_pi.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")

write_svc("neurostore", f"""[Unit]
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
ExecStart={PYTHON} /opt/neurolinux/neurostore_service.py
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
""")

# ── Reload + start ────────────────────────────────────────────────────────────
print("\n[5] Reloading + starting...")
sudo("systemctl daemon-reload")
time.sleep(2)
sudo("systemctl stop neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
time.sleep(3)
sudo("systemctl start neurolinux-agent")
time.sleep(8)

# Check agent first
status = run("systemctl is-active neurolinux-agent")
print(f"  neurolinux-agent: {status}")
if status != "active":
    print(run("journalctl -u neurolinux-agent -n 15 --no-pager 2>/dev/null"))
else:
    sudo("systemctl start nis-protocol neurostore 2>/dev/null || true")
    time.sleep(8)
    for svc in ["nis-protocol", "neurostore"]:
        s = run(f"systemctl is-active {svc}")
        print(f"  {svc}: {s}")
        if s != "active":
            print(run(f"journalctl -u {svc} -n 8 --no-pager 2>/dev/null"))

# ── Test agent via python urllib ──────────────────────────────────────────────
print("\n[6] Testing agent health...")
test = run("python3 -c \"import urllib.request; print(urllib.request.urlopen('http://localhost:8085/health',timeout=5).read().decode())\" 2>&1")
print(f"  {test}")

print("\n[7] xArm HOME test...")
xarm = run("python3 -c \"import urllib.request; req=urllib.request.Request('http://localhost:8085/arm/home',data=b'{}',method='POST',headers={'Content-Type':'application/json'}); print(urllib.request.urlopen(req,timeout=5).read().decode())\" 2>&1")
print(f"  {xarm}")

c.close()
print("\n" + "="*50)
print("DONE")
print(f"  Agent:  http://{HOST}:8085/health")
print(f"  NIS:    http://{HOST}:8000/health")
