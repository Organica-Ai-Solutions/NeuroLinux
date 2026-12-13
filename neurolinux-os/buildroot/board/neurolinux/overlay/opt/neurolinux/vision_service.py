#!/usr/bin/env python3
"""
📷 NeuroLinux Vision Service
Camera and YOLO object detection for edge AI

Features:
- USB/CSI camera support
- YOLO object detection (YOLOv8 nano for Pi)
- WALDO drone detection model support
- Object tracking with persistence
- Scene analysis and anomaly detection
- Person counting and zone monitoring
- Real-time streaming via WebSocket
- Motion detection
- Snapshot API
- Integration with NIS Protocol VisionAgent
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
import httpx

# Learning system integration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")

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

# Hailo AI HAT+ (PCIe NPU) — module stays inert when no HAT is attached.
HAILO_AVAILABLE = False
try:
    import hailo_inference  # noqa: F401  (module lives in /opt/neurolinux/)
    HAILO_AVAILABLE = hailo_inference.is_available()
    if HAILO_AVAILABLE:
        logger.info("✅ Hailo AI HAT+ detected — will prefer NPU over CPU YOLO")
    else:
        logger.info("ℹ️ Hailo NPU not present — using CPU YOLO path")
except Exception as _exc:
    logger.info("ℹ️ Hailo adapter unavailable (%s) — using CPU YOLO path", _exc)

# Service configuration
SERVICE_PORT = int(os.environ.get("VISION_SERVICE_PORT", "8004"))
CAMERA_INDEX = int(os.environ.get("CAMERA_INDEX", "0"))
YOLO_MODEL = os.environ.get("YOLO_MODEL", "yolov8n.pt")  # Nano model for Pi
USE_WALDO = os.environ.get("USE_WALDO", "false").lower() == "true"  # Drone detection
FRAME_WIDTH = int(os.environ.get("FRAME_WIDTH", "640"))
FRAME_HEIGHT = int(os.environ.get("FRAME_HEIGHT", "480"))
TRACKING_ENABLED = os.environ.get("TRACKING_ENABLED", "true").lower() == "true"

# WALDO drone detection classes
WALDO_CLASSES = {
    0: 'LightVehicle', 1: 'Person', 2: 'Building', 3: 'UPole',
    4: 'Boat', 5: 'Bike', 6: 'Container', 7: 'Truck',
    8: 'Gastank', 10: 'Digger', 11: 'Solarpanels', 12: 'Bus'
}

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
    track_id: Optional[int] = None  # For object tracking
    dominant_color: Optional[List[int]] = None  # [B, G, R]


@dataclass
class TrackedObject:
    """Tracked object with persistence"""
    track_id: int
    class_name: str
    bbox: List[int]
    first_seen: float
    last_seen: float
    frames_visible: int = 1
    confidence_avg: float = 0.0


@dataclass
class SceneAnalysis:
    """Scene analysis result"""
    person_count: int = 0
    vehicle_count: int = 0
    anomaly_detected: bool = False
    anomaly_type: Optional[str] = None
    scene_type: str = "unknown"
    crowding_level: str = "low"  # low, medium, high


@dataclass
class FrameResult:
    """Frame processing result"""
    timestamp: str
    frame_id: int
    detections: List[Detection]
    inference_time_ms: float
    scene_analysis: Optional[SceneAnalysis] = None


class VisionService:
    """Camera and vision processing service with NIS Protocol integration"""
    
    # Altitude thresholds for model switching (meters)
    ALTITUDE_WALDO_THRESHOLD = 30.0  # Switch to WALDO above this altitude
    ALTITUDE_YOLO_THRESHOLD = 20.0   # Switch back to YOLO below this (hysteresis)
    
    def __init__(self):
        self.camera: Optional[Any] = None
        self.yolo_model: Optional[Any] = None
        self.hailo_detector: Optional[Any] = None  # HailoDetector when NPU is loaded
        self.running = False
        self.streaming = False
        self.use_waldo = USE_WALDO
        self.model_type = "none"  # "yolo" | "waldo" | "hailo" once loaded
        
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
        
        # Object tracking
        self.tracking_enabled = TRACKING_ENABLED
        self.tracked_objects: Dict[int, TrackedObject] = {}
        self.next_track_id = 1
        self.track_max_age = 30  # Frames before removing lost track
        
        # Scene analysis
        self.scene_analysis: Optional[SceneAnalysis] = None
        self.detection_history: List[Dict] = []  # Recent detections for analysis
        
        # Stats
        self.total_frames = 0
        self.total_detections = 0
        self.person_count_history: List[int] = []
        
        # Altitude-based model switching
        self.current_altitude: float = 0.0  # meters
        self.auto_model_switch: bool = True  # Enable automatic YOLO<->WALDO switching
        self._model_switch_pending: bool = False
        
        # Lock for thread safety
        self._lock = threading.Lock()
        
        logger.info(f"VisionService initialized (WALDO: {self.use_waldo}, Tracking: {self.tracking_enabled})")
    
    def load_yolo(self) -> bool:
        """Load Hailo NPU (preferred) or fall back to YOLO / WALDO on CPU."""
        # 1. Prefer the Hailo AI HAT+ when both the NPU and a .hef are present.
        #    WALDO always uses CPU (no aerial .hef in the model zoo yet).
        if HAILO_AVAILABLE and not self.use_waldo:
            det = hailo_inference.HailoDetector.load("yolov8n")
            if det is not None:
                self.hailo_detector = det
                self.model_type = "hailo"
                logger.info("✅ Loaded Hailo NPU detector (AI HAT+)")
                return True
            logger.info("Hailo NPU present but detector load failed — falling back to CPU YOLO")

        if not YOLO_AVAILABLE:
            logger.warning("YOLO/ultralytics not available")
            return False

        try:
            if self.use_waldo:
                # Load WALDO v3.0 from HuggingFace for drone/overhead detection
                logger.info("🚁 Loading WALDO v3.0 drone detection model...")
                try:
                    self.yolo_model = YOLO("StephanST/WALDO30")
                    self.model_type = "waldo"
                    logger.info("✅ WALDO v3.0 loaded successfully!")
                    logger.info(f"   Classes: {list(WALDO_CLASSES.values())}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to load WALDO: {e}")
                    logger.info("   Falling back to standard YOLO...")
                    self.use_waldo = False
                    self.yolo_model = YOLO(YOLO_MODEL)
                    self.model_type = "yolo"
            else:
                # Standard YOLOv8 model
                self.yolo_model = YOLO(YOLO_MODEL)
                self.model_type = "yolo"
                logger.info(f"✅ Loaded YOLO model: {YOLO_MODEL}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to load model: {e}")
            return False
    
    def update_altitude(self, altitude: float):
        """
        Update current altitude for automatic model switching.
        
        WALDO is optimized for aerial/overhead imagery (high altitude)
        YOLO is better for ground-level detection (low altitude)
        
        Args:
            altitude: Current altitude in meters
        """
        self.current_altitude = altitude
        
        if not self.auto_model_switch or not YOLO_AVAILABLE:
            return
        
        # Check if we need to switch models based on altitude
        should_use_waldo = False
        
        if self.use_waldo:
            # Currently using WALDO - switch to YOLO if below threshold (with hysteresis)
            if altitude < self.ALTITUDE_YOLO_THRESHOLD:
                should_use_waldo = False
                if self.model_type == "waldo":
                    logger.info(f"🔄 Altitude {altitude:.1f}m < {self.ALTITUDE_YOLO_THRESHOLD}m - switching to YOLO")
                    self._switch_model_async(use_waldo=False)
        else:
            # Currently using YOLO - switch to WALDO if above threshold
            if altitude > self.ALTITUDE_WALDO_THRESHOLD:
                should_use_waldo = True
                if self.model_type == "yolo":
                    logger.info(f"🔄 Altitude {altitude:.1f}m > {self.ALTITUDE_WALDO_THRESHOLD}m - switching to WALDO")
                    self._switch_model_async(use_waldo=True)
    
    def _switch_model_async(self, use_waldo: bool):
        """Switch model in background thread to avoid blocking"""
        if self._model_switch_pending:
            return  # Already switching
        
        def do_switch():
            self._model_switch_pending = True
            try:
                self.use_waldo = use_waldo
                if use_waldo:
                    self.yolo_model = YOLO("StephanST/WALDO30")
                    self.model_type = "waldo"
                    logger.info("✅ Switched to WALDO (aerial detection)")
                else:
                    self.yolo_model = YOLO(YOLO_MODEL)
                    self.model_type = "yolo"
                    logger.info("✅ Switched to YOLO (ground detection)")
            except Exception as e:
                logger.error(f"Model switch failed: {e}")
            finally:
                self._model_switch_pending = False
        
        threading.Thread(target=do_switch, daemon=True).start()
    
    def generate_test_pattern(self) -> Any:
        """
        Generate a test pattern frame when camera is unavailable.
        Shows service is running but no camera connected.
        """
        if not CV2_AVAILABLE:
            return None
        
        # Create a test pattern image
        frame = np.zeros((FRAME_HEIGHT, FRAME_WIDTH, 3), dtype=np.uint8)
        
        # Draw gradient background
        for y in range(FRAME_HEIGHT):
            frame[y, :, 0] = int(50 + (y / FRAME_HEIGHT) * 50)  # Blue gradient
            frame[y, :, 1] = int(30 + (y / FRAME_HEIGHT) * 30)  # Green gradient
        
        # Draw grid
        grid_color = (80, 80, 80)
        for x in range(0, FRAME_WIDTH, 64):
            cv2.line(frame, (x, 0), (x, FRAME_HEIGHT), grid_color, 1)
        for y in range(0, FRAME_HEIGHT, 64):
            cv2.line(frame, (0, y), (FRAME_WIDTH, y), grid_color, 1)
        
        # Draw center crosshair
        cx, cy = FRAME_WIDTH // 2, FRAME_HEIGHT // 2
        cv2.line(frame, (cx - 50, cy), (cx + 50, cy), (0, 255, 0), 2)
        cv2.line(frame, (cx, cy - 50), (cx, cy + 50), (0, 255, 0), 2)
        cv2.circle(frame, (cx, cy), 30, (0, 255, 0), 2)
        
        # Add text
        cv2.putText(frame, "NEUROLINUX VISION", (cx - 150, 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
        cv2.putText(frame, "No Camera Connected", (cx - 120, FRAME_HEIGHT - 80),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        cv2.putText(frame, f"Model: {self.model_type.upper()}", (cx - 80, FRAME_HEIGHT - 50),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (200, 200, 200), 1)
        cv2.putText(frame, f"Altitude: {self.current_altitude:.1f}m", (cx - 70, FRAME_HEIGHT - 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150, 150, 150), 1)
        
        # Timestamp
        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        cv2.putText(frame, timestamp, (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (100, 255, 100), 1)
        
        return frame
    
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
        """Run object detection on frame — Hailo NPU when loaded, else CPU YOLO."""
        if frame is None:
            return []
        if self.hailo_detector is None and self.yolo_model is None:
            return []

        try:
            start_time = time.time()
            detections: List[Detection] = []

            if self.hailo_detector is not None:
                # Hailo NPU path — returns detection dicts, wrap into our dataclass.
                for d in self.hailo_detector.infer(frame):
                    detections.append(Detection(
                        class_name=d["class_name"],
                        confidence=d["confidence"],
                        bbox=d["bbox"],
                        class_id=d["class_id"],
                    ))
                inference_time = (time.time() - start_time) * 1000
            else:
                results = self.yolo_model(frame, verbose=False)
                inference_time = (time.time() - start_time) * 1000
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
            
            # Apply tracking if enabled
            if self.tracking_enabled:
                detections = self._update_tracks(detections)
            
            # Update scene analysis
            self._analyze_scene(detections)
            
            with self._lock:
                self.last_detections = detections
                self.total_detections += len(detections)
            
            return detections
            
        except Exception as e:
            logger.error(f"Detection error: {e}")
            return []
    
    def _update_tracks(self, detections: List[Detection]) -> List[Detection]:
        """Update object tracking with new detections"""
        current_time = time.time()
        
        # Simple IoU-based tracking
        for det in detections:
            best_match_id = None
            best_iou = 0.3  # Minimum IoU threshold
            
            for track_id, tracked in self.tracked_objects.items():
                if tracked.class_name == det.class_name:
                    iou = self._calculate_iou(det.bbox, tracked.bbox)
                    if iou > best_iou:
                        best_iou = iou
                        best_match_id = track_id
            
            if best_match_id is not None:
                # Update existing track
                tracked = self.tracked_objects[best_match_id]
                tracked.bbox = det.bbox
                tracked.last_seen = current_time
                tracked.frames_visible += 1
                tracked.confidence_avg = (tracked.confidence_avg * (tracked.frames_visible - 1) + det.confidence) / tracked.frames_visible
                det.track_id = best_match_id
            else:
                # Create new track
                det.track_id = self.next_track_id
                self.tracked_objects[self.next_track_id] = TrackedObject(
                    track_id=self.next_track_id,
                    class_name=det.class_name,
                    bbox=det.bbox,
                    first_seen=current_time,
                    last_seen=current_time,
                    confidence_avg=det.confidence
                )
                self.next_track_id += 1
        
        # Remove stale tracks
        stale_ids = [
            tid for tid, t in self.tracked_objects.items()
            if current_time - t.last_seen > self.track_max_age / 30.0  # Convert frames to seconds
        ]
        for tid in stale_ids:
            del self.tracked_objects[tid]
        
        return detections
    
    def _calculate_iou(self, box1: List[int], box2: List[int]) -> float:
        """Calculate Intersection over Union between two boxes"""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])
        
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        
        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])
        union = area1 + area2 - intersection
        
        return intersection / union if union > 0 else 0
    
    def _analyze_scene(self, detections: List[Detection]):
        """Analyze scene based on detections"""
        person_count = sum(1 for d in detections if d.class_name == 'person' or d.class_name == 'Person')
        vehicle_classes = {'car', 'truck', 'bus', 'motorcycle', 'bicycle', 'LightVehicle', 'Truck', 'Bus', 'Bike', 'Boat'}
        vehicle_count = sum(1 for d in detections if d.class_name in vehicle_classes)
        
        # Track person count history
        self.person_count_history.append(person_count)
        if len(self.person_count_history) > 30:
            self.person_count_history.pop(0)
        
        # Determine crowding level
        if person_count >= 10:
            crowding = "high"
        elif person_count >= 5:
            crowding = "medium"
        else:
            crowding = "low"
        
        # Detect anomalies
        anomaly_detected = False
        anomaly_type = None
        
        # Sudden crowd change
        if len(self.person_count_history) >= 10:
            avg_count = sum(self.person_count_history[-10:]) / 10
            if person_count > avg_count * 2 and person_count > 3:
                anomaly_detected = True
                anomaly_type = "sudden_crowd_increase"
        
        # Unusual object combinations (from NIS Protocol)
        detected_classes = {d.class_name.lower() for d in detections}
        unusual_combos = [
            {"dog", "keyboard"},
            {"cat", "sink"},
        ]
        for combo in unusual_combos:
            if combo.issubset(detected_classes):
                anomaly_detected = True
                anomaly_type = "unusual_object_combination"
                break
        
        # Determine scene type
        if vehicle_count > person_count and vehicle_count > 2:
            scene_type = "traffic"
        elif person_count > 5:
            scene_type = "crowded"
        elif person_count > 0:
            scene_type = "occupied"
        else:
            scene_type = "empty"
        
        self.scene_analysis = SceneAnalysis(
            person_count=person_count,
            vehicle_count=vehicle_count,
            anomaly_detected=anomaly_detected,
            anomaly_type=anomaly_type,
            scene_type=scene_type,
            crowding_level=crowding
        )
    
    def get_dominant_color(self, frame: Any, bbox: List[int]) -> Optional[List[int]]:
        """Get dominant color in a bounding box region"""
        if frame is None or not CV2_AVAILABLE:
            return None
        
        try:
            x1, y1, x2, y2 = bbox
            h, w = frame.shape[:2]
            roi = frame[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
            if roi.size > 0:
                avg_color = np.mean(roi.reshape(-1, 3), axis=0).astype(int).tolist()
                return avg_color
        except:
            pass
        return None
    
    def get_tracked_objects(self) -> List[Dict[str, Any]]:
        """Get all currently tracked objects"""
        return [
            {
                "track_id": t.track_id,
                "class_name": t.class_name,
                "bbox": t.bbox,
                "duration_seconds": round(time.time() - t.first_seen, 2),
                "frames_visible": t.frames_visible,
                "confidence_avg": round(t.confidence_avg, 3)
            }
            for t in self.tracked_objects.values()
        ]
    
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
        status = {
            "running": self.running,
            "camera_open": self.camera is not None and self.camera.isOpened() if self.camera else False,
            "yolo_loaded": self.yolo_model is not None,
            "hailo_loaded": self.hailo_detector is not None,
            "hailo_available": HAILO_AVAILABLE,
            "model_type": self.model_type,
            "use_waldo": self.use_waldo,
            "frame_id": self.frame_id,
            "fps": round(self.fps, 1),
            "total_frames": self.total_frames,
            "total_detections": self.total_detections,
            "motion_enabled": self.motion_enabled,
            "motion_detected": self.motion_detected,
            "tracking_enabled": self.tracking_enabled,
            "tracked_objects_count": len(self.tracked_objects),
            "cv2_available": CV2_AVAILABLE,
            "yolo_available": YOLO_AVAILABLE
        }
        
        # Add scene analysis if available
        if self.scene_analysis:
            status["scene_analysis"] = asdict(self.scene_analysis)
        
        return status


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


# ============ TRACKING ENDPOINTS ============

@app.get("/tracking")
async def get_tracking_status():
    """Get object tracking status"""
    return {
        "enabled": vision_service.tracking_enabled,
        "tracked_objects_count": len(vision_service.tracked_objects),
        "next_track_id": vision_service.next_track_id
    }


@app.post("/tracking/enable")
async def enable_tracking():
    """Enable object tracking"""
    vision_service.tracking_enabled = True
    return {"tracking_enabled": True}


@app.post("/tracking/disable")
async def disable_tracking():
    """Disable object tracking"""
    vision_service.tracking_enabled = False
    vision_service.tracked_objects.clear()
    return {"tracking_enabled": False}


@app.get("/tracking/objects")
async def get_tracked_objects():
    """Get all currently tracked objects"""
    return {
        "timestamp": datetime.now().isoformat(),
        "tracked_objects": vision_service.get_tracked_objects()
    }


# ============ SCENE ANALYSIS ENDPOINTS ============

@app.get("/scene")
async def get_scene_analysis():
    """Get current scene analysis"""
    if vision_service.scene_analysis is None:
        return {"scene_analysis": None, "message": "No scene analysis available yet"}
    
    return {
        "timestamp": datetime.now().isoformat(),
        "scene_analysis": asdict(vision_service.scene_analysis)
    }


@app.get("/scene/persons")
async def get_person_count():
    """Get person count and history"""
    return {
        "timestamp": datetime.now().isoformat(),
        "current_count": vision_service.scene_analysis.person_count if vision_service.scene_analysis else 0,
        "history": vision_service.person_count_history[-30:],
        "crowding_level": vision_service.scene_analysis.crowding_level if vision_service.scene_analysis else "unknown"
    }


@app.get("/scene/anomalies")
async def get_anomalies():
    """Get anomaly detection status"""
    if vision_service.scene_analysis is None:
        return {"anomaly_detected": False, "anomaly_type": None}
    
    return {
        "timestamp": datetime.now().isoformat(),
        "anomaly_detected": vision_service.scene_analysis.anomaly_detected,
        "anomaly_type": vision_service.scene_analysis.anomaly_type,
        "scene_type": vision_service.scene_analysis.scene_type
    }


@app.get("/stream")
async def video_stream():
    """MJPEG video stream - shows test pattern if no camera"""
    if not vision_service.running:
        raise HTTPException(status_code=503, detail="Vision service not running")
    
    def generate():
        while vision_service.running:
            frame = vision_service.current_frame
            
            # Use test pattern if no camera frame available
            if frame is None:
                frame = vision_service.generate_test_pattern()
            
            if frame is not None:
                # Draw detections if available (real detections only, not mock)
                if vision_service.last_detections and vision_service.current_frame is not None:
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
                
                msg = {
                    "type": "frame",
                    "frame_id": vision_service.frame_id,
                    "timestamp": datetime.now().isoformat(),
                    "fps": vision_service.fps,
                    "detections": [asdict(d) for d in vision_service.last_detections],
                    "motion_detected": vision_service.motion_detected,
                    "tracked_objects_count": len(vision_service.tracked_objects)
                }
                
                # Add scene analysis if available
                if vision_service.scene_analysis:
                    msg["scene_analysis"] = asdict(vision_service.scene_analysis)
                
                await websocket.send_json(msg)
            
            await asyncio.sleep(0.1)
            
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
    finally:
        await websocket.close()


# ============ MODEL MANAGEMENT ENDPOINTS ============

@app.get("/model")
async def get_model_info():
    """Get current model information"""
    model_info = {
        "model_type": vision_service.model_type,
        "model_loaded": vision_service.yolo_model is not None,
        "use_waldo": vision_service.use_waldo,
        "yolo_model_path": YOLO_MODEL,
        "waldo_model": "StephanST/WALDO30"
    }
    
    if vision_service.model_type == "waldo":
        model_info["classes"] = WALDO_CLASSES
        model_info["description"] = "WALDO v3.0 - Drone/overhead imagery detection"
    elif vision_service.model_type == "yolo":
        model_info["description"] = f"YOLOv8 - Standard object detection ({YOLO_MODEL})"
    
    return model_info


@app.post("/model/switch")
async def switch_model(use_waldo: bool = False):
    """Switch between YOLO and WALDO models"""
    if not YOLO_AVAILABLE:
        raise HTTPException(status_code=503, detail="YOLO/ultralytics not available")
    
    vision_service.use_waldo = use_waldo
    
    # Reload the model
    try:
        if use_waldo:
            logger.info("Switching to WALDO model...")
            vision_service.yolo_model = YOLO("StephanST/WALDO30")
            vision_service.model_type = "waldo"
        else:
            logger.info(f"Switching to YOLO model ({YOLO_MODEL})...")
            vision_service.yolo_model = YOLO(YOLO_MODEL)
            vision_service.model_type = "yolo"
        
        return {
            "status": "success",
            "model_type": vision_service.model_type,
            "use_waldo": vision_service.use_waldo
        }
    except Exception as e:
        logger.error(f"Failed to switch model: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/model/classes")
async def get_model_classes():
    """Get available detection classes for current model"""
    if not vision_service.yolo_model:
        raise HTTPException(status_code=503, detail="No model loaded")
    
    if vision_service.model_type == "waldo":
        return {
            "model_type": "waldo",
            "classes": WALDO_CLASSES,
            "description": "WALDO v3.0 classes for drone/overhead detection"
        }
    else:
        # Get classes from YOLO model
        try:
            classes = vision_service.yolo_model.names
            return {
                "model_type": "yolo",
                "classes": classes,
                "description": f"YOLOv8 COCO classes ({len(classes)} classes)"
            }
        except:
            return {
                "model_type": "yolo",
                "classes": {},
                "description": "Unable to retrieve class names"
            }


# ============ ALTITUDE-BASED MODEL SWITCHING ============

@app.post("/altitude")
async def update_altitude(altitude: float):
    """
    Update current altitude for automatic YOLO<->WALDO model switching.
    
    - Below 20m: Uses YOLO (ground-level detection)
    - Above 30m: Uses WALDO (aerial/overhead detection)
    - Hysteresis prevents rapid switching
    
    Call this from flight controller telemetry.
    """
    vision_service.update_altitude(altitude)
    return {
        "altitude": altitude,
        "model_type": vision_service.model_type,
        "auto_switch_enabled": vision_service.auto_model_switch,
        "thresholds": {
            "waldo_above": vision_service.ALTITUDE_WALDO_THRESHOLD,
            "yolo_below": vision_service.ALTITUDE_YOLO_THRESHOLD
        }
    }


@app.post("/altitude/auto_switch")
async def set_auto_switch(enabled: bool = True):
    """Enable or disable automatic altitude-based model switching"""
    vision_service.auto_model_switch = enabled
    return {
        "auto_switch_enabled": enabled,
        "current_model": vision_service.model_type
    }


@app.get("/altitude")
async def get_altitude_status():
    """Get current altitude and model switching status"""
    return {
        "altitude": vision_service.current_altitude,
        "model_type": vision_service.model_type,
        "use_waldo": vision_service.use_waldo,
        "auto_switch_enabled": vision_service.auto_model_switch,
        "switch_pending": vision_service._model_switch_pending,
        "thresholds": {
            "waldo_above": vision_service.ALTITUDE_WALDO_THRESHOLD,
            "yolo_below": vision_service.ALTITUDE_YOLO_THRESHOLD
        }
    }


# ============ FEDERATION ENDPOINTS ============

@app.post("/federation/detect")
async def federation_detect(image_base64: str = None):
    """
    Accept detection request from federation (other nodes).
    Used for distributed vision processing.
    """
    if not vision_service.yolo_model:
        raise HTTPException(status_code=503, detail="YOLO model not loaded")
    
    if not image_base64:
        raise HTTPException(status_code=400, detail="image_base64 required")
    
    try:
        # Decode base64 image
        import numpy as np
        image_bytes = base64.b64decode(image_base64)
        nparr = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if frame is None:
            raise HTTPException(status_code=400, detail="Invalid image data")
        
        # Run detection
        start_time = time.time()
        detections = vision_service.detect_objects(frame)
        inference_time = (time.time() - start_time) * 1000
        
        return {
            "status": "success",
            "inference_time_ms": round(inference_time, 2),
            "detections": [asdict(d) for d in detections],
            "scene_analysis": asdict(vision_service.scene_analysis) if vision_service.scene_analysis else None
        }
        
    except Exception as e:
        logger.error(f"Federation detect error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/federation/capabilities")
async def get_capabilities():
    """Report vision capabilities for federation discovery"""
    return {
        "service": "vision",
        "version": "1.0.0",
        "capabilities": {
            "object_detection": vision_service.yolo_model is not None,
            "motion_detection": True,
            "object_tracking": vision_service.tracking_enabled,
            "scene_analysis": True,
            "waldo_drone_detection": vision_service.use_waldo,
            "video_streaming": True
        },
        "model": YOLO_MODEL,
        "frame_size": f"{FRAME_WIDTH}x{FRAME_HEIGHT}",
        "status": "ready" if vision_service.running else "stopped"
    }


async def offload_detection_to_federation(image_base64: str) -> Optional[Dict]:
    """
    Offload detection to another node in the federation.
    Used when local resources are constrained.
    """
    try:
        import httpx
        
        # Query federation for nodes with vision capability
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get("http://localhost:8002/nodes/capability/vision")
            if response.status_code != 200:
                return None
            
            nodes = response.json()
            if not nodes:
                return None
            
            # Try each node
            for node in nodes:
                try:
                    node_url = f"http://{node['address']}:{node.get('port', 8004)}/federation/detect"
                    result = await client.post(
                        node_url,
                        json={"image_base64": image_base64},
                        timeout=30.0
                    )
                    if result.status_code == 200:
                        data = result.json()
                        data["processed_by"] = node["node_id"]
                        return data
                except:
                    continue
            
            return None
            
    except Exception as e:
        logger.error(f"Federation offload error: {e}")
        return None


# ============================================================================
# LEARNING SYSTEM INTEGRATION
# ============================================================================

async def capture_vision_training(scenario: str, detections: List[Dict], action: str):
    """Capture vision detection scenario for training"""
    try:
        detection_summary = ", ".join([f"{d.get('class_name', 'object')} ({d.get('confidence', 0):.2f})" for d in detections[:5]])
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Vision scenario: {scenario}\nDetected objects: {detection_summary}",
                    "response": f"Recommended action: {action}",
                    "domain": "smart_home",
                    "teacher_provider": "vision_system"
                }
            )
            logger.info(f"🎓 Vision training captured: {scenario[:30]}...")
    except Exception as e:
        logger.warning(f"Failed to capture vision training: {e}")


@app.post("/vision/train")
async def add_vision_training(scenario: str, detections: List[Dict], action: str):
    """Manually add vision training example"""
    await capture_vision_training(scenario, detections, action)
    return {"status": "captured", "scenario": scenario}


@app.post("/vision/learn_anomaly")
async def learn_from_anomaly(anomaly_type: str, context: Dict, response_taken: str):
    """Learn from detected anomalies"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Vision anomaly detected: {anomaly_type}\nContext: {json.dumps(context)}",
                    "response": f"Response taken: {response_taken}",
                    "domain": "smart_home",
                    "teacher_provider": "vision_anomaly"
                }
            )
        return {"status": "learned", "anomaly_type": anomaly_type}
    except Exception as e:
        return {"status": "error", "error": str(e)}


@app.post("/vision/learn_person")
async def learn_person_behavior(person_id: str, behavior: str, zone: str, action: str):
    """Learn from person detection and behavior"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": f"Person detected: {person_id}\nBehavior: {behavior}\nZone: {zone}",
                    "response": f"System action: {action}",
                    "domain": "smart_home",
                    "teacher_provider": "vision_person_tracking"
                }
            )
        return {"status": "learned", "person_id": person_id}
    except Exception as e:
        return {"status": "error", "error": str(e)}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
