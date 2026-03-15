import urllib.request, json

NIS = 'http://192.168.1.163:8000'
def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

# Check all /chat POST routes registered
print('=== /chat route in main_pi.py ===')
print(shell('grep -n "app.post.*chat\|router.*chat\|include_router" /opt/nis-protocol/main_pi.py | head -20'))

# Check if routes/chat.py is included and what prefix it uses
print('\n=== routes inclusion ===')
print(shell('grep -n "include_router\|from routes\|import.*routes" /opt/nis-protocol/main_pi.py | head -20'))

# Show what the actual response dict looks like at the return point
print('\n=== return block at line 995-1010 ===')
print(shell('sed -n "993,1012p" /opt/nis-protocol/main_pi.py'))

# Test with intent=chat explicitly
print('\n=== detect intent for "hey" ===')
print(shell('python3 -c "import sys; sys.path.insert(0, \'/opt/nis-protocol\'); from main_pi import _detect_intent; print(_detect_intent(\'hey who are you\'))"'))
