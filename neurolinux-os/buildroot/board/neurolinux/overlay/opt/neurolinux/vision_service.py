#!/usr/bin/env python3
"""
📷 NeuroLinux Vision Service
Camera and YOLO object detection for edge AI

Features:
- USB/CSI camera support
- YOLO object detection (YOLOv8 nano for Pi)
- Real-time streaming via WebSocket
- Motion detection
- Snapshot API
"""

import os
import sys
import json
import asyncio
import logging
import base64
import time
import threading
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass, asdict
from io import BytesIO

from fastapi import FastAPI, HTTPException, WebSocket, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vision")

# Try to import vision libraries
CV2_AVAILABLE = False
YOLO_AVAILABLE = False

try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
    logger.info("✅ OpenCV available")
except ImportError:
    logger.warning("⚠️ OpenCV not available - install with: pip install opencv-python")

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
    logger.info("✅ YOLO available")
except ImportError:
    logger.warning("⚠️ YOLO not available - install with: pip install ultralytics")

# Service configuration
SERVICE_PORT = int(os.environ.get("VISION_SERVICE_PORT", "8004"))
CAMERA_INDEX = int(os.environ.get("CAMERA_INDEX", "0"))
YOLO_MODEL = os.environ.get("YOLO_MODEL", "yolov8n.pt")  # Nano model for Pi
FRAME_WIDTH = int(os.environ.get("FRAME_WIDTH", "640"))
FRAME_HEIGHT = int(os.environ.get("FRAME_HEIGHT", "480"))

# FastAPI app
app = FastAPI(
    title="NeuroLinux Vision Service",
    description="Camera and object detection",
    version="1.0.0"
)


@dataclass
class Detection:
    """Object detection result"""
    class_name: str
    confidence: float
    bbox: List[int]  # [x1, y1, x2, y2]
    class_id: int


@dataclass
class FrameResult:
    """Frame processing result"""
    timestamp: str
    frame_id: int
    detections: List[Detection]
    inference_time_ms: float


