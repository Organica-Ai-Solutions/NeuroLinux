#!/usr/bin/env python3
"""Verify all Pi services and run end-to-end Cosmos test."""
import paramiko, json, sys

HOST = "neurolinux.local"
USER = "pi"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=15)

def run(cmd):
    _, o, e = c.exec_command(cmd)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out, err

print("=== Service status ===")
for svc in ["neurolinux-agent", "neurolinux-vision", "neurolinux-reasoning", "neurolinux-cosmos"]:
    out, _ = run(f"systemctl is-active {svc}")
    icon = "✓" if out == "active" else "✗"
    print(f"  {icon} {svc}: {out}")

print()
print("=== Health checks ===")
for port, name in [(8085, "agent"), (8001, "vision"), (8003, "reasoning"), (8009, "cosmos-agent")]:
    out, _ = run(f"curl -s --max-time 3 http://127.0.0.1:{port}/health")
    if out:
        try:
            d = json.loads(out)
            print(f"  :{port} {name}: status={d.get('status')} agent={d.get('agent')} model_loaded={d.get('model_loaded')}")
        except Exception:
            print(f"  :{port} {name}: {out[:100]}")
    else:
        print(f"  :{port} {name}: unreachable")

print()
print("=== YOLO detect test ===")
script = """
import urllib.request, json, io
# Create a minimal valid JPEG (8x8 white)
import struct, zlib
def make_jpeg():
    import subprocess, base64, tempfile, os
    # Use Python to create a tiny JPEG via PIL if available
    try:
        from PIL import Image
        import io as _io
        img = Image.new('RGB', (8, 8), color=(200, 200, 200))
        buf = _io.BytesIO()
        img.save(buf, format='JPEG')
        return buf.getvalue()
    except Exception:
        return None

data = make_jpeg()
if data:
    req = urllib.request.Request(
        'http://127.0.0.1:8001/detect',
        data=b'--boundary\\r\\nContent-Disposition: form-data; name=\\"file\\"; filename=\\"test.jpg\\"\\r\\nContent-Type: image/jpeg\\r\\n\\r\\n' + data + b'\\r\\n--boundary--\\r\\n',
        headers={'Content-Type': 'multipart/form-data; boundary=boundary'},
        method='POST'
    )
    try:
        resp = urllib.request.urlopen(req, timeout=5)
        print(resp.read().decode()[:200])
    except Exception as e:
        print('detect error:', e)
else:
    print('PIL not available for test image')
"""
out, err = run(f"python3 -c \"{script}\"")
print(f"  {out[:200] if out else 'no output'}")
if err and "error" in err.lower():
    print(f"  err: {err[:100]}")

print()
print("=== Cosmos analyze via agent ===")
script2 = """
import urllib.request, json
req = urllib.request.Request(
    'http://127.0.0.1:8085/camera/cosmos',
    data=json.dumps({'query': 'What do you see?'}).encode(),
    headers={'Content-Type': 'application/json'},
    method='POST'
)
try:
    resp = urllib.request.urlopen(req, timeout=20)
    d = json.loads(resp.read())
    print('ok:', d.get('ok'), 'conf:', d.get('confidence'), 'resp:', str(d.get('response',''))[:120])
except Exception as e:
    print('error:', e)
"""
out, err = run(f"python3 -c \"{script2}\"")
print(f"  {out[:300] if out else 'no output'}")
if err and "error" in err.lower():
    print(f"  err: {err[:100]}")

c.close()
print()
print("Done.")
