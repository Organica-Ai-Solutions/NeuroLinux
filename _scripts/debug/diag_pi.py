#!/usr/bin/env python3
"""Diagnose exactly what's failing and fix it."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10, allow_agent=False, look_for_keys=False)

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

# ── What does the venv actually have? ────────────────────────────────────────
print("=== VENV DIAGNOSIS ===")
print("venv python:", run("ls -la /opt/neurolinux/venv/bin/python* 2>/dev/null"))
print("venv pip:", run("/opt/neurolinux/venv/bin/pip list 2>/dev/null | grep -iE 'fastapi|uvicorn|pydantic'"))
print("direct test:", run("/opt/neurolinux/venv/bin/python3 -c 'import fastapi; print(fastapi.__version__)' 2>&1"))

# ── Run agent manually to see exact error ────────────────────────────────────
print("\n=== MANUAL AGENT RUN ===")
print(run("/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py &", timeout=5))
time.sleep(5)
print("port 8085:", run("ss -tlnp | grep 8085 || echo not_listening"))
print("agent process:", run("pgrep -a python3 | grep agent || echo not_running"))

# ── If not running, try running it directly and capture error ─────────────────
if "not_running" in run("pgrep -a python3 | grep agent || echo not_running"):
    print("\n=== DIRECT RUN ERROR ===")
    print(run("timeout 5 /opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py 2>&1 || true"))

# ── Check what service file actually says now ─────────────────────────────────
print("\n=== SERVICE FILE ===")
print(run("cat /etc/systemd/system/neurolinux-agent.service"))

# ── Kill any running instances and start fresh ────────────────────────────────
print("\n=== STARTING AGENT IN BACKGROUND ===")
run("pkill -f neurolinux_agent 2>/dev/null || true")
time.sleep(2)
run("nohup /opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py > /tmp/agent.log 2>&1 &")
time.sleep(8)
print("port 8085:", run("ss -tlnp | grep 8085 || echo not_listening"))
print("agent log:", run("tail -20 /tmp/agent.log 2>/dev/null"))

c.close()
