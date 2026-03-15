"""Restart NIS via /system/shell kill — systemd will auto-restart it."""
import urllib.request, json, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=12):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()
    except Exception as e:
        return f'ERROR: {e}'

# Get PID and kill — systemd RestartAlways will bring it back
pid = shell('systemctl show nis-protocol -p MainPID --value')
print(f'Current NIS PID: {pid}')

# Kill the process — systemd will restart with updated .env
if pid and pid.isdigit() and pid != '0':
    result = shell(f'kill -15 {pid}')
    print(f'kill -15: {result or "sent"}')
    time.sleep(2)
    # If still up, force kill
    pid2 = shell('systemctl show nis-protocol -p MainPID --value')
    if pid2 == pid:
        shell(f'kill -9 {pid}')
        print('kill -9 sent')

print('Waiting for NIS to restart...')
for i in range(25):
    time.sleep(3)
    try:
        r = urllib.request.urlopen(NIS + '/health', timeout=4)
        print(f'NIS UP after {(i+1)*3}s')
        d = json.loads(r.read())
        print('  health:', d.get('status'))
        break
    except Exception as e:
        print(f'  {(i+1)*3}s... ({str(e)[:40]})')

time.sleep(2)

# Verify H100 env in new process
def shell2(cmd, timeout=12):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()

pid_new = shell2('systemctl show nis-protocol -p MainPID --value')
print(f'New NIS PID: {pid_new}')
env = shell2(f'cat /proc/{pid_new}/environ 2>/dev/null | tr "\\0" "\\n" | grep H100')
print('H100 env in new process:')
for line in env.splitlines():
    print(' ', line)

# cookoff/status
print()
print('=== cookoff/status ===')
r2 = urllib.request.urlopen(NIS + '/cookoff/status', timeout=10)
d2 = json.loads(r2.read())
for svc, info in d2.get('h100_services', {}).items():
    print(f'  {svc}: healthy={info.get("healthy")}', info.get('error','') or '')
