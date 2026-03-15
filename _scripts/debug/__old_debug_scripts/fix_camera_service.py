import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

NEW_CAMERA_SERVICE = '''#!/usr/bin/env python3
"""
NeuroLinux Camera Service - Proxy to neurolinux-camera (port 8009)
Since picamera2 allows only ONE instance, we proxy the existing camera service
rather than opening a duplicate connection.
Falls back to direct picamera2 if proxy is unavailable.
"""
import base64
import io
import logging
import time
import urllib.request
import urllib.error
from typing import Optional

log = logging.getLogger("neurolinux.camera")

CAMERA_SVC = "http://127.0.0.1:8009"
_last_frame: Optional[bytes] = None
_cam_type = "proxy:8009"
_cam_available = None  # None=unknown
_consecutive_failures = 0
_picam = None  # Direct picamera2 fallback instance


def _try_direct_picam():
    """Try to open picamera2 directly as fallback."""
    global _picam, _cam_type
    if _picam is not None:
        return True
    try:
        from picamera2 import Picamera2
        cam = Picamera2()
        config = cam.create_still_configuration(
            main={"size": (1280, 720), "format": "RGB888"}
        )
        cam.configure(config)
        cam.start()
        time.sleep(0.5)
        _picam = cam
        _cam_type = "picamera2:direct"
        log.info("Camera: direct picamera2 fallback active")
        return True
    except Exception as e:
        log.debug(f"Direct picamera2 unavailable: {e}")
        return False


def _probe_camera() -> bool:
    """Check if camera service is up and responding."""
    global _cam_available, _cam_type
    try:
        r = urllib.request.urlopen(f"{CAMERA_SVC}/snapshot", timeout=5)
        data = r.read()
        if data and len(data) > 100:
            _cam_available = True
            _cam_type = "proxy:8009 (picamera2/IMX708)"
            return True
    except urllib.error.HTTPError as e:
        if e.code in (404, 405):
            _cam_available = True
            return True
    except Exception as e:
        log.debug(f"Camera probe error: {e}")
    _cam_available = False
    return False


def open_camera() -> bool:
    if _probe_camera():
        return True
    return _try_direct_picam()


def close_camera():
    global _picam
    if _picam:
        try:
            _picam.stop()
            _picam.close()
        except Exception:
            pass
        _picam = None


def capture_jpeg(quality: int = 80) -> Optional[bytes]:
    """Fetch a JPEG frame from the camera service, with direct picamera2 fallback."""
    global _last_frame, _cam_available, _consecutive_failures
    # Try proxy first
    try:
        r = urllib.request.urlopen(f"{CAMERA_SVC}/snapshot", timeout=5)
        data = r.read()
        if data and len(data) > 100:
            _last_frame = data
            _cam_available = True
            _consecutive_failures = 0
            return data
    except Exception as e:
        log.debug(f"Camera proxy error: {e}")
        _consecutive_failures += 1
        if _consecutive_failures >= 3:
            _cam_available = False

    # Direct picamera2 fallback (NO service restart - avoids restart loop)
    if _consecutive_failures >= 2:
        try:
            if _try_direct_picam() and _picam is not None:
                import numpy as np
                from PIL import Image
                arr = _picam.capture_array()
                img = Image.fromarray(arr)
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=quality)
                data = buf.getvalue()
                if data and len(data) > 100:
                    _last_frame = data
                    _consecutive_failures = 0
                    return data
        except Exception as e:
            log.debug(f"Direct picamera2 capture error: {e}")

    # Return last good frame rather than None
    return _last_frame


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
            buf = b""
            start_marker = b"--" + boundary.encode()
            frame_marker = b"\\r\\nContent-Type: image/jpeg\\r\\n\\r\\n"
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
                    frame_data = buf[frame_start:next_boundary - 2]
                    if frame_data:
                        yield (b"--frame\\r\\nContent-Type: image/jpeg\\r\\n\\r\\n"
                               + frame_data + b"\\r\\n")
                    buf = buf[next_boundary:]
            return
    except Exception:
        pass

    # Fallback: snapshot loop
    interval = 1.0 / min(fps, 5)
    consecutive_failures = 0
    while True:
        t0 = time.monotonic()
        data = capture_jpeg(quality=65)
        if data:
            consecutive_failures = 0
            yield (b"--frame\\r\\nContent-Type: image/jpeg\\r\\n\\r\\n" + data + b"\\r\\n")
        else:
            consecutive_failures += 1
            time.sleep(0.5 if consecutive_failures <= 10 else 2)
            continue
        elapsed = time.monotonic() - t0
        rem = interval - elapsed
        if rem > 0:
            time.sleep(rem)


def get_camera_info() -> dict:
    """Return camera info - probes camera service at port 8009."""
    import socket as _socket
    _svc_up = False
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(('127.0.0.1', 8009))
        s.close()
        _svc_up = True
    except Exception:
        pass

    available = _svc_up or (_last_frame is not None) or (_picam is not None)
    return {
        "available": available,
        "type": _cam_type if available else "proxy:8009 (service down)",
        "last_frame": _last_frame is not None,
        "last_frame_size": len(_last_frame) if _last_frame else 0,
        "source": "http://127.0.0.1:8009",
    }
'''

# Write the fixed camera_service.py
sftp = ssh.open_sftp()
with sftp.file('/opt/neurolinux/camera_service.py', 'w') as f:
    f.write(NEW_CAMERA_SERVICE)
print("Deployed camera_service.py: %d bytes" % len(NEW_CAMERA_SERVICE))

# Stop the restart loop by stopping neurolinux-camera, waiting, then restarting agent
stdin, stdout, stderr = ssh.exec_command("sudo systemctl stop neurolinux-camera 2>/dev/null; sleep 2; sudo systemctl start neurolinux-camera")
stdout.read()
print("Camera service restarted")

import time
time.sleep(5)

# Verify camera proxy is up
def sh(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print("Camera service status:", sh("systemctl is-active neurolinux-camera"))
print("Port 8009:", sh("ss -tlnp | grep 8009"))

time.sleep(3)
r = sh("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8009/snapshot")
print("Proxy /snapshot:", r)
r = sh("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8009/stream")
print("Proxy /stream:", r)

# Restart agent to pick up new camera_service.py
print("\nRestarting agent...")
ssh.exec_command("sudo systemctl restart neurolinux-agent")
time.sleep(8)

r = sh("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
print("Agent /camera/info:", r[:150])

r = sh("curl -s -o /dev/null -w '%{http_code}' --max-time 8 http://127.0.0.1:8085/camera/snapshot")
print("Agent /camera/snapshot HTTP:", r)

sftp.close()
ssh.close()
print("\nDone")
