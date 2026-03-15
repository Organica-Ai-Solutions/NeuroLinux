import urllib.request, json

NIS = 'http://192.168.1.163:8000'

def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS+'/system/shell', data=d, headers={'Content-Type':'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output','').strip()

print("=== ChatRequest model (lines 65-90) ===")
print(shell("sed -n '65,90p' /opt/nis-protocol/main_pi.py"))

print("\n=== REST /chat endpoint (lines 874-1015) ===")
print(shell("sed -n '874,1015p' /opt/nis-protocol/main_pi.py"))
