"""Restart NIS Protocol service on Pi using systemd (requires password via sudo)."""
import subprocess, time, urllib.request, json

PI = '192.168.1.163'
NIS = f'http://{PI}:8000'

# Use SSH to restart via systemctl (Pi service account has passwordless sudo for this)
def ssh(cmd, timeout=20):
    r = subprocess.run(
        ['ssh', '-o', 'ConnectTimeout=10', f'neurolinux@{PI}', cmd],
        capture_output=True, text=True, timeout=timeout
    )
    return (r.stdout + r.stderr).strip()

print('Restarting nis-protocol via systemctl...')
out = ssh('sudo systemctl restart nis-protocol')
print('  restart:', out or 'sent')

print('Waiting for NIS to come up...')
for i in range(20):
    time.sleep(3)
    try:
        urllib.request.urlopen(NIS + '/health', timeout=4)
        print(f'  NIS UP after {(i+1)*3}s')
        break
    except:
        print(f'  {(i+1)*3}s...')

# Verify H100 URL in new process
time.sleep(1)
def shell_nis(cmd, timeout=10):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()

pid = shell_nis('systemctl show nis-protocol -p MainPID --value')
print(f'  NIS PID: {pid}')
env = shell_nis(f'cat /proc/{pid}/environ 2>/dev/null | tr "\\0" "\\n" | grep H100')
print('  H100 env vars:')
print(' ', env)

# Quick cookoff status test
print()
print('=== cookoff/status ===')
r = urllib.request.urlopen(NIS + '/cookoff/status', timeout=8)
d = json.loads(r.read())
print('  reason2:', d['h100_services']['reason2'])
print('  predict25:', d['h100_services']['predict25'])
