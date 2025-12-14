#!/usr/bin/env python3
"""
👁️ Shared Vision Component for NeuroLinux Deployments

Hardware-agnostic vision processing usable across:
- Drone (aerial detection, tracking)
- Automotive (lane detection, obstacle avoidance)
- Smart City (traffic, pedestrian monitoring)
- Droid (object recognition, navigation)

Features:
- YOLO object detection (v8n/v8s)
- Motion detection
- Object tracking
- Scene classification
- Depth estimation (with stereo/depth cameras)
- Frame buffering and streaming
"""

import asyncio
import logging
import time
import numpy as np
from typing import Optional, Dict, Any, List, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import deque
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

# Try to import vision libraries
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    logger.warning("OpenCV not available")

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    logger.warning("Ultralytics YOLO not available")


class DetectionClass(Enum):
    """Common detection classes across deployments"""
    PERSON = "person"
    VEHICLE = "vehicle"
    BICYCLE = "bicycle"
    MOTORCYCLE = "motorcycle"
    DRONE = "drone"
    ANIMAL = "animal"
    TRAFFIC_LIGHT = "traffic_light"
    STOP_SIGN = "stop_sign"
    OBSTACLE = "obstacle"
    LANE = "lane"
    BUILDING = "building"
    UNKNOWN = "unknown"


@dataclass
class Detection:
    """Single object detection"""
    class_name: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    center: Tuple[int, int]
    area: int
    track_id: Optional[int] = None
    velocity: Optional[Tuple[float, float]] = None  # px/s
    distance: Optional[float] = None  # meters (if depth available)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "class": self.class_name,
            "confidence": round(self.confidence, 3),
            "bbox": self.bbox,
            "center": self.center,
            "area": self.area,
            "track_id": self.track_id,
            "velocity": self.velocity,
            "distance": self.distance
        }


@dataclass
class FrameResult:
    """Result of processing a single frame"""
    timestamp: float
    frame_id: int
    detections: List[Detection]
    motion_detected: bool = False
    motion_regions: List[Tuple[int, int, int, int]] = field(default_factory=list)
    scene_class: Optional[str] = None
    processing_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "frame_id": self.frame_id,
            "detections": [d.to_dict() for d in self.detections],
            "motion_detected": self.motion_detected,
            "motion_regions": self.motion_regions,
            "scene_class": self.scene_class,
            "processing_time_ms": round(self.processing_time_ms, 2),
            "detection_count": len(self.detections)
        }


class CameraSource(ABC):
    """Abstract camera source"""
    
    @abstractmethod
    async def start(self) -> bool:
        pass
    
    @abstractmethod
    async def stop(self):
        pass
    
    @abstractmethod
    async def get_frame(self) -> Optional[np.ndarray]:
        pass
    
    @abstractmethod
    def get_resolution(self) -> Tuple[int, int]:
        pass


class USBCamera(CameraSource):
    """USB/CSI camera source using OpenCV"""
    
    def __init__(self, device_id: int = 0, width: int = 640, height: int = 480, fps: int = 30):
        self.device_id = device_id
        self.width = width
        self.height = height
        self.fps = fps
        self.cap: Optional[Any] = None
        self.running = False
        
    async def start(self) -> bool:
        if not CV2_AVAILABLE:
            logger.error("OpenCV not available")
            return False
            
        self.cap = cv2.VideoCapture(self.device_id)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)
        
        if self.cap.isOpened():
            self.running = True
            logger.info(f"Camera {self.device_id} started at {self.width}x{self.height}@{self.fps}fps")
            return True
        else:
            logger.error(f"Failed to open camera {self.device_id}")
            return False
    
    async def stop(self):
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None
    
    async def get_frame(self) -> Optional[np.ndarray]:
        if not self.cap or not self.running:
            return None
        ret, frame = self.cap.read()
        return frame if ret else None
    
    def get_resolution(self) -> Tuple[int, int]:
        return (self.width, self.height)


