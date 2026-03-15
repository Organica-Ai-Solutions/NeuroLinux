"""
Fix camera_service.py - proxy neurolinux-camera (port 8009) instead of opening direct.
Also check routes on camera service, fix cosmos, pull Ollama model progress.
"""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Check camera service routes
print("=== Camera service routes ===")
r = run("grep -n '@app\\|async def\\|def ' /opt/neurolinux/neurolinux_camera.py 2>/dev/null | head -40")
print(r)

# Check MJPEG stream endpoint
print("\n=== Test endpoints ===")
print("snapshot (raw jpeg):", run("curl -s --max-time 5 -I http://127.0.0.1:8009/snapshot 2>/dev/null | head -5"))
print("stream:", run("curl -s --max-time 3 -I http://127.0.0.1:8009/stream 2>/dev/null | head -3"))
print("video_feed:", run("curl -s --max-time 3 -I http://127.0.0.1:8009/video_feed 2>/dev/null | head -3"))
print("cosmos:", run("curl -s --max-time 5 http://127.0.0.1:8009/cosmos 2>/dev/null | python3 -c \"import sys,json;d=json.load(sys.stdin);print({k:str(v)[:50] for k,v in d.items()})\" 2>/dev/null"))

# Read the actual camera py to see all routes
print("\n=== neurolinux_camera.py full route list ===")
print(run("python3 -c \"import ast,sys; t=open('/opt/neurolinux/neurolinux_camera.py').read(); [print(n.lineno,':', [d.args[0].s for d in n.decorator_list if hasattr(d,'args') and d.args]) for n in ast.walk(ast.parse(t)) if isinstance(n,ast.AsyncFunctionDef)]\" 2>/dev/null"))

# Check Ollama progress
print("\n=== Ollama install/model progress ===")
print(run("which ollama 2>/dev/null || echo NOT_FOUND"))
print(run("systemctl is-active ollama 2>/dev/null"))
print(run("cat /tmp/ollama_pull.log 2>/dev/null | tail -5"))

# Now write the fixed camera_service.py that proxies port 8009
CAMERA_SERVICE_FIXED = r'''#!/usr/bin/env python3
"""
NeuroLinux Camera Service - Proxy to neurolinux-camera (port 8009)
Since picamera2 allows only ONE instance, we proxy the existing camera service
rather than opening a duplicate connection.
"""
import base64
import io
import logging
import threading
import time
import urllib.request
import urllib.error
from typing import Optional

log = logging.getLogger("neurolinux.camera")

CAMERA_SVC = "http://127.0.0.1:8009"
_last_frame: Optional[bytes] = None
_cam_type = "proxy:8009"
_cam_available = None  # None=unknown

def _probe_camera() -> bool:
    """Check if camera service is up and responding."""
    global _cam_available, _cam_type
    try:
        r = urllib.request.urlopen(f"{CAMERA_SVC}/snapshot", timeout=5)
        data = r.read()
        if data and len(data) > 100:  # real JPEG
            _cam_available = True
            _cam_type = "proxy:8009 (picamera2/IMX708)"
            return True
    except urllib.error.HTTPError as e:
        if e.code in (404, 405):  # service running but wrong endpoint
            _cam_available = True
            return True
    except Exception as e:
        log.debug(f"Camera probe error: {e}")
    _cam_available = False
    return False


def open_camera() -> bool:
    return _probe_camera()


def close_camera():
    pass  # Nothing to close - we proxy


def capture_jpeg(quality: int = 80) -> Optional[bytes]:
    """Fetch a JPEG frame from the camera service."""
    global _last_frame, _cam_available
    try:
        r = urllib.request.urlopen(f"{CAMERA_SVC}/snapshot", timeout=6)
        data = r.read()
        if data and len(data) > 100:
            _last_frame = data
            _cam_available = True
            return data
    except Exception as e:
        log.debug(f"Camera proxy error: {e}")
        _cam_available = False
    
    # Try restart if service is down
    if _cam_available is False:
        import subprocess
        try:
            subprocess.run(["sudo", "systemctl", "restart", "neurolinux-camera"],
                          timeout=8, capture_output=True)
            time.sleep(3)
            log.info("Restarted neurolinux-camera service")
            _cam_available = None
        except Exception:
            pass
    
    return _last_frame  # Return last good frame


def capture_b64(quality: int = 80) -> Optional[str]:
    """Capture frame and return as base64 string."""
    data = capture_jpeg(quality)
    if data:
        return base64.b64encode(data).decode()
    return None


def mjpeg_generator(fps: int = 15):
    """
    MJPEG stream generator for FastAPI StreamingResponse.
    Proxies frames from neurolinux-camera or falls back to periodic snapshots.
    """
    # Try to proxy the MJPEG stream directly
    stream_url = f"{CAMERA_SVC}/stream"
    try:
        r = urllib.request.urlopen(stream_url, timeout=3)
        boundary = None
        ct = r.headers.get("Content-Type", "")
        if "boundary=" in ct:
            boundary = ct.split("boundary=")[-1].strip()
        if boundary:
            # Direct proxy of MJPEG stream
            buf = b""
            start_marker = b"--" + boundary.encode()
            frame_marker = b"\r\nContent-Type: image/jpeg\r\n\r\n"
            while True:
                chunk = r.read(4096)
                if not chunk:
                    break
                buf += chunk
                while frame_marker in buf:
                    idx = buf.index(frame_marker)
                    frame_start = idx + len(frame_marker)
                    next_boundary = buf.find(start_marker, frame_start)
                    if next_boundary == -1:
                        break
                    frame_data = buf[frame_start:next_boundary - 2]  # strip \r\n
                    if frame_data:
                        yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                               + frame_data + b"\r\n")
                    buf = buf[next_boundary:]
            return
    except Exception:
        pass
    
    # Fallback: snapshot loop
    interval = 1.0 / min(fps, 5)  # Cap at 5fps for snapshot fallback
    consecutive_failures = 0
    while True:
        t0 = time.monotonic()
        data = capture_jpeg(quality=65)
        if data:
            consecutive_failures = 0
            yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n")
        else:
            consecutive_failures += 1
            if consecutive_failures > 10:
                time.sleep(2)
                consecutive_failures = 0
            else:
                time.sleep(0.5)
            continue
        elapsed = time.monotonic() - t0
        rem = interval - elapsed
        if rem > 0:
            time.sleep(rem)


def get_camera_info() -> dict:
    if _cam_available is None:
        _probe_camera()
    return {
        "available": _cam_available or False,
        "type": _cam_type,
        "last_frame": _last_frame is not None,
        "last_frame_size": len(_last_frame) if _last_frame else 0,
        "source": CAMERA_SVC,
    }
'''

