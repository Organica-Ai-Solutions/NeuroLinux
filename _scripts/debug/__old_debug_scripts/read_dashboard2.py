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
print("Total length:", len(content))
# Find the xarm/robot section
for kw in ['xarm', 'xArm', 'robot', 'Robot', 'arm', 'servo']:
    idx = content.lower().find(kw.lower())
    if idx >= 0:
        print(f"'{kw}' at {idx}")
        print(content[max(0,idx-50):idx+200])
        print("---")
        break

# Show the tab buttons
idx2 = content.find('tab')
print("\nTab buttons area:")
print(content[idx2:idx2+500])

# Show all tab IDs
import re
tabs = re.findall(r'panel\w+|tab\w+', content[:3000])
print("\nTab/panel IDs found:", set(tabs))
