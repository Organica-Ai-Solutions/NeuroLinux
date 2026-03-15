"""Verify v4 features + patch offline status endpoint to return kb_topics."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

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

# Verify skills endpoint now has commands
skills = get('/skills')
print("Skills loaded:")
for s in skills.get('skills', []):
    print(f"  {s.get('name','?')} — cmds: {s.get('commands',[])} — desc: {s.get('description','?')[:60]}")

# Verify offline status 
offline = get('/offline/status')
print(f"\nOffline status: {offline}")

# Check if kb_topics is in offline_llm.py
with sftp.open('/opt/neurolinux/offline_llm.py', 'r') as f:
    ollama_py = f.read().decode('utf-8', errors='replace')

print(f"\noffline_llm.py has kb_topics: {'kb_topics' in ollama_py}")
print(f"offline_llm.py get_offline_status defined: {'get_offline_status' in ollama_py}")

# Patch offline status to return kb_topics if missing
if 'kb_topics' not in ollama_py and 'ROBOTICS_KB' in ollama_py:
    # Find get_offline_status function and update its return
    old_ret = '"kb_entries": len(ROBOTICS_KB)'
    new_ret = '"kb_entries": len(ROBOTICS_KB), "kb_topics": list(ROBOTICS_KB.keys())'
    if old_ret in ollama_py:
        ollama_py = ollama_py.replace(old_ret, new_ret)
        with sftp.open('/opt/neurolinux/offline_llm.py', 'w') as f:
            f.write(ollama_py)
        print("Patched offline_llm.py to include kb_topics ✓")

# Check heartbeat broadcast in agent to ensure it includes temp properly
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent_py = f.read().decode('utf-8', errors='replace')

# Look for heartbeat broadcast
hb_idx = agent_py.find('"heartbeat"')
if hb_idx > 0:
    hb_chunk = agent_py[max(0,hb_idx-200):hb_idx+400]
    print(f"\nHeartbeat chunk:\n{hb_chunk[:400]}")

# Check the sessions endpoint
sess = get('/sessions')
print(f"\nSessions: {sess}")

# Check xarm/positions
pos = get('/xarm/positions')
print(f"\nxArm positions: {pos}")

# Check xarm/presets  
presets = get('/xarm/presets')
print(f"\nPresets: {list(presets.get('presets',{}).keys())}")

# Restart if patched
run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(6)
print(f"\nAgent status: {run('systemctl is-active neurolinux-agent')}")
offline2 = get('/offline/status')
print(f"Offline status after patch: kb_topics in response: {'kb_topics' in str(offline2)}")

sftp.close()
ssh.close()
