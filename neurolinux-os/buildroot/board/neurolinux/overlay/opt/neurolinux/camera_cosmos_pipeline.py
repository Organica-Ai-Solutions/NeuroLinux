#!/usr/bin/env python3
"""
NeuroLinux — Pi Camera → Cosmos Vision Pipeline
================================================
Streams frames from Pi Camera (IMX708/IMX219) or USB camera to:
  1. /v4/camera/stream  — live MJPEG stream
  2. NIS Protocol vision agent — object detection
  3. NIS Protocol Cosmos (/cookoff/robot-plan) — visual reasoning for xArm

On Pi 5: uses picamera2 (libcamera) natively for best performance.
Fallback: OpenCV v4l2 for USB cameras.

Copyright 2025 Organica AI Solutions
"""

import asyncio
import base64
import io
import logging
import os
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, AsyncGenerator

import httpx
import numpy as np
from fastapi import FastAPI
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("neurolinux.camera")

# ── Config ────────────────────────────────────────────────────────────────────
NIS_URL         = os.environ.get("NIS_PROTOCOL_URL", "http://localhost:8000")
CAMERA_WIDTH    = int(os.environ.get("CAMERA_WIDTH", "1280"))
CAMERA_HEIGHT   = int(os.environ.get("CAMERA_HEIGHT", "720"))
CAMERA_FPS      = int(os.environ.get("CAMERA_FPS", "30"))
CAMERA_DEVICE   = os.environ.get("CAMERA_DEVICE", "libcamera")  # or "/dev/video0"
PORT            = int(os.environ.get("CAMERA_PIPELINE_PORT", "8009"))

# Vision reasoning: how often to send frame to Cosmos (seconds)
# Default 30s to avoid NIS free-tier rate limits (429)
COSMOS_INTERVAL = float(os.environ.get("COSMOS_FRAME_INTERVAL", "30.0"))

app = FastAPI(title="NeuroLinux Camera Pipeline", version="0.6.0")
logger.info("Camera pipeline starting...")


# ── Camera backend ────────────────────────────────────────────────────────────

class CameraBackend:
    """Abstract camera that tries picamera2 first, falls back to OpenCV."""

    def __init__(self):
        self.camera = None
        self.backend = "none"
        self._frame: Optional[bytes] = None
        self._running = False

    def start(self):
        # Try picamera2 (Raspberry Pi Camera Module)
        if CAMERA_DEVICE == "libcamera" or CAMERA_DEVICE == "":
            try:
                from picamera2 import Picamera2
                cam = Picamera2()
                config = cam.create_video_configuration(
                    main={"size": (CAMERA_WIDTH, CAMERA_HEIGHT), "format": "RGB888"},
                    controls={"FrameRate": CAMERA_FPS},
                )
                cam.configure(config)
                cam.start()
                self.camera = cam
                self.backend = "picamera2"
                logger.info("Camera: picamera2 (%dx%d @ %dfps)", CAMERA_WIDTH, CAMERA_HEIGHT, CAMERA_FPS)
                return True
            except Exception as e:
                logger.warning("picamera2 not available: %s", e)

        # Fallback 1: rpicam-still subprocess (Pi 5 — rp1-cfe nodes not readable by OpenCV)
        try:
            import subprocess as _sp
            result = _sp.run(
                ["rpicam-still", "-o", "/tmp/_cam_test.jpg", "--timeout", "2000", "-n"],
                capture_output=True, timeout=8
            )
            if result.returncode == 0:
                self.backend = "rpicam-still"
                logger.info("Camera: rpicam-still subprocess fallback (%dx%d)", CAMERA_WIDTH, CAMERA_HEIGHT)
                return True
        except Exception as e:
            logger.warning("rpicam-still not available: %s", e)

        # Fallback 2: OpenCV v4l2 (USB cameras only — skip rp1-cfe nodes)
        try:
            import cv2
            # On Pi 5, /dev/video0-7 are rp1-cfe ISP nodes (not readable by OpenCV).
            # Only try if an explicit non-libcamera device was set.
            if CAMERA_DEVICE not in ("libcamera", ""):
                device = int(CAMERA_DEVICE.replace("/dev/video", ""))
                cap = cv2.VideoCapture(device)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
                cap.set(cv2.CAP_PROP_FPS, CAMERA_FPS)
                if cap.isOpened():
                    ret, _ = cap.read()  # verify frames actually come out
                    if ret:
                        self.camera = cap
                        self.backend = "opencv"
                        logger.info("Camera: OpenCV v4l2 /dev/video%d", device)
                        return True
                    cap.release()
        except Exception as e:
            logger.warning("OpenCV v4l2 not available: %s", e)

        logger.error("No camera backend available")
        return False

    def capture_frame_rgb(self) -> Optional[np.ndarray]:
        """Capture one frame as numpy RGB array."""
        if self.backend == "picamera2":
            try:
                return self.camera.capture_array("main")  # RGB888
            except Exception as e:
                logger.warning("picamera2 capture error: %s", e)
                return None
        elif self.backend == "opencv":
            import cv2
            ret, frame = self.camera.read()
            if ret:
                return cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            return None
        return None

    def capture_jpeg(self, quality: int = 85) -> Optional[bytes]:
        """Capture frame as JPEG bytes."""
        if self.backend == "rpicam-still":
            return self._capture_jpeg_rpicam(quality)
        frame = self.capture_frame_rgb()
        if frame is None:
            return None
        try:
            from PIL import Image
            img = Image.fromarray(frame)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            return buf.getvalue()
        except Exception as e:
            logger.warning("JPEG encode error: %s", e)
            return None

    def _capture_jpeg_rpicam(self, quality: int = 85) -> Optional[bytes]:
        """Capture JPEG via rpicam-still subprocess (Pi 5 libcamera fallback)."""
        import subprocess as _sp, tempfile as _tf, os as _os
        tmp = f"/tmp/_rpicam_{os.getpid()}.jpg"
        try:
            r = _sp.run(
                ["rpicam-still", "-o", tmp, "--timeout", "1500", "-n",
                 "--width", str(CAMERA_WIDTH), "--height", str(CAMERA_HEIGHT),
                 "--quality", str(quality)],
                capture_output=True, timeout=6
            )
            if r.returncode == 0 and _os.path.exists(tmp):
                with open(tmp, "rb") as f:
                    data = f.read()
                _os.unlink(tmp)
                return data if len(data) > 100 else None
        except Exception as e:
            logger.warning("rpicam-still capture error: %s", e)
        return None

    def stop(self):
        if self.camera:
            try:
                if self.backend == "picamera2":
                    self.camera.stop()
                elif self.backend == "opencv":
                    self.camera.release()
            except Exception:
                pass
        self.camera = None
        self.backend = "none"


