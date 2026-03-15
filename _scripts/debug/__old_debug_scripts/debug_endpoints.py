"""Debug the failing endpoints by reading relevant agent code sections."""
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

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Find session manager 
for kw in ['session_manager', 'SessionManager', '_sessions', 'session_store']:
    idx = agent.find(kw)
    if idx > 0:
        print(f"Found '{kw}' at line {agent[:idx].count(chr(10))+1}")
        print(agent[max(0,idx-100):idx+200])
        print("---")

# Find existing /sessions endpoint
sess_idx = agent.find('"/sessions"')
if sess_idx > 0:
    print(f"\nExisting /sessions at line {agent[:sess_idx].count(chr(10))+1}")
    end = agent.find('\n\n@app', sess_idx+10)
    print(agent[agent.rfind('\n@app',0,sess_idx)+1:end])

# Find /xarm/positions
pos_idx = agent.find('"/xarm/positions"')
if pos_idx > 0:
    print(f"\n/xarm/positions at line {agent[:pos_idx].count(chr(10))+1}")
    end = agent.find('\n\n@app', pos_idx+10)
    print(agent[agent.rfind('\n@app',0,pos_idx)+1:end])

# Find /xarm/presets
pre_idx = agent.find('"/xarm/presets"')
if pre_idx > 0:
    print(f"\n/xarm/presets at line {agent[:pre_idx].count(chr(10))+1}")
    end = agent.find('\n\n@app', pre_idx+10)
    print(agent[agent.rfind('\n@app',0,pre_idx)+1:end])

# Find _servo_state
ss_idx = agent.find('_servo_state')
if ss_idx > 0:
    print(f"\n_servo_state at line {agent[:ss_idx].count(chr(10))+1}")
    print(agent[ss_idx:ss_idx+200])

# Find PRESETS
pr_idx = agent.find('PRESETS = {')
if pr_idx > 0:
    print(f"\nPRESETS at line {agent[:pr_idx].count(chr(10))+1}")
    print(agent[pr_idx:pr_idx+200])

# Check journal for specific errors
print("\nJournal errors:")
print(run("journalctl -u neurolinux-agent --no-pager -n 30 -o cat 2>&1 | grep -i 'error\\|exception\\|traceback' | tail -15"))

sftp.close()
ssh.close()
