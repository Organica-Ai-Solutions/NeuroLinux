"""Find where NIS Protocol loads env vars on Pi, add H100_REASON_URL."""
import urllib.request, json

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=12):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()

print('=== systemd env files ===')
print(shell('systemctl show nis-protocol --property=EnvironmentFiles 2>/dev/null'))

print()
print('=== systemd unit file location ===')
print(shell('systemctl show nis-protocol --property=FragmentPath 2>/dev/null'))

print()
print('=== files in /opt/nis-protocol ===')
print(shell('ls -la /opt/nis-protocol/'))

print()
print('=== find .env files ===')
print(shell('find /opt/nis-protocol -maxdepth 2 -name "*.env" 2>/dev/null'))

print()
print('=== grep H100 across all env-like files ===')
print(shell('grep -r H100_REASON /opt/nis-protocol 2>/dev/null | head -5'))

print()
print('=== current NIS process environ (H100 var) ===')
pid = shell('systemctl show nis-protocol -p MainPID --value')
print('PID:', pid)
if pid and pid.isdigit() and pid != '0':
    print(shell(f'cat /proc/{pid}/environ 2>/dev/null | tr "\\0" "\\n" | grep H100 || echo "H100 not in environ"'))
