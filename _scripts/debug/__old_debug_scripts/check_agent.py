import paramiko
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

_, o, _ = ssh.exec_command('systemctl is-active neurolinux-agent')
print('agent status:', o.read().decode().strip())

_, o, _ = ssh.exec_command('journalctl -u neurolinux-agent --no-pager -n 20 2>/dev/null')
print('logs:', o.read().decode(errors='replace').strip()[:800])

_, o, _ = ssh.exec_command('ss -tlnp 2>/dev/null')
ports = o.read().decode().strip()
for line in ports.splitlines():
    if any(p in line for p in ['8080','8085','8009','3000','6379']):
        print('PORT:', line)

_, o, _ = ssh.exec_command('cat /opt/neurolinux/neurolinux_agent.py | head -5')
print('agent file:', o.read().decode().strip()[:100])

ssh.close()
