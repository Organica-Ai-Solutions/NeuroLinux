"""Upload _pi_patcher_chat.py to Pi, run it, restart NIS, smoke test."""
import urllib.request, json, base64, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=20):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# Read local patcher
with open(r'C:\Users\DiegoTorres\Desktop\_pi_patcher_chat.py', 'r', encoding='utf-8') as f:
    patcher_src = f.read()

b64 = base64.b64encode(patcher_src.encode('utf-8')).decode()
chunks = [b64[i:i+1500] for i in range(0, len(b64), 1500)]
print(f'Uploading patcher ({len(chunks)} chunks, {len(patcher_src)} bytes)...')
shell('rm -f /tmp/patcher_chat.b64')
for i, chunk in enumerate(chunks):
    shell(f'echo -n "{chunk}" >> /tmp/patcher_chat.b64')
    if (i+1) % 20 == 0:
        print(f'  {i+1}/{len(chunks)}')
shell('base64 -d /tmp/patcher_chat.b64 > /tmp/patcher_chat.py')

print('Running patcher on Pi...')
out = shell('python3 /tmp/patcher_chat.py 2>&1', timeout=30)
print('Output:', out)

if 'WRITTEN OK' in out:
    print('\nRestarting NIS...')
    pid = shell('systemctl show nis-protocol -p MainPID --value')
    if pid and pid.isdigit() and pid != '0':
        shell('kill -9 ' + pid)
    for i in range(20):
        time.sleep(3)
        try:
            urllib.request.urlopen('http://192.168.1.163:8000/health', timeout=4)
            print(f'NIS UP after {(i+1)*3}s')
            break
        except:
            print(f'  {(i+1)*3}s waiting...')

    time.sleep(2)
    # Smoke test 1: general chat with history
    payload = json.dumps({
        'message': 'do it',
        'conversation_history': [
            {'role': 'user', 'content': 'pick up the yellow lighter'},
            {'role': 'assistant', 'content': 'xArm pick executed — arm moved to pick position.'}
        ]
    }).encode()
    req2 = urllib.request.Request('http://192.168.1.163:8000/chat', data=payload,
                                   headers={'Content-Type':'application/json'})
    try:
        resp = json.loads(urllib.request.urlopen(req2, timeout=30).read())
        print('\nSmoke test (do it -> should be xarm):')
        print('  intent  :', resp.get('intent'))
        print('  command :', resp.get('command'))
        print('  provider:', resp.get('provider'))
        print('  response:', resp.get('response','')[:150])
    except Exception as e:
        print('Smoke test error:', e)

    # Smoke test 2: what is NIS Protocol (should have sys_prompt context)
    payload2 = json.dumps({'message': 'what is NIS Protocol?'}).encode()
    req3 = urllib.request.Request('http://192.168.1.163:8000/chat', data=payload2,
                                   headers={'Content-Type':'application/json'})
    try:
        resp2 = json.loads(urllib.request.urlopen(req3, timeout=30).read())
        print('\nSmoke test 2 (NIS identity):')
        print('  provider:', resp2.get('provider'))
        print('  response:', resp2.get('response','')[:300])
    except Exception as e:
        print('Smoke test 2 error:', e)
else:
    print('PATCH FAILED')