with sftp.open('/opt/neurolinux/camera_service.py', 'w') as f:
    f.write(CAMERA_SERVICE_FIXED)
print("\nPushed camera_service.py (proxy mode)")

# Compile check
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/camera_service.py 2>&1 && echo OK')
print(f"Compile: {r}")

# Restart agent
print("Restarting agent...")
run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(7)
print(run('systemctl is-active neurolinux-agent'))

# Test camera via agent
time.sleep(2)
print("\n=== Test camera via agent ===")
r = run('curl -s --max-time 10 http://127.0.0.1:8085/camera/info 2>/dev/null')
try:
    d = json.loads(r)
    print(f"Camera info: available={d.get('available')} type={d.get('type')} frame={d.get('last_frame')}")
except Exception:
    print(f"Raw: {r[:200]}")

print("\n=== Test snapshot via agent ===")
r = run('curl -s --max-time 12 http://127.0.0.1:8085/camera/snapshot.json 2>/dev/null')
try:
    d = json.loads(r)
    b64 = d.get('image_base64','')
    print(f"Snapshot: b64_len={len(b64)} ts={d.get('ts')}")
except Exception:
    print(f"Raw: {r[:200]}")

print("\n=== Test cosmos via agent ===")
r = run('curl -s --max-time 20 http://127.0.0.1:8085/camera/cosmos 2>/dev/null -X POST -H "Content-Type: application/json" -d "{}"')
try:
    d = json.loads(r)
    print(f"Cosmos: ok={d.get('ok')} confidence={d.get('confidence')} recs={d.get('action_recommendations')}")
    print(f"  response: {d.get('response','')[:120]}")
except Exception:
    print(f"Raw: {r[:300]}")

# Check Ollama
print("\n=== Ollama status ===")
r = run('curl -s --max-time 5 http://127.0.0.1:11434/api/tags 2>/dev/null')
try:
    d = json.loads(r)
    print(f"Models: {[m['name'] for m in d.get('models',[])]}")
except Exception:
    print(f"Ollama: {r[:100]}")

print("\n=== Full health check ===")
r = run('curl -s --max-time 8 http://127.0.0.1:8085/health 2>/dev/null')
try:
    d = json.loads(r)
    print(json.dumps(d, indent=2)[:500])
except Exception:
    print(r[:300])

sftp.close()
ssh.close()
print("\nDone!")
