import urllib.request, json, base64, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=20):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d,
                                 headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

with open(r'C:\Users\DiegoTorres\Desktop\_pi_identity_patcher2.py', 'r', encoding='utf-8') as f:
    src = f.read()

b64 = base64.b64encode(src.encode('utf-8')).decode()
chunks = [b64[i:i+1500] for i in range(0, len(b64), 1500)]
print(f'Uploading ({len(chunks)} chunks)...')
shell('rm -f /tmp/idp2.b64')
for chunk in chunks:
    shell(f'echo -n "{chunk}" >> /tmp/idp2.b64')
shell('base64 -d /tmp/idp2.b64 > /tmp/idp2.py')

shell('cp /opt/nis-protocol/main_pi.py /opt/nis-protocol/main_pi.py.bak4')
out = shell('python3 /tmp/idp2.py', timeout=20)
print('patcher:', out)

if 'PATCHED OK' not in out:
    print('FAILED')
    exit(1)

syntax = shell('python3 -m py_compile /opt/nis-protocol/main_pi.py && echo OK || echo ERR')
print('syntax:', syntax)

if 'ERR' in syntax:
    # Show the error line
    err = shell('python3 -m py_compile /opt/nis-protocol/main_pi.py 2>&1 || true')
    print('error:', err)
    shell('cp /opt/nis-protocol/main_pi.py.bak4 /opt/nis-protocol/main_pi.py')
    print('Restored backup')
    exit(1)

# Restart
pid = shell('systemctl show nis-protocol -p MainPID --value')
print('Killing PID:', pid)
if pid and pid.isdigit() and pid != '0':
    shell('kill -9 ' + pid)

print('Waiting for NIS...')
for i in range(20):
    time.sleep(4)
    try:
        r = urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=5)
        h = json.loads(r.read())
        print('UP — providers:', h.get('provider'))
        break
    except:
        print(f'  {i+1}/20...')

time.sleep(2)
d2 = json.dumps({'message': 'hey who are you?'}).encode()
req2 = urllib.request.Request('http://192.168.1.163:8000/chat', data=d2,
                               headers={'Content-Type':'application/json'})
try:
    resp = json.loads(urllib.request.urlopen(req2, timeout=25).read())
    print('\nprovider:', resp.get('provider'))
    print('real_ai :', resp.get('real_ai'))
    print('response:', resp.get('response','')[:400])
except Exception as e:
    print('test error:', e)
