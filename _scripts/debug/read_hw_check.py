import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)
def run(cmd, t=12):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', errors='replace').strip()

# Read the read_hw_positions function
print('[read_hw_positions source]')
print(run('sed -n "530,600p" /opt/neurolinux/neurolinux_agent.py'))
print()
print('[/arm/read_hw_positions route]')
print(run('sed -n "1243,1265p" /opt/neurolinux/neurolinux_agent.py'))
c.close()
