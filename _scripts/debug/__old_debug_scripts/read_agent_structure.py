"""Read agent structure to understand current state."""
import paramiko, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Save locally
pathlib.Path(r"C:\Users\DiegoTorres\Desktop\current_agent.py").write_text(agent, encoding='utf-8')
print(f"Agent: {len(agent)} chars, {agent.count(chr(10))} lines")

# Print all function/class/endpoint definitions
lines = agent.split('\n')
for i, line in enumerate(lines, start=1):
    stripped = line.strip()
    if (stripped.startswith('def ') or stripped.startswith('async def ') or
        stripped.startswith('@app.') or stripped.startswith('class ') or
        (stripped.startswith('#') and '──' in stripped) or
        any(kw in stripped for kw in ['PRESETS', '_servo_state', 'get_servo_state', '_recording', '_saved_seqs'])):
        print(f"  {i:4}: {line[:100]}")

sftp.close()
ssh.close()
