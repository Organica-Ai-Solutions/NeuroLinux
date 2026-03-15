"""Audit Pi: YOLO status, /vision/detect endpoint, packages, camera."""
import urllib.request, json, time

NIS   = 'http://192.168.1.163:8000'
AGENT = 'http://192.168.1.163:8085'

def shell(cmd, timeout=15):
    d = json.dumps({'cmd': cmd}).encode()
    req = urllib.request.Request(NIS + '/system/shell', data=d,
                                  headers={'Content-Type': 'application/json'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read()).get('output', '').strip()
    except Exception as e:
        return f'NIS-ERROR: {e}'

def get(url, timeout=8):
    try:
        r = urllib.request.urlopen(url, timeout=timeout)
        return json.loads(r.read())
    except Exception as e:
        return {'error': str(e)}

def post(url, body, timeout=8):
    d = json.dumps(body).encode()
    req = urllib.request.Request(url, data=d, headers={'Content-Type': 'application/json'})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception as e:
        return {'error': str(e)}

# ── Is NIS up? ─────────────────────────────────────────────────────────────
print('=== NIS health ===')
health = get(NIS + '/health')
print(' ', health.get('status', health))

# ── Agent health ───────────────────────────────────────────────────────────
print()
print('=== Agent :8085 health ===')
ah = get(AGENT + '/health')
print(' ', ah.get('status', ah))

# ── Camera snapshot ────────────────────────────────────────────────────────
print()
print('=== Camera snapshot ===')
snap = get(AGENT + '/camera/snapshot', timeout=10)
has_img = bool(snap.get('image_base64', ''))
print(f'  has image: {has_img}  size_bytes: {len(snap.get("image_base64",""))}')

# ── /vision/detect endpoint ────────────────────────────────────────────────
print()
print('=== /vision/detect endpoint ===')
det = get(AGENT + '/vision/detect?targets=lighter,bottle,cup', timeout=12)
print(' ', det)

# ── YOLO packages on Pi ────────────────────────────────────────────────────
print()
print('=== YOLO packages on Pi ===')
print(shell('pip3 show ultralytics 2>/dev/null | grep -E "Name|Version" || echo NOT_INSTALLED'))
print(shell('python3 -c "import ultralytics; print(ultralytics.__version__)" 2>/dev/null || echo NOT_IMPORTABLE'))

# ── YOLO model files ────────────────────────────────────────────────────────
print()
print('=== YOLO model files ===')
print(shell('find /opt /home -name "*.pt" -o -name "yolo*" 2>/dev/null | head -10'))
print(shell('find ~/.config/Ultralytics -name "*.pt" 2>/dev/null | head -5 || echo none'))

# ── Agent routes (grep vision) ──────────────────────────────────────────────
print()
print('=== Agent vision routes ===')
print(shell('grep -r "vision/detect\|yolo\|YOLO\|ultralytics" /opt/nis-protocol/routes/ 2>/dev/null | head -10'))

# ── NeuroLinux Agent source ─────────────────────────────────────────────────
print()
print('=== Agent :8085 source location ===')
print(shell('ps aux | grep -E "8085|agent" | grep -v grep | head -5'))
print(shell('find /opt /home/neurolinux -name "*.py" 2>/dev/null | xargs grep -l "8085\|/vision/detect" 2>/dev/null | head -5'))
