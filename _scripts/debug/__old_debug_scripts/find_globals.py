"""Find actual global variable names in agent."""
import paramiko, time, sys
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

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Find the SessionManager instantiation
for kw in ['= SessionManager(', 'SessionManager(']:
    idx = agent.find(kw)
    if idx > 0:
        # Get the variable name before =
        line_start = agent.rfind('\n', 0, idx) + 1
        print(f"SessionManager instantiation: {agent[line_start:idx+50]}")

# Find _servo_state assignment (the dict definition)
for kw in ['_servo_state = {', '_servo_state={']:
    idx = agent.find(kw)
    if idx > 0:
        line = agent[idx:idx+100]
        print(f"_servo_state def: {line}")
        break

# Find PRESETS
for kw in ['PRESETS = {', 'PRESETS={']:
    idx = agent.find(kw)
    if idx > 0:
        print(f"PRESETS: {agent[idx:idx+300]}")
        break
    else:
        print(f"PRESETS not found with '{kw}'")

# Find get_servo_state function
gss_idx = agent.find('def get_servo_state')
if gss_idx > 0:
    print(f"get_servo_state: {agent[gss_idx:gss_idx+200]}")
else:
    print("get_servo_state NOT FOUND")

# Print lines 200-280 (global vars area)
lines = agent.split('\n')
print("\n=== Lines 200-280 (globals) ===")
for i, line in enumerate(lines[199:280], start=200):
    if any(kw in line for kw in ['_servo', 'PRESETS', 'session', 'recording', '_saved']):
        print(f"  {i}: {line}")

sftp.close()
ssh.close()
