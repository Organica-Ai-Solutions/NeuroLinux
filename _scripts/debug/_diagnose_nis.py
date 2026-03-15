"""
Diagnose why NIS won't start and attempt all possible start methods.
"""
import paramiko, time, urllib.request, json, sys

PI   = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

def ssh_run(client, cmd, timeout=15):
    stdin, stdout, stderr = client.exec_command(cmd, timeout=timeout, get_pty=True)
    time.sleep(0.3)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    return out, err

def nis_up():
    try:
        urllib.request.urlopen(f"http://{PI}:8000/health", timeout=4)
        return True
    except Exception:
        return False

print("=" * 60)
print("Connecting via SSH...")
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(PI, username=USER, password=PASS, timeout=10)
print("Connected.")

# Check systemctl status
print("\n--- systemctl status nis-protocol ---")
out, err = ssh_run(client, "systemctl status nis-protocol 2>&1 | head -30")
print(out[:800])

# Check journalctl for last errors
print("\n--- journalctl last 20 lines ---")
out, err = ssh_run(client, "sudo journalctl -u nis-protocol -n 20 --no-pager 2>&1")
print(out[:1500])

# Check if the service file exists
print("\n--- service file ---")
out, _ = ssh_run(client, "cat /etc/systemd/system/nis-protocol.service 2>&1")
print(out[:800])

# Check if main_pi.py exists at expected path
print("\n--- file check ---")
out, _ = ssh_run(client, "ls -la /opt/nis-protocol/main_pi.py 2>&1 && python3 --version")
print(out)

# Try starting with sudo using pty (password via stdin)
print("\n--- attempting start via sudo with pty ---")
transport = client.get_transport()
chan = transport.open_session()
chan.get_pty()
chan.exec_command("sudo systemctl start nis-protocol")
time.sleep(1)
# Send password if prompted
chan.send(PASS + "\n")
time.sleep(8)
output = ""
while chan.recv_ready():
    output += chan.recv(4096).decode(errors="replace")
print("sudo output:", repr(output[:300]))

# Check status again
time.sleep(3)
out, _ = ssh_run(client, "systemctl is-active nis-protocol")
print("NIS active status:", out)

# If still inactive, try direct launch in background
if "active" not in out:
    print("\n--- trying direct python launch ---")
    out, err = ssh_run(client,
        "cd /opt/nis-protocol && nohup python3 main_pi.py > /tmp/nis_launch.log 2>&1 &",
        timeout=5)
    print("launch:", out, err)
    time.sleep(8)
    out, _ = ssh_run(client, "cat /tmp/nis_launch.log 2>&1 | head -20")
    print("launch log:", out[:600])

client.close()

# Final check
print("\n--- NIS health check ---")
for i in range(6):
    time.sleep(5)
    if nis_up():
        print(f"NIS UP after {(i+1)*5}s!")
        sys.exit(0)
    print(f"  {(i+1)*5}s — NIS still down")

print("NIS still down after 30s")
sys.exit(1)
