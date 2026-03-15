import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    content = f.read().decode('utf-8', errors='replace')
sftp.close()
ssh.close()

# Find arm JS functions
idx = content.find('function armAll')
print("function armAll at:", idx)
print(content[idx:idx+4000])
