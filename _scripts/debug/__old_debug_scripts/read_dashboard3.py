import paramiko, sys, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    content = f.read().decode('utf-8', errors='replace')
sftp.close()
ssh.close()

# Find all panel/tab IDs
panels = re.findall(r'id="(panel\w+)"', content)
tabs = re.findall(r'switchTab\([\'"](\w+)', content)
print("Panels:", panels)
print("Tabs:", tabs)

# Find the robot/arm tab area
idx = content.find("Robot")
if idx < 0: idx = content.find("robot")
print("\n'Robot' area:")
print(content[max(0,idx-100):idx+500])
