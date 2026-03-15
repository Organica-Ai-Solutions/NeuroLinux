"""Debug /agent/chat and /skill/invoke endpoints."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=15):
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

# Test with curl to see raw response
r1 = run('''curl -s -X POST http://localhost:8085/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"status"}' 2>&1''', timeout=20)
print(f"curl /agent/chat status: {r1[:300]}")

r2 = run('''curl -s -X POST http://localhost:8085/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"wave"}' 2>&1''', timeout=20)
print(f"curl /agent/chat wave: {r2[:200]}")

# Check journal for errors
print("\nJournal (last 20 lines):")
print(run("journalctl -u neurolinux-agent --no-pager -n 20 -o cat 2>&1 | tail -20"))

# Check the actual /agent/chat endpoint code in the agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

idx = agent.find('"/agent/chat"')
if idx > 0:
    end = agent.find('\n\n\n@app', idx+10)
    if end < 0: end = agent.find('\n\n@app', idx+10)
    block = agent[agent.rfind('\n@app', 0, idx)+1:end]
    print(f"\n/agent/chat endpoint ({len(block)} chars):\n{block[:600]}")

# Also check /skill/invoke
idx2 = agent.find('"/skill/invoke"')
if idx2 > 0:
    end2 = agent.find('\n\n\n@app', idx2+10)
    if end2 < 0: end2 = agent.find('\n\n@app', idx2+10)
    block2 = agent[agent.rfind('\n@app', 0, idx2)+1:end2]
    print(f"\n/skill/invoke endpoint ({len(block2)} chars):\n{block2[:400]}")

sftp.close()
ssh.close()
