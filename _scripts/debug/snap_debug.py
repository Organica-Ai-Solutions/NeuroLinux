import urllib.request, json, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
PI = 'http://192.168.1.163:8085'

# Get ALL keys in snapshot response
r = json.loads(urllib.request.urlopen(PI+'/camera/snapshot', timeout=15).read())
print('[snapshot ALL keys]')
for k, v in r.items():
    if isinstance(v, str) and len(v) > 80:
        print(f'  {k}: <string len={len(v)}>')
    else:
        print(f'  {k}: {repr(v)[:120]}')

# Try camera/view
print()
print('[camera/view keys]')
try:
    r2 = json.loads(urllib.request.urlopen(PI+'/camera/view', timeout=15).read())
    for k, v in r2.items():
        if isinstance(v, str) and len(v) > 80:
            print(f'  {k}: <string len={len(v)}>')
        else:
            print(f'  {k}: {repr(v)[:120]}')
except Exception as e:
    print('view error:', e)