# ── Global camera instance ────────────────────────────────────────────────────

_camera = CameraBackend()
_last_cosmos_time: float = 0.0
_last_cosmos_result: dict = {}
_cosmos_task_running: bool = False
_last_frame_time: float = 0.0
_capture_executor = ThreadPoolExecutor(max_workers=2)


def _capture_jpeg_safe(quality: int = 85, timeout: float = 3.0) -> Optional[bytes]:
    """Capture JPEG with a hard timeout to prevent hanging on frozen camera."""
    import concurrent.futures
    future = _capture_executor.submit(_camera.capture_jpeg, quality)
    try:
        return future.result(timeout=timeout)
    except concurrent.futures.TimeoutError:
        logger.warning("Camera capture timed out — camera may be frozen")
        return None
    except Exception as e:
        logger.warning("Camera capture error: %s", e)
        return None


async def _camera_watchdog():
    """Restart camera service if no frames for 60s (handles picamera2 freeze)."""
    global _last_frame_time
    await asyncio.sleep(30)  # grace period on startup
    while True:
        await asyncio.sleep(20)
        if _last_frame_time > 0 and (time.time() - _last_frame_time) > 60:
            logger.error("Camera watchdog: no frames for 60s — restarting camera backend")
            try:
                _camera.stop()
                await asyncio.sleep(2)
                ok = await asyncio.get_event_loop().run_in_executor(None, _camera.start)
                if ok:
                    _last_frame_time = time.time()
                    logger.info("Camera watchdog: camera restarted successfully")
                else:
                    logger.error("Camera watchdog: restart failed — exiting for systemd restart")
                    sys.exit(1)
            except Exception as e:
                logger.error("Camera watchdog restart error: %s — exiting", e)
                sys.exit(1)


async def _cosmos_vision_loop():
    """Background task: periodically send frames to NIS Protocol Cosmos."""
    global _last_cosmos_time, _last_cosmos_result, _cosmos_task_running
    _cosmos_task_running = True
    logger.info("Cosmos vision loop started (interval: %.1fs)", COSMOS_INTERVAL)

    async with httpx.AsyncClient(timeout=15.0) as client:
        while True:
            await asyncio.sleep(COSMOS_INTERVAL)
            try:
                jpeg = _camera.capture_jpeg(quality=70)
                if jpeg is None:
                    continue
                b64 = base64.b64encode(jpeg).decode()
                # Send to NIS Protocol vision agent
                payload = {
                    "image_base64": b64,
                    "query": "Describe the scene and identify objects the robot arm can interact with",
                    "robot_state": {},
                }
                r = await client.post(f"{NIS_URL}/cookoff/robot-plan", json=payload)
                if r.status_code == 200:
                    _last_cosmos_result = r.json()
                    _last_cosmos_time = time.time()
                    logger.debug("Cosmos vision updated: %d actions",
                                 len(_last_cosmos_result.get("action_recommendations", [])))
            except Exception as e:
                logger.debug("Cosmos vision update error: %s", e)

    _cosmos_task_running = False


