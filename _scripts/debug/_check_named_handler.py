import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)
_, o, _ = c.exec_command('sed -n "1021,1045p" /opt/neurolinux/neurolinux_agent.py', timeout=10)
print(o.read().decode())
c.close()
