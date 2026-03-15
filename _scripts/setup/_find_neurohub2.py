import json, urllib.request

def shell(cmd, timeout=15):
    req = urllib.request.Request(
        'http://192.168.1.163:8000/system/shell',
        data=json.dumps({'cmd': cmd}).encode(),
        headers={'Content-Type': 'application/json'})
    r = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return (r.get('stdout') or r.get('output') or '') + (r.get('stderr') or '')

cmds = [
    'ls /opt/neurolinux/neurohub-ui/',
    'ls /opt/neurolinux/neurohub-ui/src/ 2>/dev/null || ls /opt/neurolinux/neurohub-ui/app/ 2>/dev/null || echo no_src',
    'find /opt/neurolinux/neurohub-ui -maxdepth 4 -name "*.tsx" 2>/dev/null | grep -v node_modules | grep -v ".next" | head -40',
    'find /opt/neurolinux/neurohub-ui -maxdepth 4 -name "*.ts" 2>/dev/null | grep -v node_modules | grep -v ".next" | head -20',
    'find /opt/neurolinux/neurohub-ui -maxdepth 4 -name "*.jsx" 2>/dev/null | grep -v node_modules | grep -v ".next" | head -20',
    'find /opt/neurolinux/neurohub-ui -maxdepth 4 -name "*.js" 2>/dev/null | grep -v node_modules | grep -v ".next" | head -20',
    'ls /opt/neurolinux/neurohub-ui/.next/server/app/ 2>/dev/null | head -20',
    'ls /opt/neurolinux/neurohub-ui/.next/server/pages/ 2>/dev/null | head -20',
]

for cmd in cmds:
    out = shell(cmd)
    print(f'\n$ {cmd}')
    print(out[:800] if out.strip() else '(no output)')
