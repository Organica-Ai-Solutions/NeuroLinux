import json, urllib.request

def shell(cmd, timeout=20):
    req = urllib.request.Request(
        'http://192.168.1.163:8000/system/shell',
        data=json.dumps({'cmd': cmd}).encode(),
        headers={'Content-Type': 'application/json'})
    r = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return (r.get('stdout') or r.get('output') or '') + (r.get('stderr') or '')

# Full list of app routes that exist
print("=== App routes ===")
print(shell('ls /opt/neurolinux/neurohub-ui/.next/server/app/'))

print("\n=== standalone structure ===")
print(shell('ls /opt/neurolinux/neurohub-ui/.next/standalone/'))

print("\n=== public files ===")
print(shell('ls /opt/neurolinux/neurohub-ui/public/'))

# Read a compiled page to understand the structure
print("\n=== dashboard page source (rsc) ===")
print(shell('cat /opt/neurolinux/neurohub-ui/.next/server/app/agents.rsc 2>/dev/null | head -30')[:600])

print("\n=== agents html ===")
print(shell('cat /opt/neurolinux/neurohub-ui/.next/server/app/agents.html 2>/dev/null | head -50')[:800])