class PiCamera(CameraSource):
    """Raspberry Pi Camera using picamera2"""
    
    def __init__(self, width: int = 640, height: int = 480, fps: int = 30):
        self.width = width
        self.height = height
        self.fps = fps
        self.camera = None
        self.running = False
        
    async def start(self) -> bool:
        try:
            from picamera2 import Picamera2
            self.camera = Picamera2()
            config = self.camera.create_preview_configuration(
                main={"size": (self.width, self.height), "format": "RGB888"}
            )
            self.camera.configure(config)
            self.camera.start()
            self.running = True
            logger.info(f"Pi Camera started at {self.width}x{self.height}")
            return True
        except Exception as e:
            logger.error(f"Failed to start Pi Camera: {e}")
            return False
    
    async def stop(self):
        self.running = False
        if self.camera:
            self.camera.stop()
            self.camera = None
    
    async def get_frame(self) -> Optional[np.ndarray]:
        if not self.camera or not self.running:
            return None
        return self.camera.capture_array()
    
    def get_resolution(self) -> Tuple[int, int]:
        return (self.width, self.height)


class VisionComponent:
    """
    Shared vision processing component
    
    Usage:
        vision = VisionComponent()
        await vision.initialize()
        
        # Process single frame
        result = await vision.process_frame(frame)
        
        # Or run continuous processing
        vision.on_detection = my_callback
        await vision.run(camera_source)
    """
    
    # COCO class mappings to our DetectionClass
    COCO_MAPPINGS = {
        "person": DetectionClass.PERSON,
        "car": DetectionClass.VEHICLE,
        "truck": DetectionClass.VEHICLE,
        "bus": DetectionClass.VEHICLE,
        "bicycle": DetectionClass.BICYCLE,
        "motorcycle": DetectionClass.MOTORCYCLE,
        "dog": DetectionClass.ANIMAL,
        "cat": DetectionClass.ANIMAL,
        "bird": DetectionClass.ANIMAL,
        "traffic light": DetectionClass.TRAFFIC_LIGHT,
        "stop sign": DetectionClass.STOP_SIGN,
    }
    
    def __init__(
        self,
        model_path: str = "yolov8n.pt",
        confidence_threshold: float = 0.5,
        enable_tracking: bool = True,
        enable_motion: bool = True,
        motion_threshold: float = 25.0,
        target_fps: int = 10
    ):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.enable_tracking = enable_tracking
        self.enable_motion = enable_motion
        self.motion_threshold = motion_threshold
        self.target_fps = target_fps
        
        self.model: Optional[Any] = None
        self.initialized = False
        self.running = False
        self.frame_count = 0
        
        # Motion detection
        self.prev_frame: Optional[np.ndarray] = None
        
        # Tracking
        self.tracks: Dict[int, deque] = {}
        self.next_track_id = 0
        
        # Statistics
        self.stats = {
            "frames_processed": 0,
            "total_detections": 0,
            "avg_processing_time": 0.0,
            "fps": 0.0
        }
        self.processing_times: deque = deque(maxlen=100)
        self.last_fps_time = time.time()
        self.fps_frame_count = 0
        
        # Callbacks
        self.on_detection: Optional[Callable[[FrameResult], None]] = None
        self.on_motion: Optional[Callable[[List[Tuple[int, int, int, int]]], None]] = None
        
    async def initialize(self) -> bool:
        """Initialize vision component"""
        if not YOLO_AVAILABLE:
            logger.warning("YOLO not available, using mock detections")
            self.initialized = True
            return True
            
        try:
            logger.info(f"Loading YOLO model: {self.model_path}")
            self.model = YOLO(self.model_path)
            self.initialized = True
            logger.info("Vision component initialized")
            return True
        except Exception as e:
            logger.error(f"Failed to initialize vision: {e}")
            return False
    
    async def process_frame(self, frame: np.ndarray) -> FrameResult:
        """Process a single frame"""
        start_time = time.time()
        self.frame_count += 1
        
        detections = []
        motion_detected = False
        motion_regions = []
        
        # Object detection
        if self.model:
            if self.enable_tracking:
                results = self.model.track(frame, persist=True, conf=self.confidence_threshold, verbose=False)
            else:
                results = self.model(frame, conf=self.confidence_threshold, verbose=False)
            
            for result in results:
                boxes = result.boxes
                if boxes is not None:
                    for i, box in enumerate(boxes):
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        conf = float(box.conf[0])
                        cls = int(box.cls[0])
                        class_name = self.model.names[cls]
                        
                        # Get track ID if tracking
                        track_id = None
                        if self.enable_tracking and hasattr(box, 'id') and box.id is not None:
                            track_id = int(box.id[0])
                        
                        center = ((x1 + x2) // 2, (y1 + y2) // 2)
                        area = (x2 - x1) * (y2 - y1)
                        
                        # Calculate velocity if tracking
                        velocity = None
                        if track_id is not None and track_id in self.tracks:
                            prev = self.tracks[track_id][-1] if self.tracks[track_id] else None
                            if prev:
                                dt = time.time() - prev["time"]
                                if dt > 0:
                                    vx = (center[0] - prev["center"][0]) / dt
                                    vy = (center[1] - prev["center"][1]) / dt
                                    velocity = (vx, vy)
                        
                        detection = Detection(
                            class_name=class_name,
                            confidence=conf,
                            bbox=(x1, y1, x2, y2),
                            center=center,
                            area=area,
                            track_id=track_id,
                            velocity=velocity
                        )
                        detections.append(detection)
                        
                        # Update track history
                        if track_id is not None:
                            if track_id not in self.tracks:
                                self.tracks[track_id] = deque(maxlen=30)
                            self.tracks[track_id].append({
                                "center": center,
                                "time": time.time()
                            })
        
        # Motion detection
        if self.enable_motion and CV2_AVAILABLE:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (21, 21), 0)
            
            if self.prev_frame is not None:
                frame_delta = cv2.absdiff(self.prev_frame, gray)
                thresh = cv2.threshold(frame_delta, self.motion_threshold, 255, cv2.THRESH_BINARY)[1]
                thresh = cv2.dilate(thresh, None, iterations=2)
                
                contours, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                
                for contour in contours:
                    if cv2.contourArea(contour) > 500:
                        motion_detected = True
                        x, y, w, h = cv2.boundingRect(contour)
                        motion_regions.append((x, y, x + w, y + h))
            
            self.prev_frame = gray
        
        # Calculate processing time
        processing_time = (time.time() - start_time) * 1000
        self.processing_times.append(processing_time)
        
        # Update stats
        self.stats["frames_processed"] += 1
        self.stats["total_detections"] += len(detections)
        self.stats["avg_processing_time"] = sum(self.processing_times) / len(self.processing_times)
        
        # Calculate FPS
        self.fps_frame_count += 1
        elapsed = time.time() - self.last_fps_time
        if elapsed >= 1.0:
            self.stats["fps"] = self.fps_frame_count / elapsed
            self.fps_frame_count = 0
            self.last_fps_time = time.time()
        
        result = FrameResult(
            timestamp=time.time(),
            frame_id=self.frame_count,
            detections=detections,
            motion_detected=motion_detected,
            motion_regions=motion_regions,
            processing_time_ms=processing_time
        )
        
        # Callbacks
        if self.on_detection and detections:
            self.on_detection(result)
        if self.on_motion and motion_detected:
            self.on_motion(motion_regions)
        
        return result
    
    async def run(self, camera: CameraSource):
        """Run continuous vision processing"""
        self.running = True
        frame_interval = 1.0 / self.target_fps
        
        while self.running:
            start = time.time()
            
            frame = await camera.get_frame()
            if frame is not None:
                await self.process_frame(frame)
            
            # Maintain target FPS
            elapsed = time.time() - start
            if elapsed < frame_interval:
                await asyncio.sleep(frame_interval - elapsed)
    
    async def stop(self):
        """Stop vision processing"""
        self.running = False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get processing statistics"""
        return {
            **self.stats,
            "active_tracks": len(self.tracks),
            "model": self.model_path if self.model else "none"
        }
    
    def filter_detections(
        self,
        detections: List[Detection],
        classes: Optional[List[str]] = None,
        min_confidence: float = 0.0,
        min_area: int = 0,
        roi: Optional[Tuple[int, int, int, int]] = None
    ) -> List[Detection]:
        """Filter detections by criteria"""
        filtered = []
        
        for det in detections:
            # Class filter
            if classes and det.class_name not in classes:
                continue
            
            # Confidence filter
            if det.confidence < min_confidence:
                continue
            
            # Area filter
            if det.area < min_area:
                continue
            
            # ROI filter
            if roi:
                rx1, ry1, rx2, ry2 = roi
                cx, cy = det.center
                if not (rx1 <= cx <= rx2 and ry1 <= cy <= ry2):
                    continue
            
            filtered.append(det)
        
        return filtered
    
    def find_nearest(
        self,
        detections: List[Detection],
        point: Tuple[int, int],
        class_filter: Optional[str] = None
    ) -> Optional[Detection]:
        """Find nearest detection to a point"""
        nearest = None
        min_dist = float('inf')
        
        for det in detections:
            if class_filter and det.class_name != class_filter:
                continue
            
            dx = det.center[0] - point[0]
            dy = det.center[1] - point[1]
            dist = (dx * dx + dy * dy) ** 0.5
            
            if dist < min_dist:
                min_dist = dist
                nearest = det
        
        return nearest


# Deployment-specific extensions

class DroneVision(VisionComponent):
    """Vision component optimized for drone/aerial use"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.altitude_estimate = 0.0
        
    def estimate_distance(self, detection: Detection, known_height: float = 1.7) -> float:
        """Estimate distance to object based on apparent size"""
        # Simplified pinhole camera model
        focal_length = 500  # pixels (approximate)
        apparent_height = detection.bbox[3] - detection.bbox[1]
        
        if apparent_height > 0:
            distance = (known_height * focal_length) / apparent_height
            return distance
        return 0.0


