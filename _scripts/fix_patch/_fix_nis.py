"""Check NIS crash reason and restart it reliably."""
import paramiko, time, urllib.request, sys

PI   = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

def nis_up():
    try:
        urllib.request.urlopen(f"http://{PI}:8000/health", timeout=4)
        return True
    except:
        return False

def run(client, cmd, send_pass=False, timeout=20):
    """Run a single command cleanly, optionally sending password for sudo."""
    _, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    if send_pass:
        time.sleep(0.5)
    out = stdout.read().decode(errors="replace")
    err = stderr.read().decode(errors="replace")
    return (out + err).strip()

# Fresh connection each time
def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI, username=USER, password=PASS, timeout=10)
    return c

print("Connecting...")
c = connect()

# Status
print("\n=== NIS status ===")
print(run(c, "systemctl status nis-protocol --no-pager 2>&1 | head -15"))

# Last journal lines — use user-accessible journalctl (no sudo needed for own services)
print("\n=== Last journal entries ===")
print(run(c, "journalctl -u nis-protocol -n 30 --no-pager 2>&1", timeout=10))
c.close()

# Try to restart via sudo with separate channel per command
print("\n=== Restarting NIS ===")
c2 = connect()
# Use -S flag to read password from stdin
stdin, stdout, stderr = c2.exec_command("echo '" + PASS + "' | sudo -S systemctl restart nis-protocol 2>&1", timeout=20)
out = stdout.read().decode(errors="replace") + stderr.read().decode(errors="replace")
print("restart:", out.strip()[:200])
c2.close()

# Wait
print("\n=== Waiting for NIS ===")
for i in range(20):
    time.sleep(4)
    if nis_up():
        print(f"NIS UP after {(i+1)*4}s!")
        sys.exit(0)
    print(f"  {(i+1)*4}s...")

# Still down — check log
c3 = connect()
print("\n=== Fresh journal after restart attempt ===")
print(run(c3, "journalctl -u nis-protocol -n 40 --no-pager 2>&1", timeout=12))

# Try direct python launch
print("\n=== Direct python3 launch ===")
stdin, stdout, stderr = c3.exec_command(
    "pkill -f main_pi.py 2>/dev/null; sleep 2; "
    "cd /opt/nis-protocol && "
    "nohup /opt/neurolinux/venv/bin/python3 main_pi.py > /tmp/nis.log 2>&1 &",
    timeout=8
)
stdout.read(); stderr.read()
print("Launched — waiting 20s...")
time.sleep(20)
log_out = run(c3, "tail -30 /tmp/nis.log 2>&1")
print("Launch log:\n", log_out[:2000])
c3.close()

# Final check
for i in range(6):
    time.sleep(4)
    if nis_up():
        print(f"NIS UP after direct launch!")
        sys.exit(0)

print("NIS still down — see log above for error")
sys.exit(1)
