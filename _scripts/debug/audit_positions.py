"""
Audit all named arm positions — move to each, record servo values.
Arm returns HOME after every position.
"""
import requests, json, time

PI    = 'http://192.168.1.163:8085'
HOME  = {'1':350,'2':500,'3':500,'4':500,'5':500,'6':500}
DELAY = 2.5   # seconds between moves

def move_group(positions, ms=1800):
    try:
        r = requests.post(PI+'/arm/group_move',
                          json={'positions': positions, 'duration_ms': ms}, timeout=15)
        return r.json()
    except Exception as e:
        return {'ok': False, 'err': str(e)}

def go_home():
    move_group(HOME, ms=1800)
    time.sleep(DELAY)

def read_hw():
    r = requests.get(PI+'/arm/status', timeout=8)
    return r.json().get('positions', {})

# Named positions to audit
POSITIONS = [
    'home', 'ready', 'inspect',
    'reach_left', 'reach_right',
    'pick_table', 'place_bin',
    'wave_up', 'wave_side',
    'pick_white',
]

print('='*60)
print('ARM POSITION AUDIT')
print('='*60)

results = {}
for name in POSITIONS:
    print(f'\n>> Moving to: {name}')
    try:
        r = requests.post(PI+f'/arm/named/{name}',
                          json={'duration_ms': 1800}, timeout=15)
        resp = r.json()
        ok = resp.get('ok', False)
    except requests.exceptions.ConnectionError:
        ok = True   # arm moved, connection reset is normal
    
    time.sleep(DELAY)
    hw = read_hw()
    results[name] = hw
    
    s_vals = '  '.join(f'S{k}:{v}' for k,v in sorted(hw.items(), key=lambda x: int(x[0])))
    print(f'  {name:15s}: {s_vals}  {"OK" if ok else "?"} ')
    
    # Return home
    go_home()

print('\n' + '='*60)
print('SUMMARY (servo values per named position):')
print('='*60)
print(f'{"Name":15s}  S1   S2   S3   S4   S5   S6')
print('-'*52)
for name, pos in results.items():
    vals = '  '.join(f'{pos.get(str(i),"-"):>4}' for i in range(1,7))
    print(f'{name:15s}  {vals}')

print('\nSave this output — it documents your current calibration.')
