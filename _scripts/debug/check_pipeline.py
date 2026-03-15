import requests, json

PI     = 'http://192.168.1.163:8085'
NIS_PI = 'http://192.168.1.163:8000'
H100   = 'http://192.168.1.160:8100'

print('=== CONNECTIVITY CHECK ===')

# 1. Pi Agent
try:
    r = requests.get(PI+'/health', timeout=5)
    d = r.json()
    print(f'Pi Agent (8085):  OK  xarm={d.get("xarm")}  camera={d.get("camera")}  sim={d.get("xarm_simulation")}')
except Exception as e:
    print(f'Pi Agent (8085):  OFFLINE - {e}')

# 2. NIS Pi (port 8000)
try:
    r = requests.get(NIS_PI+'/health', timeout=5)
    print(f'NIS Pi   (8000):  OK - {r.json().get("status")}')
except Exception as e:
    print(f'NIS Pi   (8000):  OFFLINE - {e}')

# 3. H100 relay
try:
    r = requests.get(H100+'/health', timeout=5)
    print(f'H100 Relay(8100): OK - {r.json()}')
except Exception as e:
    print(f'H100 Relay(8100): OFFLINE - {e}')

print('\n=== CAMERA SNAPSHOT ===')
try:
    r = requests.get(PI+'/camera/snapshot', timeout=10)
    data = r.json()
    img = data.get('image_base64', data.get('image_b64', ''))
    size = len(img)
    print(f'Status: {data.get("status","?")}  image_size={size} chars')
    if size > 1000:
        print('Camera: WORKING - valid image data')
    else:
        print('Camera: WARNING - image too small')
        print('Full response:', data)
except Exception as e:
    print(f'Camera snapshot: ERROR - {e}')

print('\n=== NIS DEMO ENDPOINT ===')
try:
    r = requests.get(NIS_PI+'/health', timeout=5)
    print('NIS Pi health:', r.json())
except Exception as e:
    print('NIS Pi unreachable:', e)
