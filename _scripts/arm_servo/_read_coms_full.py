import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)
_, o, _ = c.exec_command('cat ~/Desktop/agents_coms.md', timeout=8)
print(o.read().decode())
c.close()
