import paramiko, time, sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Check logs for the endpoint errors
print("=== Agent logs after /xarm/home ===")
print(run('journalctl -u neurolinux-agent --no-pager -n 30 -o cat 2>/dev/null | tail -20'))

# Test from Pi directly (curl)
print("\n=== /xarm/status from Pi curl ===")
print(run("curl -s http://127.0.0.1:8085/xarm/status"))

print("\n=== /xarm/home from Pi curl ===")
print(run("curl -s -X POST http://127.0.0.1:8085/xarm/home -H 'Content-Type: application/json' -d '{}'", timeout=15))

print("\n=== /xarm/stop from Pi curl ===")
print(run("curl -s -X POST http://127.0.0.1:8085/xarm/stop -H 'Content-Type: application/json' -d '{}'", timeout=10))

# Also check if the xarm_hid module is importable from agent's path
print("\n=== xarm_hid import check ===")
print(run("cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 -c 'import sys; sys.path.insert(0,\"drivers\"); from xarm_hid import XArmHID, xarm_detect; print(\"detect:\", xarm_detect())'"))

ssh.close()
