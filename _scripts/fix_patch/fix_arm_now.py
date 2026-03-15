#!/usr/bin/env python3
"""
fix_arm_now.py — Push fixed neurolinux_agent.py to Pi and diagnose xArm.
Fixes: /dev/ttyAMA10 not in port candidates, baud order, adds /arm/stop + /arm/ports.
"""
import paramiko, time, json, sys

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
AGENT_LOCAL = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\image-builder\overlay\opt\neurolinux\neurolinux_agent.py"

print("=" * 60)
print("  NeuroLinux xArm Fix — Deploying to Pi")
print("=" * 60)

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
try:
    c.connect(HOST, username=USER, password=PASS, timeout=15,
              allow_agent=False, look_for_keys=False)
    print(f"  ✅ Connected to {HOST}")
except Exception as e:
    print(f"  ❌ SSH failed: {e}")
    sys.exit(1)

def run(cmd, timeout=30):
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    combined = (out + "\n" + err).strip() if err else out
    return combined

def sudo(cmd, timeout=30):
    stdin, stdout, stderr = c.exec_command(f"sudo -S bash -c {repr(cmd)}", timeout=timeout)
    stdin.write(PASS + "\n"); stdin.flush()
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()

# ── Step 1: Diagnose current state ────────────────────────────────────────────
print("\n[1/5] Diagnosing current state...")
print("  Serial ports:", run("ls /dev/ttyUSB* /dev/ttyACM* /dev/ttyAMA* /dev/serial* 2>/dev/null || echo none"))
print("  Agent service:", run("systemctl is-active neurolinux-agent"))
print("  Agent health:", run("curl -s http://localhost:8085/health 2>/dev/null || echo not_responding"))
print("  Agent ports:", run("curl -s http://localhost:8085/arm/ports 2>/dev/null || echo no_ports_endpoint"))
print("  Agent logs (last 15):")
logs = run("journalctl -u neurolinux-agent -n 15 --no-pager --output=short 2>/dev/null")
for line in logs.split("\n"):
    print(f"    {line}")

# ── Step 2: Check who owns the serial port ────────────────────────────────────
print("\n[2/5] Checking serial port permissions...")
print("  ttyAMA10 stat:", run("stat /dev/ttyAMA10 2>/dev/null || echo not_found"))
print("  Groups:", run("groups neurolinux 2>/dev/null || groups"))
print("  dialout members:", run("getent group dialout 2>/dev/null || echo N/A"))

# Add user to dialout if not already there
sudo("usermod -a -G dialout neurolinux 2>/dev/null || true")
sudo("usermod -a -G dialout neuro 2>/dev/null || true")
print("  ✅ Ensured neurolinux+neuro in dialout group")

# ── Step 3: Push fixed agent ──────────────────────────────────────────────────
print("\n[3/5] Pushing fixed neurolinux_agent.py...")
sftp = c.open_sftp()
try:
    sftp.put(AGENT_LOCAL, "/tmp/neurolinux_agent.py")
    sudo("cp /tmp/neurolinux_agent.py /opt/neurolinux/neurolinux_agent.py")
    sudo("chmod 755 /opt/neurolinux/neurolinux_agent.py")
    sudo("chown neurolinux:neurolinux /opt/neurolinux/neurolinux_agent.py 2>/dev/null || true")
    print("  ✅ Agent pushed")
except Exception as e:
    print(f"  ❌ Push failed: {e}")
    sftp.close(); c.close(); sys.exit(1)
sftp.close()

# ── Step 4: Fix service file to set XARM_PORT explicitly ─────────────────────
print("\n[4/5] Updating service file with XARM_PORT=/dev/ttyAMA10...")
svc = """[Unit]
Description=NeuroLinux Agent (xArm + Camera + Chat, port 8085)
After=network.target
[Service]
Type=simple
User=neurolinux
WorkingDirectory=/opt/neurolinux
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
Environment=XARM_PORT=/dev/ttyAMA10
Environment=NEUROLINUX_AGENT_PORT=8085
Environment=NEUROLINUX_AGENT_HOST=0.0.0.0
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
"""
run(f"cat > /tmp/neurolinux-agent.service << 'EOF'\n{svc}EOF")
sudo("cp /tmp/neurolinux-agent.service /etc/systemd/system/neurolinux-agent.service")
sudo("systemctl daemon-reload")
print("  ✅ Service file updated with XARM_PORT=/dev/ttyAMA10")

# ── Step 5: Restart and verify ────────────────────────────────────────────────
print("\n[5/5] Restarting agent and testing arm...")
sudo("systemctl restart neurolinux-agent")
print("  Waiting 8s for startup...")
time.sleep(8)

print("  Service:", run("systemctl is-active neurolinux-agent"))
health_raw = run("curl -s http://localhost:8085/health 2>/dev/null")
print("  Health:", health_raw)

try:
    h = json.loads(health_raw)
    sim = h.get("xarm_simulation", True)
    port = h.get("xarm_port", "?")
    if not sim:
        print(f"\n  ✅ xArm PHYSICAL on {port} — testing HOME...")
    else:
        print(f"\n  ⚠  xArm in SIMULATION mode (port={port})")
        print("     Check: is arm powered on? USB cable plugged in?")
except Exception:
    print("  ⚠  Could not parse health response")

# Test HOME move
print("\n  Testing /arm/home...")
resp = run("curl -s -X POST http://localhost:8085/arm/home 2>/dev/null")
print(f"  HOME response: {resp}")

print("\n  Testing /arm/ports...")
resp2 = run("curl -s http://localhost:8085/arm/ports 2>/dev/null")
print(f"  Ports: {resp2}")

print("\n  Agent logs (last 20 after restart):")
logs2 = run("journalctl -u neurolinux-agent -n 20 --no-pager --output=short 2>/dev/null")
for line in logs2.split("\n"):
    print(f"    {line}")

# Test WAVE if physical
try:
    h = json.loads(health_raw)
    if not h.get("xarm_simulation", True):
        print("\n  Testing /arm/wave (async, 3s wait)...")
        run("curl -s -X POST http://localhost:8085/arm/wave 2>/dev/null")
        time.sleep(3)
        print("  ✅ Wave command sent!")
except Exception:
    pass

c.close()
print("\n" + "=" * 60)
print("  DONE — check arm movement above")
print("  If still SIM: verify /dev/ttyAMA10 exists and arm is powered")
print("  Run: ssh neurolinux@192.168.1.163 'ls -la /dev/ttyAMA*'")
print("=" * 60)
