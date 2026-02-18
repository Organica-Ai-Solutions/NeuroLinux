#!/usr/bin/env python3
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


_consecutive_failures = 0

def capture_jpeg(quality: int = 80) -> Optional[bytes]:
    """Fetch a JPEG frame from the camera service."""
    global _last_frame, _cam_available, _consecutive_failures
    try:
        r = urllib.request.urlopen(f"{CAMERA_SVC}/snapshot", timeout=10)
        data = r.read()
        if data and len(data) > 100:
            _last_frame = data
            _cam_available = True
            _consecutive_failures = 0
            return data
    except Exception as e:
        log.debug(f"Camera proxy error: {e}")
        _consecutive_failures += 1
        # Only mark unavailable after several failures in a row
        if _consecutive_failures >= 3:
            _cam_available = False
    
    # Attempt service restart after sustained failures
    if _consecutive_failures >= 5:
        import subprocess
        try:
            subprocess.run(["sudo", "systemctl", "restart", "neurolinux-camera"],
                          timeout=8, capture_output=True)
            time.sleep(3)
            log.info("Restarted neurolinux-camera service")
            _consecutive_failures = 0
            _cam_available = None
        except Exception:
            pass
    
    # Return last good frame rather than None - camera might just be slow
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
    """Return camera info - probes camera service at port 8009."""
    import socket as _socket
    # Quick TCP check to see if camera service is listening
    _svc_up = False
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(('127.0.0.1', 8009))
        s.close()
        _svc_up = True
    except Exception:
        pass
    
    available = _svc_up or (_last_frame is not None)
    return {
        "available": available,
        "type": _cam_type if available else "proxy:8009 (service down)",
        "last_frame": _last_frame is not None,
        "last_frame_size": len(_last_frame) if _last_frame else 0,
        "source": "http://127.0.0.1:8009",
    }