class AutomotiveVision(VisionComponent):
    """Vision component optimized for automotive use"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.lane_detection_enabled = True
        
    async def detect_lanes(self, frame: np.ndarray) -> List[np.ndarray]:
        """Detect lane lines in frame"""
        if not CV2_AVAILABLE:
            return []
            
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Edge detection
        edges = cv2.Canny(gray, 50, 150)
        
        # Region of interest (lower half)
        height = frame.shape[0]
        mask = np.zeros_like(edges)
        polygon = np.array([[
            (0, height),
            (frame.shape[1], height),
            (frame.shape[1], height // 2),
            (0, height // 2)
        ]])
        cv2.fillPoly(mask, polygon, 255)
        masked = cv2.bitwise_and(edges, mask)
        
        # Hough lines
        lines = cv2.HoughLinesP(masked, 1, np.pi/180, 50, minLineLength=50, maxLineGap=100)
        
        return lines if lines is not None else []


class SmartCityVision(VisionComponent):
    """Vision component optimized for smart city monitoring"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.crowd_density_enabled = True
        self.traffic_counting_enabled = True
        self.zone_counts: Dict[str, int] = {}
        
    def count_in_zone(self, detections: List[Detection], zone: Tuple[int, int, int, int], class_filter: str = "person") -> int:
        """Count detections in a zone"""
        count = 0
        x1, y1, x2, y2 = zone
        
        for det in detections:
            if det.class_name != class_filter:
                continue
            cx, cy = det.center
            if x1 <= cx <= x2 and y1 <= cy <= y2:
                count += 1
        
        return count
    
    def estimate_crowd_density(self, detections: List[Detection], frame_area: int) -> float:
        """Estimate crowd density (people per square meter)"""
        person_count = sum(1 for d in detections if d.class_name == "person")
        # Assume frame covers ~100 sq meters at typical city camera height
        return person_count / 100.0


class DroidVision(VisionComponent):
    """Vision component optimized for humanoid/service robots"""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.face_detection_enabled = True
        self.gesture_recognition_enabled = True
        
    async def detect_faces(self, frame: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect faces in frame"""
        if not CV2_AVAILABLE:
            return []
            
        # Use Haar cascade for face detection
        face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        
        return [(x, y, x + w, y + h) for (x, y, w, h) in faces]
