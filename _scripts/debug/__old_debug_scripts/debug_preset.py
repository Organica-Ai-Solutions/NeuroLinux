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

# Check agent logs
print("=== Agent logs (last 30 lines) ===")
print(run('journalctl -u neurolinux-agent --no-pager -n 30 -o cat 2>/dev/null | tail -20'))

# Try from Pi directly
print("\n=== Direct curl test ===")
print(run("curl -sv -X POST http://127.0.0.1:8085/xarm/preset/ready -H 'Content-Type: application/json' -d '{\"speed\":900}' 2>&1 | tail -20"))

# Also check the preset endpoint definition
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')
sftp.close()

idx = agent.find('"/xarm/preset/{name}"')
print("\n=== Preset endpoint ===")
print(agent[idx:idx+500])

# Also check if asyncio.Lock() works without event loop issue
print("\n=== arm_lock definition ===")
idx2 = agent.find('_arm_lock = asyncio.Lock()')
print(agent[max(0,idx2-50):idx2+200])

ssh.close()