class VisionService:
    """Camera and vision processing service"""
    
    def __init__(self):
        self.camera: Optional[Any] = None
        self.yolo_model: Optional[Any] = None
        self.running = False
        self.streaming = False
        
        # Frame state
        self.current_frame: Optional[Any] = None
        self.frame_id = 0
        self.last_detections: List[Detection] = []
        self.fps = 0.0
        
        # Motion detection
        self.motion_enabled = False
        self.prev_frame_gray: Optional[Any] = None
        self.motion_threshold = 25
        self.motion_detected = False
        
        # Stats
        self.total_frames = 0
        self.total_detections = 0
        
        # Lock for thread safety
        self._lock = threading.Lock()
    
    def load_yolo(self) -> bool:
        """Load YOLO model"""
        if not YOLO_AVAILABLE:
            logger.warning("YOLO not available")
            return False
        
        try:
            # Use nano model for Pi (smallest/fastest)
            self.yolo_model = YOLO(YOLO_MODEL)
            logger.info(f"Loaded YOLO model: {YOLO_MODEL}")
            return True
        except Exception as e:
            logger.error(f"Failed to load YOLO: {e}")
            return False
    
    def open_camera(self) -> bool:
        """Open camera device"""
        if not CV2_AVAILABLE:
            logger.error("OpenCV not available")
            return False
        
        try:
            self.camera = cv2.VideoCapture(CAMERA_INDEX)
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
            self.camera.set(cv2.CAP_PROP_FPS, 30)
            
            if not self.camera.isOpened():
                logger.error(f"Failed to open camera {CAMERA_INDEX}")
                return False
            
            logger.info(f"Camera {CAMERA_INDEX} opened ({FRAME_WIDTH}x{FRAME_HEIGHT})")
            return True
        except Exception as e:
            logger.error(f"Camera error: {e}")
            return False
    
    def close_camera(self):
        """Close camera device"""
        if self.camera:
            self.camera.release()
            self.camera = None
    
    def capture_frame(self) -> Optional[Any]:
        """Capture a single frame"""
        if not self.camera or not self.camera.isOpened():
            return None
        
        ret, frame = self.camera.read()
        if ret:
            with self._lock:
                self.current_frame = frame
                self.frame_id += 1
                self.total_frames += 1
            return frame
        return None
    
    def detect_objects(self, frame: Any) -> List[Detection]:
        """Run YOLO object detection on frame"""
        if not self.yolo_model or frame is None:
            return []
        
        try:
            start_time = time.time()
            results = self.yolo_model(frame, verbose=False)
            inference_time = (time.time() - start_time) * 1000
            
            detections = []
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for box in boxes:
                        x1, y1, x2, y2 = box.xyxy[0].tolist()
                        conf = float(box.conf[0])
                        cls_id = int(box.cls[0])
                        cls_name = result.names[cls_id]
                        
                        detections.append(Detection(
                            class_name=cls_name,
                            confidence=conf,
                            bbox=[int(x1), int(y1), int(x2), int(y2)],
                            class_id=cls_id
                        ))
            
            with self._lock:
                self.last_detections = detections
                self.total_detections += len(detections)
            
            return detections
            
        except Exception as e:
            logger.error(f"Detection error: {e}")
            return []
    
    def detect_motion(self, frame: Any) -> bool:
        """Detect motion between frames"""
        if frame is None:
            return False
        
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (21, 21), 0)
            
            if self.prev_frame_gray is None:
                self.prev_frame_gray = gray
                return False
            
            frame_delta = cv2.absdiff(self.prev_frame_gray, gray)
            thresh = cv2.threshold(frame_delta, self.motion_threshold, 255, cv2.THRESH_BINARY)[1]
            thresh = cv2.dilate(thresh, None, iterations=2)
            
            contours, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            motion = any(cv2.contourArea(c) > 500 for c in contours)
            
            self.prev_frame_gray = gray
            self.motion_detected = motion
            
            return motion
            
        except Exception as e:
            logger.error(f"Motion detection error: {e}")
            return False
    
    def draw_detections(self, frame: Any, detections: List[Detection]) -> Any:
        """Draw detection boxes on frame"""
        if frame is None:
            return None
        
        frame_copy = frame.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            color = (0, 255, 0)  # Green
            cv2.rectangle(frame_copy, (x1, y1), (x2, y2), color, 2)
            
            label = f"{det.class_name}: {det.confidence:.2f}"
            cv2.putText(frame_copy, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        return frame_copy
    
    def frame_to_jpeg(self, frame: Any, quality: int = 80) -> bytes:
        """Convert frame to JPEG bytes"""
        if frame is None:
            return b''
        
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
        _, buffer = cv2.imencode('.jpg', frame, encode_param)
        return buffer.tobytes()
    
    def frame_to_base64(self, frame: Any) -> str:
        """Convert frame to base64 string"""
        jpeg_bytes = self.frame_to_jpeg(frame)
        return base64.b64encode(jpeg_bytes).decode('utf-8')
    
    def _capture_loop(self):
        """Background capture loop"""
        fps_start = time.time()
        fps_count = 0
        
        while self.running:
            frame = self.capture_frame()
            
            if frame is not None:
                # Motion detection
                if self.motion_enabled:
                    self.detect_motion(frame)
                
                # Object detection (if enabled and model loaded)
                if self.yolo_model:
                    self.detect_objects(frame)
                
                fps_count += 1
                
                # Calculate FPS every second
                elapsed = time.time() - fps_start
                if elapsed >= 1.0:
                    self.fps = fps_count / elapsed
                    fps_count = 0
                    fps_start = time.time()
            
            time.sleep(0.033)  # ~30 FPS max
    
    def start(self, enable_yolo: bool = True) -> bool:
        """Start vision service"""
        if not self.open_camera():
            return False
        
        if enable_yolo:
            self.load_yolo()
        
        self.running = True
        
        # Start capture thread
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
        
        logger.info("Vision service started")
        return True
    
    def stop(self):
        """Stop vision service"""
        self.running = False
        self.close_camera()
        logger.info("Vision service stopped")
    
    def get_status(self) -> Dict[str, Any]:
        """Get service status"""
        return {
            "running": self.running,
            "camera_open": self.camera is not None and self.camera.isOpened() if self.camera else False,
            "yolo_loaded": self.yolo_model is not None,
            "frame_id": self.frame_id,
            "fps": round(self.fps, 1),
            "total_frames": self.total_frames,
            "total_detections": self.total_detections,
            "motion_enabled": self.motion_enabled,
            "motion_detected": self.motion_detected,
            "cv2_available": CV2_AVAILABLE,
            "yolo_available": YOLO_AVAILABLE
        }


# Global service instance
vision_service = VisionService()


# ============ API ENDPOINTS ============

@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "service": "vision",
        "cv2_available": CV2_AVAILABLE,
        "yolo_available": YOLO_AVAILABLE
    }


@app.get("/status")
async def get_status():
    """Get vision service status"""
    return vision_service.get_status()


