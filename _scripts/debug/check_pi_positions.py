import paramiko, sys, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)
def run(cmd, t=12):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', 'replace').strip()

# Get journal logs from the crash
print('[CRASH LOGS]')
print(run('journalctl -u neurolinux-agent -n 30 --no-pager 2>&1'))
print()
# Check if agent is running
print('[SERVICE STATUS]')
print(run('systemctl is-active neurolinux-agent'))
c.close()
