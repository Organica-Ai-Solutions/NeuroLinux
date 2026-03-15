"""
fix_camera2.py — Diagnose and fix camera on Pi, then restart agent.
"""
import paramiko, sys, base64, urllib.request, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=15, banner_timeout=25, look_for_keys=False, allow_agent=False)
def run(cmd, t=20):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode('utf-8', 'replace').strip()

PI = 'http://192.168.1.163:8085'

# Test cv2 directly
test_script = """
import cv2, time
results = {}
for idx in [0, 1]:
    cap = cv2.VideoCapture(idx)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        time.sleep(0.5)
        ret, frame = cap.read()
        results[f'video{idx}'] = {
            'open': True,
            'read': ret,
            'shape': list(frame.shape) if ret and frame is not None else None
        }
        cap.release()
    else:
        results[f'video{idx}'] = {'open': False}
import json
print(json.dumps(results))
"""
b64 = base64.b64encode(test_script.encode()).decode()
print('[cv2 direct test]')
out = run(f"echo '{b64}' | base64 -d | python3 2>&1")
print(out)

# Check what video device the agent uses
print()
print('[agent camera device setting]')
print(run("grep -n 'video\\|VideoCapture\\|camera_device\\|cam_device\\|CAM' /opt/neurolinux/neurolinux_agent.py | head -20 2>&1"))

# Check camera group
print()
print('[neurolinux user groups]')
print(run('id neurolinux 2>&1'))
print(run('ls -la /dev/video0 2>&1'))

# Check if there's a camera reinit endpoint
print()
print('[camera endpoints in agent]')
print(run("grep -n 'camera\\|snapshot\\|reinit\\|cam_' /opt/neurolinux/neurolinux_agent.py | grep '@app' | head -10"))

# Try camera reinit via API
print()
print('[API reinit attempt]')
for path in ['/camera/reinit', '/camera/reset', '/camera/warmup', '/camera/open']:
    try:
        req = urllib.request.Request(PI+path,
                                     data=json.dumps({}).encode(),
                                     headers={'Content-Type': 'application/json'})
        r = json.loads(urllib.request.urlopen(req, timeout=8).read())
        print(f'{path}: {r}')
    except Exception as e:
        print(f'{path}: {type(e).__name__}: {str(e)[:50]}')

c.close()
