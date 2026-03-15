import paramiko

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

# Read the panel file
_, stdout, _ = ssh.exec_command('cat /opt/neurolinux/neurolinux-panel.py')
content = stdout.read().decode()

lines = content.splitlines()

# Find and print problematic lines around 878-895
print("=== Lines 875-895 ===")
for i, line in enumerate(lines[874:895], 875):
    print(f"{i}: {repr(line)}")

ssh.close()
