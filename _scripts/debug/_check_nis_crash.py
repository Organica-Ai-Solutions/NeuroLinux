"""Check why NIS crashed and restart it."""
import paramiko, time, urllib.request

PI   = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

def nis_up():
    try:
        urllib.request.urlopen(f"http://{PI}:8000/health", timeout=4)
        return True
    except:
        return False

client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(PI, username=USER, password=PASS, timeout=10)

def run(cmd, timeout=15):
    chan = client.get_transport().open_session()
    chan.get_pty()
    chan.exec_command(cmd)
    time.sleep(0.5)
    out = ""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if chan.exit_status_ready(): break
        if chan.recv_ready(): out += chan.recv(8192).decode(errors="replace")
        else: time.sleep(0.2)
    while chan.recv_ready(): out += chan.recv(8192).decode(errors="replace")
    chan.send(PASS + "\n")
    time.sleep(0.5)
    while chan.recv_ready(): out += chan.recv(8192).decode(errors="replace")
    chan.close()
    return out.strip()

# Check status and last journal lines
print("=== systemctl status ===")
print(run("systemctl status nis-protocol 2>&1 | head -20"))

print("\n=== journalctl last 40 lines ===")
# Use sudo with password sent via pty
chan = client.get_transport().open_session()
chan.get_pty()
chan.exec_command("sudo journalctl -u nis-protocol -n 40 --no-pager")
time.sleep(1)
chan.send(PASS + "\n")
time.sleep(1)
out = ""
deadline = time.time() + 12
while time.time() < deadline:
    if chan.recv_ready(): out += chan.recv(8192).decode(errors="replace")
    elif chan.exit_status_ready(): break
    else: time.sleep(0.3)
chan.close()
print(out[:3000])

print("\n=== Attempting restart ===")
chan2 = client.get_transport().open_session()
chan2.get_pty()
chan2.exec_command("sudo systemctl restart nis-protocol")
time.sleep(1)
chan2.send(PASS + "\n")
time.sleep(12)
out2 = ""
while chan2.recv_ready(): out2 += chan2.recv(8192).decode(errors="replace")
chan2.close()
print("restart output:", out2[:200])

print("\n=== Waiting for NIS ===")
for i in range(20):
    time.sleep(4)
    if nis_up():
        print(f"NIS UP after {(i+1)*4}s!")
        break
    print(f"  {(i+1)*4}s...")
else:
    print("NIS still down — checking log again")
    print(run("journalctl -u nis-protocol -n 20 --no-pager 2>&1"))

client.close()
