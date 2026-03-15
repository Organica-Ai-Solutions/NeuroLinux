#!/usr/bin/env python3
"""Install pip via apt, then fastapi, then start all services."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)

def run(cmd, timeout=300):
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return (out + "\n" + err).strip() if err else out

def sudo(cmd, timeout=300):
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

# ── Step 1: Install pip via apt ───────────────────────────────────────────────
print("[1] Installing python3-pip via apt...")
out = sudo("apt-get install -y python3-pip python3-venv 2>&1 | tail -5", timeout=300)
print(f"  {out}")

print("  pip3 version:", run("pip3 --version 2>&1"))

# ── Step 2: Delete broken venv, recreate properly ────────────────────────────
print("\n[2] Recreating venv...")
sudo("rm -rf /opt/neurolinux/venv")
out = run("python3 -m venv /opt/neurolinux/venv 2>&1")
print(f"  {out}")
print("  pip in venv:", run("/opt/neurolinux/venv/bin/pip --version 2>&1"))

# ── Step 3: Install packages ──────────────────────────────────────────────────
print("\n[3] Installing fastapi + deps...")
pkgs = "fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial"
out = run(f"/opt/neurolinux/venv/bin/pip install {pkgs} 2>&1 | tail -8", timeout=300)
print(f"  {out}")

# Verify
check = run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(\"fastapi\", fastapi.__version__)' 2>&1")
print(f"  verify: {check}")

if "No module" in check:
    print("  STILL BROKEN — trying pip3 system install...")
    out = sudo("pip3 install fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial 2>&1 | tail -5", timeout=300)
    print(f"  {out}")
    PYTHON = "python3"
else:
    PYTHON = "/opt/neurolinux/venv/bin/python3"

print(f"\n  Using: {PYTHON}")

# ── Step 4: Fix ownership ─────────────────────────────────────────────────────
print("\n[4] Fixing ownership...")
sudo("chown -R neurolinux:neurolinux /opt/neurolinux /opt/nis-protocol")

# ── Step 5: Write correct service files ──────────────────────────────────────
print("\n[5] Writing service files...")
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

# ── Step 6: Reload + start ────────────────────────────────────────────────────
print("\n[6] Reloading + starting services...")
sudo("systemctl daemon-reload")
time.sleep(2)
sudo("systemctl stop neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
time.sleep(2)
sudo("systemctl start neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
print("  Waiting 15s...")
time.sleep(15)

# ── Step 7: Status ────────────────────────────────────────────────────────────
print("\n[7] Service status:")
for svc in ["neurolinux-agent", "nis-protocol", "neurostore"]:
    status = run(f"systemctl is-active {svc}")
    sym = "OK  " if status == "active" else "FAIL"
    print(f"  {sym} {svc}: {status}")
    if status != "active":
        logs = run(f"journalctl -u {svc} -n 5 --no-pager 2>/dev/null")
        for line in logs.split("\n")[-5:]:
            if line.strip():
                print(f"       {line}")

# ── Step 8: Health checks ─────────────────────────────────────────────────────
print("\n[8] Health checks:")
for label, url in [("Agent :8085", "http://localhost:8085/health"),
                   ("NIS :8000",   "http://localhost:8000/health")]:
    out = run(f"wget -qO- --timeout=5 {url} 2>/dev/null || python3 -c \"import urllib.request; print(urllib.request.urlopen('{url}',timeout=5).read().decode())\" 2>&1")
    print(f"  {label}: {out[:120]}")

# ── Step 9: xArm test ────────────────────────────────────────────────────────
print("\n[9] xArm HOME test:")
out = run("python3 -c \"import urllib.request; r=urllib.request.Request('http://localhost:8085/arm/home',data=b'{}',method='POST',headers={'Content-Type':'application/json'}); print(urllib.request.urlopen(r,timeout=5).read().decode())\" 2>&1")
print(f"  {out[:200]}")

c.close()
print("\n" + "="*50)
print(f"  Agent:  http://{HOST}:8085/health")
print(f"  NIS:    http://{HOST}:8000/health")
print("="*50)
