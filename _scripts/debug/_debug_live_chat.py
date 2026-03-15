"""Test /chat and check NIS logs to see what's happening."""
import urllib.request, json, time

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# Send a chat message
print('Sending chat...')
data = json.dumps({'message': 'hello who are you'}).encode()
req = urllib.request.Request(NIS+'/chat', data=data, headers={'Content-Type':'application/json'})
resp = json.loads(urllib.request.urlopen(req, timeout=30).read())
print('provider:', resp.get('provider'))
print('real_ai :', resp.get('real_ai'))
print('intent  :', resp.get('intent'))
print('response:', resp.get('response','')[:300])
print()

# Check last 30 lines of NIS logs
print('=== NIS journal (last 30 lines) ===')
print(shell('journalctl -u nis-protocol -n 30 --no-pager 2>/dev/null || echo no_journal'))