# ── FastAPI routes ────────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup():
    global _last_frame_time
    ok = _camera.start()
    if ok:
        _last_frame_time = time.time()
        asyncio.create_task(_cosmos_vision_loop())
        asyncio.create_task(_camera_watchdog())
        logger.info("Camera pipeline ready on port %d", PORT)
    else:
        logger.warning("Camera not available — stream endpoints will return 503")


@app.on_event("shutdown")
async def shutdown():
    _camera.stop()


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "camera_backend": _camera.backend,
        "cosmos_interval_s": COSMOS_INTERVAL,
        "nis_url": NIS_URL,
        "resolution": f"{CAMERA_WIDTH}x{CAMERA_HEIGHT}",
        "fps": CAMERA_FPS,
    }


@app.get("/snapshot", summary="Single JPEG snapshot")
async def snapshot():
    """Capture a single JPEG frame from the Pi Camera."""
    global _last_frame_time
    jpeg = await asyncio.get_event_loop().run_in_executor(
        _capture_executor, lambda: _capture_jpeg_safe(quality=90, timeout=4.0)
    )
    if jpeg is None:
        return JSONResponse(status_code=503, content={"error": "Camera not available or frozen"})
    _last_frame_time = time.time()
    return StreamingResponse(io.BytesIO(jpeg), media_type="image/jpeg")


@app.get("/snapshot/base64", summary="Snapshot as base64 JSON")
async def snapshot_b64():
    global _last_frame_time
    jpeg = await asyncio.get_event_loop().run_in_executor(
        _capture_executor, lambda: _capture_jpeg_safe(quality=80, timeout=4.0)
    )
    if jpeg is None:
        return JSONResponse(status_code=503, content={"error": "Camera not available or frozen"})
    _last_frame_time = time.time()
    return {
        "image_base64": base64.b64encode(jpeg).decode(),
        "mime": "image/jpeg",
        "timestamp": time.time(),
        "resolution": f"{CAMERA_WIDTH}x{CAMERA_HEIGHT}",
    }


async def _mjpeg_generator() -> AsyncGenerator[bytes, None]:
    """Generate MJPEG frames at camera FPS."""
    global _last_frame_time
    BOUNDARY = b"--frame"
    while True:
        jpeg = await asyncio.get_event_loop().run_in_executor(
            _capture_executor, lambda: _capture_jpeg_safe(quality=75, timeout=2.0)
        )
        if jpeg:
            _last_frame_time = time.time()
            yield (
                BOUNDARY + b"\r\n"
                b"Content-Type: image/jpeg\r\n"
                b"Content-Length: " + str(len(jpeg)).encode() + b"\r\n\r\n" +
                jpeg + b"\r\n"
            )
        await asyncio.sleep(1.0 / CAMERA_FPS)


@app.get("/stream", summary="MJPEG live stream")
async def mjpeg_stream():
    """Live MJPEG stream from Pi Camera — open in browser or VLC."""
    if _camera.backend == "none":
        return JSONResponse(status_code=503, content={"error": "Camera not available"})
    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/cosmos/latest", summary="Latest Cosmos visual reasoning result")
async def cosmos_latest():
    """
    Returns the latest Cosmos vision result (updated every COSMOS_INTERVAL seconds).
    Includes scene description and action recommendations for the xArm.
    """
    return {
        "result": _last_cosmos_result,
        "updated_at": _last_cosmos_time,
        "age_seconds": time.time() - _last_cosmos_time if _last_cosmos_time else None,
        "cosmos_running": _cosmos_task_running,
    }


@app.post("/cosmos/analyze", summary="Analyze current frame with Cosmos")
async def cosmos_analyze(query: str = "What objects can the robot arm pick up?"):
    """
    Capture current frame and immediately send to Cosmos Cookoff for reasoning.
    Returns action plan for the xArm.
    """
    jpeg = _camera.capture_jpeg(quality=80)
    if jpeg is None:
        return JSONResponse(status_code=503, content={"error": "Camera not available"})
    b64 = base64.b64encode(jpeg).decode()
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(
                f"{NIS_URL}/cookoff/robot-plan",
                json={"query": query, "image_base64": b64, "robot_state": {}},
            )
            if r.status_code == 200:
                data = r.json()
                return {
                    "status": "ok",
                    "query": query,
                    "cosmos_result": data,
                    "snapshot_size_kb": len(jpeg) // 1024,
                }
            return JSONResponse(status_code=r.status_code, content={"error": r.text})
    except Exception as e:
        return JSONResponse(status_code=503, content={"error": str(e)})


# ── Main ──────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
