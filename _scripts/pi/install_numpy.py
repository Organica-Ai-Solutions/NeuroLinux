#!/usr/bin/env python3
"""Install numpy + fix Cosmos on Pi, then run full demo."""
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
    return out.replace("[sudo] password for neurolinux:", "").strip()

PIP = "/opt/neurolinux/venv/bin/pip"
PY  = "/opt/neurolinux/venv/bin/python3"

print("[1] Installing numpy + scipy...")
out = run(f"{PIP} install numpy scipy 2>&1 | tail -8", timeout=300)
print(f"  {out}")

print("[2] Verify numpy...")
out = run(f"{PY} -c 'import numpy; print(numpy.__version__)' 2>&1")
print(f"  numpy: {out}")

print("[3] Restarting nis-protocol...")
sudo("systemctl restart nis-protocol")
time.sleep(8)
print(f"  nis-protocol: {run('systemctl is-active nis-protocol')}")

print("[4] Testing Cosmos reason endpoint...")
cosmos_req = '{"task": "What should the robot arm do to demonstrate its capabilities?"}'
out = run(f"wget -qO- --timeout=30 --post-data='{cosmos_req}' --header='Content-Type: application/json' http://localhost:8000/cosmos/reason 2>/dev/null | head -c 300", timeout=35)
print(f"  {out}")

c.close()
print("\nDone — run cookoff_demo.py now")
