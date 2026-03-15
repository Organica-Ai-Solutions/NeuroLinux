"""Check /xarm/stop and /xarm/home responses."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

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

time.sleep(3)  # Let arm settle

r1 = run('curl -s -w "\\nHTTP_%{http_code}" -X POST http://localhost:8085/xarm/stop -H "Content-Type: application/json" -d "{}" 2>&1', timeout=15)
print(f"stop: {r1}")

time.sleep(2)
r2 = run('curl -s -w "\\nHTTP_%{http_code}" -X POST http://localhost:8085/xarm/home -H "Content-Type: application/json" -d "{}" 2>&1', timeout=15)
print(f"home: {r2}")

# Check journal
print("\nJournal:")
print(run("journalctl -u neurolinux-agent --no-pager -n 20 -o cat 2>&1 | tail -15"))

# If the endpoints are returning the right thing, it's a test tool timing issue
# Let's also check by reading the endpoints in the current agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

for ep in ['/xarm/stop"', '/xarm/home"']:
    idx = agent.find(f'"{ep[1:]}"') if ep.startswith('/') else agent.find(f'"{ep}"')
    if idx < 0: idx = agent.find(ep)
    if idx > 0:
        end = agent.find('\n\n\n@app', idx)
        if end < 0: end = agent.find('\n\n@app', idx)
        blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
        print(f"\n{ep}:\n{blk[:400]}")

sftp.close()
ssh.close()
