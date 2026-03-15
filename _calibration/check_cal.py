import urllib.request, json, time

for i in range(20):
    time.sleep(3)
    r = urllib.request.urlopen('http://192.168.1.163:8000/calibration/status', timeout=8)
    d = json.loads(r.read())
    status = d.get('status','?')
    positions = d.get('positions', {})
    live = sum(1 for p in positions.values() if p.get('source') == 'live')
    total = len(positions)
    print(f'  [{i*3:3}s] status={status}  live={live}/{total}')
    if status == 'complete':
        print()
        for name, p in positions.items():
            src = p.get('source','?')
            flag = 'LIVE    ' if src == 'live' else 'fallback'
            cx, cy = p.get('cx', 0), p.get('cy', 0)
            zone = p.get('zone', '')
            print(f'  {flag}  {name:15}  [{cx:4},{cy:3}]  {zone}')
        break
