"""Diagnose and fix remaining failures."""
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

# Test via curl to get full error details
print("=== /xarm/move error ===")
r = run('''curl -s -w "\\nHTTP %{http_code}" -X POST http://localhost:8085/xarm/move \
  -H "Content-Type: application/json" \
  -d '{"servo_id":1,"angle":90,"speed":800}' 2>&1''', timeout=15)
print(r[:400])

print("\n=== /xarm/gripper error ===")
r = run('''curl -s -w "\\nHTTP %{http_code}" -X POST http://localhost:8085/xarm/gripper \
  -H "Content-Type: application/json" \
  -d '{"action":"open"}' 2>&1''', timeout=15)
print(r[:400])

print("\n=== /xarm/home response ===")
r = run('''curl -s -X POST http://localhost:8085/xarm/home \
  -H "Content-Type: application/json" \
  -d '{}' 2>&1''', timeout=15)
print(r[:200])

print("\n=== Journal errors ===")
print(run("journalctl -u neurolinux-agent --no-pager -n 40 -o cat 2>&1 | grep -A3 'Error\\|Exception\\|500' | tail -30"))

# Read relevant sections of agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

print("\n=== /xarm/move endpoint ===")
idx = agent.find('"/xarm/move"')
if idx > 0:
    end = agent.find('\n\n\n@app', idx)
    if end < 0: end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
    print(blk[:500])

print("\n=== /xarm/gripper endpoint ===")
idx = agent.find('"/xarm/gripper"')
if idx > 0:
    end = agent.find('\n\n\n@app', idx)
    if end < 0: end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
    print(blk[:500])

print("\n=== /xarm/home endpoint ===")
idx = agent.find('"/xarm/home"')
if idx > 0:
    end = agent.find('\n\n\n@app', idx)
    if end < 0: end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
    print(blk[:400])

# Check for arm_move_safe (old function from v3 that may no longer exist)
print(f"\n'arm_move_safe' in agent: {'arm_move_safe' in agent}")
print(f"'xarm_do' in agent: {'xarm_do' in agent}")
print(f"'async def arm_move_safe': {'async def arm_move_safe' in agent}")

# Check NIS routing for 'hello what is a robot arm'
print("\n=== NIS routing check ===")
r = run('''curl -s -X POST http://localhost:8085/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"hello what is a robot arm","session":"debug"}' 2>&1''', timeout=25)
print(r[:500])

# Check 'help' in handle_chat
print("\n=== 'what can you do' check ===")
r = run('''curl -s -X POST http://localhost:8085/agent/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"what can you do","session":"debug"}' 2>&1''', timeout=20)
print(r[:300])

sftp.close()
ssh.close()
