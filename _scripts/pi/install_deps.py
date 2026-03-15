#!/usr/bin/env python3
"""Install fastapi directly, bypassing venv issues."""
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

# ── Install pip into the venv properly ───────────────────────────────────────
print("[1] Checking pip in venv...")
print(run("/opt/neurolinux/venv/bin/pip --version 2>&1"))

# The venv pip is broken — use ensurepip to fix it
print("[2] Fixing venv pip with ensurepip...")
print(run("/opt/neurolinux/venv/bin/python3 -m ensurepip --upgrade 2>&1"))
print(run("/opt/neurolinux/venv/bin/python3 -m pip --version 2>&1"))

# Now install
print("[3] Installing fastapi + uvicorn...")
pkgs = "fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial"
out = run(f"/opt/neurolinux/venv/bin/python3 -m pip install {pkgs} 2>&1 | tail -10")
print(out)

# Verify
print("[4] Verify:")
print(run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(\"fastapi\", fastapi.__version__)' 2>&1"))
print(run("/opt/neurolinux/venv/bin/python3 -c 'import uvicorn; print(\"uvicorn OK\")' 2>&1"))

# ── If still broken, install system-wide ─────────────────────────────────────
check = run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi' 2>&1")
if "No module" in check:
    print("[5] venv broken — installing system-wide with pip3...")
    out = sudo("pip3 install fastapi uvicorn pydantic httpx python-dotenv websockets aiofiles pillow pyserial 2>&1 | tail -10")
    print(out)
    # Update service to use system python3
    PYTHON = "/usr/bin/python3"
    print("[5b] Switching services to system python3...")
else:
    PYTHON = "/opt/neurolinux/venv/bin/python3"
    print(f"[5] Using venv python: {PYTHON}")

# ── Start agent directly ──────────────────────────────────────────────────────
print(f"\n[6] Starting agent with {PYTHON}...")
run("pkill -f neurolinux_agent 2>/dev/null || true")
time.sleep(2)
run(f"nohup {PYTHON} /opt/neurolinux/neurolinux_agent.py > /tmp/agent.log 2>&1 &")
time.sleep(10)

print("port 8085:", run("ss -tlnp | grep 8085 || echo NOT_LISTENING"))
print("log:", run("tail -15 /tmp/agent.log 2>/dev/null"))

# ── If agent is up, update service file ──────────────────────────────────────
if "8085" in run("ss -tlnp | grep 8085 || echo no"):
    print("\n[7] Agent UP! Updating service file...")
    stdin, stdout, stderr = c.exec_command("sudo -S tee /etc/systemd/system/neurolinux-agent.service", timeout=30)
    stdin.write(PASS + "\n")
    stdin.write(f"""[Unit]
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
    stdin.channel.shutdown_write()
    stdout.read(); stderr.read()

    # Also update nis-protocol
    stdin, stdout, stderr = c.exec_command("sudo -S tee /etc/systemd/system/nis-protocol.service", timeout=30)
    stdin.write(PASS + "\n")
    stdin.write(f"""[Unit]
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
    stdin.channel.shutdown_write()
    stdout.read(); stderr.read()

    sudo("systemctl daemon-reload")
    sudo("systemctl restart neurolinux-agent nis-protocol 2>/dev/null || true")
    time.sleep(8)

    # Health check
    print("\n[8] Health check:")
    print(run("python3 -c \"import urllib.request; print(urllib.request.urlopen('http://localhost:8085/health',timeout=5).read().decode())\" 2>&1"))

    # xArm test
    print("\n[9] xArm HOME:")
    print(run("python3 -c \"import urllib.request; r=urllib.request.Request('http://localhost:8085/arm/home',data=b'{}',method='POST',headers={'Content-Type':'application/json'}); print(urllib.request.urlopen(r,timeout=5).read().decode())\" 2>&1"))
else:
    print("\nAgent STILL not starting. Log:")
    print(run("cat /tmp/agent.log"))

c.close()
print("\nDONE")
