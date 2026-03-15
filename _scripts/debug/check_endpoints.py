import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)
def run(cmd, t=12):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', errors='replace').strip()

# Find all @app routes
print('[ALL ROUTES in agent]')
print(run('grep -n "@app\." /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -60'))

print()
print('[XARM CLASS METHODS]')
print(run('grep -n "def " /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -50'))

print()
print('[ACTION GROUP / HID COMMANDS]')
print(run('grep -n "action_group\|run_group\|offline\|0x60\|0x61\|SERVO_ACTION" /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -20'))

c.close()
