import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

for f in ['agents_coms.md', 'msg_to_pi_agent.md', 'msg_from_pi_agent.md']:
    _, o, _ = c.exec_command(f'cat ~/Desktop/{f}', timeout=8)
    content = o.read().decode()
    print(f'\n{"="*60}')
    print(f'FILE: {f}  ({len(content)} chars)')
    print('='*60)
    print(content)

c.close()
