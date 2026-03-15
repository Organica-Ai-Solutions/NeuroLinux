#!/usr/bin/env python3
"""Fix Pi services: correct User=, install pip packages, start everything."""
import paramiko, time, sys

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)
print(f"Connected to {HOST}")

def run(cmd, timeout=120):
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return out + ("\n" + err if err else "")

def sudo(cmd, timeout=180):
    stdin, stdout, stderr = c.exec_command("sudo -S bash -c " + repr(cmd), timeout=timeout)
    stdin.write(PASS + "\n"); stdin.flush()
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    combined = (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()
    return combined

def write_service(name, content):
    stdin, stdout, stderr = c.exec_command(f"sudo -S tee /etc/systemd/system/{name}.service", timeout=30)
    stdin.write(PASS + "\n")
    stdin.write(content)
    stdin.channel.shutdown_write()
    stdout.read(); stderr.read()
    print(f"  wrote {name}.service")

def ok(msg):   print(f"  OK  {msg}")
def warn(msg): print(f"  WARN {msg}")

# ── Step 1: Install pip packages into venv ────────────────────────────────────
print("\n[1] Installing pip packages into venv...")
pkgs = "fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial"
out = run(f"/opt/neurolinux/venv/bin/pip install -q {pkgs} 2>&1 | tail -5", timeout=300)
print(f"  {out}")

# Verify fastapi
out = run("/opt/neurolinux/venv/bin/python3 -m fastapi --version 2>&1 || /opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(fastapi.__version__)' 2>&1")
print(f"  fastapi: {out}")

# ── Step 2: Write all service files with correct User=neurolinux ──────────────
print("\n[2] Writing service files with User=neurolinux...")

write_service("neurolinux-agent", """[Unit]
Description=NeuroLinux Agent (xArm + Camera + Chat, port 8085)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")

write_service("nis-protocol", """[Unit]
Description=NIS Protocol v4.0 Pi Edition (port 8000)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/nis-protocol
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/nis-protocol
EnvironmentFile=-/opt/nis-protocol/.env
EnvironmentFile=-/opt/neurolinux/.env
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/nis-protocol/main_pi.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
""")

write_service("neurostore", """[Unit]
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
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurostore_service.py
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
""")

write_service("neurohub-ui", """[Unit]
Description=NeuroHub Web UI (port 3000)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux/neurohub-ui
Environment=NODE_ENV=production
Environment=PORT=3000
Environment=HOSTNAME=0.0.0.0
ExecStart=node /opt/neurolinux/neurohub-ui/server.js
Restart=on-failure
RestartSec=10
[Install]
WantedBy=multi-user.target
""")

# ── Step 3: Fix ownership ─────────────────────────────────────────────────────
print("\n[3] Fixing ownership...")
sudo("chown -R neurolinux:neurolinux /opt/neurolinux /opt/nis-protocol")
ok("ownership fixed")

# ── Step 4: Reload + restart ──────────────────────────────────────────────────
print("\n[4] Reloading systemd + restarting services...")
sudo("systemctl daemon-reload")
time.sleep(2)
sudo("systemctl restart neurolinux-agent nis-protocol neurostore 2>/dev/null || true")
print("  Waiting 15s for services...")
time.sleep(15)

# ── Step 5: Status check ──────────────────────────────────────────────────────
print("\n[5] Service status:")
for svc in ["neurolinux-agent", "nis-protocol", "neurostore"]:
    status = run(f"systemctl is-active {svc}")
    sym = "OK " if status == "active" else "WARN"
    print(f"  {sym} {svc}: {status}")
    if status != "active":
        logs = run(f"journalctl -u {svc} -n 8 --no-pager 2>/dev/null")
        for line in logs.split("\n")[-8:]:
            print(f"       {line}")

# ── Step 6: Health checks ─────────────────────────────────────────────────────
print("\n[6] Health checks:")
for label, url in [("Agent :8085", "http://localhost:8085/health"),
                   ("NIS :8000",   "http://localhost:8000/health"),
                   ("NeuroStore :8006", "http://localhost:8006/health")]:
    out = run(f"curl -s --max-time 5 {url} 2>/dev/null || echo 'not_responding'")
    print(f"  {label}: {out[:100]}")

# ── Step 7: xArm test ────────────────────────────────────────────────────────
print("\n[7] xArm HOME test:")
out = run("curl -s -X POST http://localhost:8085/arm/home 2>/dev/null || echo 'not_responding'")
print(f"  {out[:150]}")

# ── Step 8: Install Docker ────────────────────────────────────────────────────
print("\n[8] Installing Docker...")
docker_check = run("docker --version 2>/dev/null || echo missing")
if "missing" in docker_check:
    out = sudo("apt-get install -y docker.io 2>&1 | tail -5", timeout=300)
    print(f"  {out[:200]}")
    sudo("usermod -aG docker neurolinux")
    ok("Docker installed")
else:
    ok(f"Docker already installed: {docker_check}")

# ── Step 9: Install Ollama ────────────────────────────────────────────────────
print("\n[9] Installing Ollama (local AI)...")
ollama_check = run("ollama --version 2>/dev/null || echo missing")
if "missing" in ollama_check:
    out = run("curl -fsSL https://ollama.ai/install.sh | sh 2>&1 | tail -5", timeout=300)
    print(f"  {out[:200]}")
else:
    ok(f"Ollama: {ollama_check}")

c.close()
print("\n" + "="*55)
print("  FIX COMPLETE")
print("="*55)
print(f"  Agent:      http://{HOST}:8085/health")
print(f"  NIS:        http://{HOST}:8000/health")
print(f"  NeuroStore: http://{HOST}:8006/health")
print(f"  NeuroHub:   http://{HOST}:3000")
print()
print(f"  xArm test:  python C:\\Users\\DiegoTorres\\Desktop\\NIS_Protocol\\test_arm_now.py --ip {HOST}")
