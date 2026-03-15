"""Restart NIS on Pi via SSH using the awesome-gpu-name proxy (which has Pi access)."""
import subprocess, time, urllib.request

PI = '192.168.1.163'

def h100_ssh(cmd, timeout=25):
    r = subprocess.run(
        ['ssh', '-o', 'ConnectTimeout=10', 'awesome-gpu-name', cmd],
        capture_output=True, text=True, timeout=timeout
    )
    return (r.stdout + r.stderr).strip()

def nis_up():
    try:
        urllib.request.urlopen(f'http://{PI}:8000/health', timeout=4)
        return True
    except:
        return False

print('NIS status:', 'UP' if nis_up() else 'DOWN')

# Try restarting NIS via Pi SSH through H100
print('Trying SSH Pi via H100...')
# H100 can reach Pi at 192.168.1.163
result = h100_ssh(f'ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no neurolinux@{PI} "sudo systemctl restart nis-protocol 2>&1 | head -3 ; sleep 2 ; systemctl is-active nis-protocol"')
print('SSH result:', result)

# If that fails, try killing via run_nis.py directly from H100
if 'active' not in result:
    print('Trying to start NIS via run_nis.py from H100...')
    result2 = h100_ssh(f'ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no neurolinux@{PI} "cd /opt/nis-protocol && nohup python3 run_nis.py > /tmp/nis_restart.log 2>&1 & echo STARTED"')
    print('run_nis result:', result2)

print('Waiting for NIS...')
for i in range(20):
    time.sleep(3)
    if nis_up():
        print(f'NIS UP after {(i+1)*3}s')
        break
    print(f'  {(i+1)*3}s...')
else:
    print('NIS still down')
