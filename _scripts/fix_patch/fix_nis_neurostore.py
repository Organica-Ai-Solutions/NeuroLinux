#!/usr/bin/env python3
"""Fix NIS Protocol (src import) + NeuroStore (permissions) + start all."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
PYTHON = "/opt/neurolinux/venv/bin/python3"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)

def run(cmd, timeout=120):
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

# ── Fix 1: NIS Protocol — KeyError: 'src' ────────────────────────────────────
# The error is a namespace package collision: PYTHONPATH=/opt/nis-protocol
# and there's a src/ dir there, but also src/ in system. Fix: ensure __init__.py
print("[1] Fixing NIS Protocol src/ namespace issue...")
print("  src contents:", run("ls /opt/nis-protocol/src/ 2>/dev/null | head -10 || echo EMPTY"))
print("  src __init__:", run("ls /opt/nis-protocol/src/__init__.py 2>/dev/null || echo MISSING"))

# Create __init__.py in src and all subdirs
run("find /opt/nis-protocol/src -type d -exec touch {}/__init__.py \\; 2>/dev/null || true")
run("touch /opt/nis-protocol/src/__init__.py 2>/dev/null || true")

# Also check if main_pi.py has the src import issue
print("  main_pi.py src imports:", run("grep -n 'from src' /opt/nis-protocol/main_pi.py | head -5"))

# The real fix: run main_pi.py directly to see full error
print("  Testing main_pi.py directly:")
out = run(f"timeout 5 {PYTHON} /opt/nis-protocol/main_pi.py 2>&1 | head -20 || true")
print(f"  {out}")

# ── Fix 2: NeuroStore — /var/cache/neurostore permission ─────────────────────
print("\n[2] Fixing NeuroStore permissions...")
sudo("mkdir -p /var/cache/neurostore /var/log/neurostore /var/lib/neurostore")
sudo("chown -R neurolinux:neurolinux /var/cache/neurostore /var/log/neurostore /var/lib/neurostore")
sudo("chmod -R 755 /var/cache/neurostore /var/log/neurostore /var/lib/neurostore")
print("  /var/cache/neurostore:", run("ls -la /var/cache/neurostore 2>/dev/null | head -3"))

# ── Fix 3: NIS Protocol — fix the src import properly ────────────────────────
print("\n[3] Fixing NIS Protocol src/ import...")
# Check what the actual error is
out = run(f"cd /opt/nis-protocol && timeout 5 {PYTHON} -c 'import sys; sys.path.insert(0,\"..\"); import main_pi' 2>&1 | head -15 || true")
print(f"  {out}")

# The KeyError: 'src' is a Python namespace package bug
# Fix: add sys.path manipulation at top of main_pi.py or use PYTHONPATH correctly
# Check current main_pi.py header
print("  main_pi.py lines 1-20:")
print(run("head -20 /opt/nis-protocol/main_pi.py"))

# Patch main_pi.py to fix the src import issue
patch = """import sys as _sys
import os as _os
_nis_dir = _os.path.dirname(_os.path.abspath(__file__))
if _nis_dir not in _sys.path:
    _sys.path.insert(0, _nis_dir)
# Remove any conflicting src namespace
for _p in list(_sys.path):
    if _p != _nis_dir and _os.path.isdir(_os.path.join(_p, 'src')) and _p != _nis_dir:
        pass  # keep all paths, just ensure nis_dir is first
"""

# Write a wrapper that fixes the path then runs main_pi
wrapper = f"""#!/usr/bin/env python3
import sys, os
sys.path.insert(0, '/opt/nis-protocol')
os.chdir('/opt/nis-protocol')
exec(open('/opt/nis-protocol/main_pi.py').read())
"""
# Use sftp to write the wrapper
sftp = c.open_sftp()
import io
sftp.putfo(io.BytesIO(wrapper.encode()), "/opt/nis-protocol/run_nis.py")
sftp.close()
print("  Wrote /opt/nis-protocol/run_nis.py wrapper")

# Test it
out = run(f"timeout 5 {PYTHON} /opt/nis-protocol/run_nis.py 2>&1 | head -15 || true")
print(f"  Test: {out}")

# ── Update nis-protocol service to use wrapper ────────────────────────────────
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
print("  Updated nis-protocol.service")

# ── Restart all ───────────────────────────────────────────────────────────────
print("\n[4] Restarting all services...")
sudo("systemctl daemon-reload")
time.sleep(2)
sudo("systemctl restart nis-protocol neurostore 2>/dev/null || true")
print("  Waiting 15s...")
time.sleep(15)

# ── Status ────────────────────────────────────────────────────────────────────
print("\n[5] Final status:")
for svc in ["neurolinux-agent", "nis-protocol", "neurostore"]:
    status = run(f"systemctl is-active {svc}")
    sym = "OK  " if status == "active" else "FAIL"
    print(f"  {sym} {svc}: {status}")
    if status != "active":
        logs = run(f"journalctl -u {svc} -n 6 --no-pager 2>/dev/null")
        for line in logs.split("\n")[-6:]:
            if "python3" in line or "Error" in line or "error" in line or "FAIL" in line:
                print(f"       {line}")

# ── Health checks ─────────────────────────────────────────────────────────────
print("\n[6] Health checks:")
for label, url in [
    ("Agent :8085",     "http://localhost:8085/health"),
    ("NIS :8000",       "http://localhost:8000/health"),
    ("NeuroStore :8006","http://localhost:8006/health"),
]:
    out = run(f"wget -qO- --timeout=5 {url} 2>/dev/null || echo not_responding")
    print(f"  {label}: {out[:120]}")

# ── xArm test ────────────────────────────────────────────────────────────────
print("\n[7] xArm tests:")
for label, path in [("HOME", "/arm/home"), ("WAVE", "/arm/wave"), ("READY", "/arm/named/ready")]:
    out = run(f"wget -qO- --timeout=5 --post-data='{{}}' --header='Content-Type: application/json' http://localhost:8085{path} 2>/dev/null || echo not_responding")
    print(f"  {label}: {out[:100]}")

c.close()
print("\n" + "="*50)
print(f"  Agent:  http://{HOST}:8085/health")
print(f"  NIS:    http://{HOST}:8000/health")
print(f"  xArm test: python C:\\Users\\DiegoTorres\\Desktop\\NIS_Protocol\\test_arm_now.py --ip {HOST}")
print("="*50)