@app.post("/start")
async def start_service(enable_yolo: bool = True):
    """Start vision service"""
    if vision_service.running:
        return {"status": "already_running"}
    
    success = vision_service.start(enable_yolo=enable_yolo)
    return {"status": "started" if success else "failed"}


@app.post("/stop")
async def stop_service():
    """Stop vision service"""
    vision_service.stop()
    return {"status": "stopped"}


@app.get("/snapshot")
async def get_snapshot(detect: bool = False):
    """Get current frame as JPEG"""
    if not vision_service.running:
        raise HTTPException(status_code=503, detail="Vision service not running")
    
    frame = vision_service.current_frame
    if frame is None:
        raise HTTPException(status_code=503, detail="No frame available")
    
    if detect and vision_service.yolo_model:
        detections = vision_service.detect_objects(frame)
        frame = vision_service.draw_detections(frame, detections)
    
    jpeg_bytes = vision_service.frame_to_jpeg(frame)
    
    return Response(content=jpeg_bytes, media_type="image/jpeg")


@app.get("/snapshot/base64")
async def get_snapshot_base64(detect: bool = False):
    """Get current frame as base64"""
    if not vision_service.running:
        raise HTTPException(status_code=503, detail="Vision service not running")
    
    frame = vision_service.current_frame
    if frame is None:
        raise HTTPException(status_code=503, detail="No frame available")
    
    detections = []
    if detect and vision_service.yolo_model:
        detections = vision_service.detect_objects(frame)
        frame = vision_service.draw_detections(frame, detections)
    
    return {
        "frame_id": vision_service.frame_id,
        "timestamp": datetime.now().isoformat(),
        "image_base64": vision_service.frame_to_base64(frame),
        "detections": [asdict(d) for d in detections]
    }


@app.get("/detections")
async def get_detections():
    """Get latest detections"""
    return {
        "frame_id": vision_service.frame_id,
        "timestamp": datetime.now().isoformat(),
        "detections": [asdict(d) for d in vision_service.last_detections]
    }


@app.post("/detect")
async def detect_now():
    """Run detection on current frame"""
    if not vision_service.running:
        raise HTTPException(status_code=503, detail="Vision service not running")
    
    if not vision_service.yolo_model:
        raise HTTPException(status_code=503, detail="YOLO model not loaded")
    
    frame = vision_service.current_frame
    if frame is None:
        raise HTTPException(status_code=503, detail="No frame available")
    
    start_time = time.time()
    detections = vision_service.detect_objects(frame)
    inference_time = (time.time() - start_time) * 1000
    
    return {
        "frame_id": vision_service.frame_id,
        "timestamp": datetime.now().isoformat(),
        "inference_time_ms": round(inference_time, 2),
        "detections": [asdict(d) for d in detections]
    }


@app.post("/motion/enable")
async def enable_motion():
    """Enable motion detection"""
    vision_service.motion_enabled = True
    return {"motion_enabled": True}


@app.post("/motion/disable")
async def disable_motion():
    """Disable motion detection"""
    vision_service.motion_enabled = False
    return {"motion_enabled": False}


@app.get("/motion")
async def get_motion():
    """Get motion detection status"""
    return {
        "enabled": vision_service.motion_enabled,
        "detected": vision_service.motion_detected
    }


@app.get("/stream")
async def video_stream():
    """MJPEG video stream"""
    if not vision_service.running:
        raise HTTPException(status_code=503, detail="Vision service not running")
    
    def generate():
        while vision_service.running:
            frame = vision_service.current_frame
            if frame is not None:
                # Draw detections if available
                if vision_service.last_detections:
                    frame = vision_service.draw_detections(frame, vision_service.last_detections)
                
                jpeg_bytes = vision_service.frame_to_jpeg(frame, quality=70)
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + jpeg_bytes + b'\r\n')
            
            time.sleep(0.033)  # ~30 FPS
    
    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time detection results"""
    await websocket.accept()
    
    last_frame_id = 0
    
    try:
        while True:
            if vision_service.frame_id != last_frame_id:
                last_frame_id = vision_service.frame_id
                
                await websocket.send_json({
                    "type": "frame",
                    "frame_id": vision_service.frame_id,
                    "timestamp": datetime.now().isoformat(),
                    "fps": vision_service.fps,
                    "detections": [asdict(d) for d in vision_service.last_detections],
                    "motion_detected": vision_service.motion_detected
                })
            
            await asyncio.sleep(0.1)
            
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await websocket.close()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
