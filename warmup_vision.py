#!/usr/bin/env python3
"""Warm up YOLO model on Pi by sending a real detect request."""
import paramiko, io

HOST = "neurolinux.local"
USER = "pi"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=15)

def run(cmd, timeout=60):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out, err

print("Warming up YOLO model (first load ~10-30s on Pi)...")
script = r"""
import urllib.request, json, io, sys
try:
    from PIL import Image as _PIL
    buf = io.BytesIO()
    _PIL.new('RGB', (64, 64), color=(128, 128, 128)).save(buf, format='JPEG')
    img_bytes = buf.getvalue()
except Exception as e:
    print('PIL error:', e); sys.exit(1)

boundary = b'----boundary1234'
body = (
    b'--' + boundary + b'\r\n'
    b'Content-Disposition: form-data; name="file"; filename="test.jpg"\r\n'
    b'Content-Type: image/jpeg\r\n\r\n'
    + img_bytes +
    b'\r\n--' + boundary + b'--\r\n'
)
req = urllib.request.Request(
    'http://127.0.0.1:8001/detect',
    data=body,
    headers={'Content-Type': 'multipart/form-data; boundary=----boundary1234'},
    method='POST'
)
try:
    resp = urllib.request.urlopen(req, timeout=60)
    d = json.loads(resp.read())
    print('YOLO OK - detections:', len(d.get('detections', [])),
          'model:', d.get('model'), 'time_ms:', d.get('inference_time_ms'))
except Exception as e:
    print('detect error:', e)
"""
out, err = run(f"python3 -c '{script}'", timeout=90)
print(" ", out if out else "(no output)")
if err and "error" in err.lower():
    print("  err:", err[:200])

print()
print("Checking model_loaded after warmup...")
out, _ = run("curl -s http://127.0.0.1:8001/health")
print(" ", out)

c.close()
