"""
Fix Pi .env: update H100 URLs from :8101/:8102/:8103 → :8100/:8200/:8300
(the actual ports the H100 launch_servers.sh binds to)
"""
import urllib.request, json, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()

# Read current .env
print('=== Current H100 lines in .env ===')
current = shell('grep H100 /opt/nis-protocol/.env')
print(current)

# Patch: replace wrong ports with correct ones
# H100_REASON_URL  :8101 → :8100
# H100_PREDICT_URL :8102 → :8200
# H100_TRANSFER_URL:8103 → :8300
# H100_ORCH_URL    :8104 → :8400
patches = [
    ("H100_REASON_URL=http://192.168.1.160:8101",
     "H100_REASON_URL=http://192.168.1.160:8100"),
    ("H100_PREDICT_URL=http://192.168.1.160:8102",
     "H100_PREDICT_URL=http://192.168.1.160:8200"),
    ("H100_TRANSFER_URL=http://192.168.1.160:8103",
     "H100_TRANSFER_URL=http://192.168.1.160:8300"),
    ("H100_ORCH_URL=http://192.168.1.160:8104",
     "H100_ORCH_URL=http://192.168.1.160:8400"),
]

for old, new in patches:
    old_escaped = old.replace('/', '\\/').replace('.', '\\.').replace(':', '\\:')
    new_escaped = new.replace('/', '\\/').replace('.', '\\.').replace(':', '\\:')
    out = shell(f"sed -i 's/{old_escaped}/{new_escaped}/g' /opt/nis-protocol/.env")
    print(f"  patch '{old}' -> '{new}': {out or 'ok'}")

print()
print('=== Updated H100 lines ===')
updated = shell('grep H100 /opt/nis-protocol/.env')
print(updated)

# Restart NIS to pick up new env
print()
print('Restarting NIS...')
pid = shell('systemctl show nis-protocol -p MainPID --value')
if pid and pid.isdigit() and pid != '0':
    shell(f'kill -9 {pid}')

for i in range(20):
    time.sleep(3)
    try:
        urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=4)
        print(f'NIS UP after {(i+1)*3}s')
        break
    except:
        print(f'  {(i+1)*3}s...')

# Verify NIS sees correct H100 URL
time.sleep(1)
print()
print('=== Verifying H100 env in NIS process ===')
pid2 = shell('systemctl show nis-protocol -p MainPID --value')
env_out = shell(f'cat /proc/{pid2}/environ 2>/dev/null | tr "\\0" "\\n" | grep H100')
print(env_out)
