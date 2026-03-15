import urllib.request, json

NIS = 'http://192.168.1.163:8000'
def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# What routes are loaded
print('=== loaded route modules ===')
print(shell('sed -n "450,480p" /opt/nis-protocol/main_pi.py'))

# Check if routes/unified.py or routes/core.py has a competing /chat
print('\n=== /chat in routes/unified.py ===')
print(shell('grep -n "post.*chat\|chat.*post\|def chat" /opt/nis-protocol/routes/unified.py 2>/dev/null | head -10'))

print('\n=== /chat in routes/core.py ===')
print(shell('grep -n "post.*chat\|chat.*post\|def chat" /opt/nis-protocol/routes/core.py 2>/dev/null | head -10'))

# Check the openapi routes to see what /chat maps to
print('\n=== /openapi routes for /chat ===')
data = json.dumps({'message': 'test'}).encode()
r = urllib.request.urlopen('http://192.168.1.163:8000/openapi.json', timeout=5)
spec = json.loads(r.read())
chat_paths = {k: v for k, v in spec.get('paths', {}).items() if 'chat' in k.lower()}
for path, methods in chat_paths.items():
    print(f'  {path}: {list(methods.keys())}')
