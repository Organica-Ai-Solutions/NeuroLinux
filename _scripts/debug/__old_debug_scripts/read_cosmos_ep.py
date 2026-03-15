import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')
sftp.close()
ssh.close()

# Find cosmos endpoint
idx = agent.find('/camera/cosmos')
print("cosmos ep at:", idx)
print(agent[idx:idx+2000])
print("\n---\n")
# Also print handle_chat arm section
idx2 = agent.find('"lift"')
if idx2 < 0: idx2 = agent.find("'lift'")
print("lift cmd at:", idx2)
print(agent[max(0,idx2-200):idx2+1000])
