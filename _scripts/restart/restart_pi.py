"""Restart Pi agent and nis-protocol, then verify."""
import paramiko, time, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, banner_timeout=30, look_for_keys=False, allow_agent=False)

def run(cmd, t=15):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode('utf-8', errors='replace').strip()

print('[1] Kill hung processes...')
print(run('pkill -9 -f neurolinux_agent 2>/dev/null || true'))
print(run('pkill -9 -f "python.*main_pi" 2>/dev/null || true'))
time.sleep(2)

print('[2] Restart neurolinux-agent...')
r = run('echo neurolinux | sudo -S systemctl restart neurolinux-agent 2>&1')
print(r or 'restart sent')
time.sleep(3)

print('[3] Restart nis-protocol...')
r = run('echo neurolinux | sudo -S systemctl restart nis-protocol 2>&1')
print(r or 'restart sent')
time.sleep(10)

print('[4] Status...')
print(run('systemctl is-active neurolinux-agent nis-protocol 2>/dev/null'))

print('[5] Port check...')
print(run('ss -tlnp 2>/dev/null | grep -E "8085|8000" | head -5'))

c.close()
print('\nDone - wait 10s then test health')
