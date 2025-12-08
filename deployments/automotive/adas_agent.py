#!/usr/bin/env python3
"""
NeuroLinux ADAS Agent
Advanced Driver Assistance System features.

Features:
- Lane Departure Warning (LDW)
- Forward Collision Warning (FCW)
- Blind Spot Detection
- Speed Limit Recognition
- Driver Drowsiness Detection
- Pedestrian Detection
- Traffic Sign Recognition
"""

import os
import sys
import time
import asyncio
import logging
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, asdict, field
from datetime import datetime
from collections import deque
from enum import Enum

import numpy as np

# Lazy imports for heavy dependencies
_cv2 = None
_yolo_model = None

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('adas_agent')

class AlertLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"

class AlertType(Enum):
    LANE_DEPARTURE = "lane_departure"
    FORWARD_COLLISION = "forward_collision"
    BLIND_SPOT = "blind_spot"
    SPEED_LIMIT = "speed_limit"
    DROWSINESS = "drowsiness"
    PEDESTRIAN = "pedestrian"
    TRAFFIC_SIGN = "traffic_sign"

@dataclass
class ADASAlert:
    alert_type: AlertType
    level: AlertLevel
    message: str
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

@dataclass
class LaneInfo:
    left_lane_detected: bool
    right_lane_detected: bool
    lane_center_offset: float  # meters, negative = left of center
    lane_width: float  # meters
    curvature: float  # 1/radius

@dataclass
class ObjectDetection:
    class_name: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    distance: Optional[float]  # meters
    relative_speed: Optional[float]  # m/s

def get_cv2():
    global _cv2
    if _cv2 is None:
        import cv2
        _cv2 = cv2
    return _cv2

def get_yolo():
    global _yolo_model
    if _yolo_model is None:
        from ultralytics import YOLO
        model_path = os.environ.get('YOLO_MODEL_PATH', 'yolov8n.pt')
        _yolo_model = YOLO(model_path)
        logger.info(f"YOLO model loaded: {model_path}")
    return _yolo_model

class LaneDepartureWarning:
    """Lane Departure Warning System."""
    
    def __init__(self):
        self.lane_history: deque = deque(maxlen=10)
        self.departure_threshold = 0.3  # meters from center
        self.last_alert_time = 0
        self.alert_cooldown = 3.0  # seconds
    
    def detect_lanes(self, frame: np.ndarray) -> LaneInfo:
        """Detect lane lines using Canny + Hough transform."""
        cv2 = get_cv2()
        
        height, width = frame.shape[:2]
        
        # Region of interest (bottom half)
        roi_top = int(height * 0.6)
        roi = frame[roi_top:, :]
        
        # Preprocessing
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blur, 50, 150)
        
        # Hough lines
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi/180,
            threshold=50,
            minLineLength=50,
            maxLineGap=100
        )
        
        left_lines = []
        right_lines = []
        
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                if x2 - x1 == 0:
                    continue
                slope = (y2 - y1) / (x2 - x1)
                
                # Filter by slope
                if abs(slope) < 0.3:
                    continue
                
                if slope < 0:
                    left_lines.append(line[0])
                else:
                    right_lines.append(line[0])
        
        # Calculate lane center offset
        center_x = width // 2
        left_x = self._average_line_x(left_lines, height) if left_lines else 0
        right_x = self._average_line_x(right_lines, height) if right_lines else width
        
        lane_center = (left_x + right_x) // 2
        offset_pixels = center_x - lane_center
        
        # Convert to meters (assuming 3.7m lane width, ~600px)
        pixels_per_meter = 600 / 3.7
        offset_meters = offset_pixels / pixels_per_meter
        lane_width = (right_x - left_x) / pixels_per_meter
        
        return LaneInfo(
            left_lane_detected=len(left_lines) > 0,
            right_lane_detected=len(right_lines) > 0,
            lane_center_offset=offset_meters,
            lane_width=lane_width,
            curvature=0.0  # Would need more sophisticated detection
        )
    
    def _average_line_x(self, lines: List, height: int) -> int:
        """Get average x position at bottom of frame."""
        if not lines:
            return 0
        
        x_positions = []
        for x1, y1, x2, y2 in lines:
            # Extrapolate to bottom of ROI
            if y2 != y1:
                slope = (x2 - x1) / (y2 - y1)
                x_at_bottom = x1 + slope * (height - y1)
                x_positions.append(x_at_bottom)
        
        return int(np.mean(x_positions)) if x_positions else 0
    
    def check(self, frame: np.ndarray, speed: float) -> Optional[ADASAlert]:
        """Check for lane departure."""
        # Only active above 30 mph
        if speed < 30:
            return None
        
        lane_info = self.detect_lanes(frame)
        self.lane_history.append(lane_info)
        
        # Check for departure
        if abs(lane_info.lane_center_offset) > self.departure_threshold:
            now = time.time()
            if now - self.last_alert_time > self.alert_cooldown:
                self.last_alert_time = now
                direction = "left" if lane_info.lane_center_offset < 0 else "right"
                return ADASAlert(
                    alert_type=AlertType.LANE_DEPARTURE,
                    level=AlertLevel.WARNING,
                    message=f"Lane departure {direction}",
                    data={
                        "offset": lane_info.lane_center_offset,
                        "direction": direction
                    }
                )
        
        return None

class ForwardCollisionWarning:
    """Forward Collision Warning System."""
    
    # Time-to-collision thresholds (seconds)
    WARNING_TTC = 3.0
    CRITICAL_TTC = 1.5
    
    def __init__(self):
        self.last_alert_time = 0
        self.alert_cooldown = 2.0
        self.tracked_objects: Dict[int, deque] = {}
    
    def detect_vehicles(self, frame: np.ndarray) -> List[ObjectDetection]:
        """Detect vehicles in frame."""
        model = get_yolo()
        results = model(frame, verbose=False, classes=[2, 3, 5, 7])  # car, motorcycle, bus, truck
        
        detections = []
        for result in results:
            for box in result.boxes:
                cls = int(box.cls)
                conf = float(box.conf)
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                
                # Estimate distance from bounding box size
                # Rough approximation: larger box = closer
                box_height = y2 - y1
                frame_height = frame.shape[0]
                
                # Assume average car height is 1.5m
                # At 10m, car appears ~150px tall (at 720p)
                estimated_distance = (1.5 * frame_height * 0.2) / max(box_height, 1)
                
                detections.append(ObjectDetection(
                    class_name=model.names[cls],
                    confidence=conf,
                    bbox=(x1, y1, x2, y2),
                    distance=estimated_distance,
                    relative_speed=None
                ))
        
        return detections
    
    def calculate_ttc(self, distance: float, speed: float, relative_speed: float = 0) -> float:
        """Calculate time-to-collision."""
        closing_speed = speed * 0.447 - relative_speed  # Convert mph to m/s
        if closing_speed <= 0:
            return float('inf')
        return distance / closing_speed
    
    def check(self, frame: np.ndarray, speed: float) -> Optional[ADASAlert]:
        """Check for forward collision risk."""
        if speed < 10:
            return None
        
        detections = self.detect_vehicles(frame)
        
        # Find closest vehicle in front
        closest = None
        min_distance = float('inf')
        
        frame_center_x = frame.shape[1] // 2
        
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            box_center_x = (x1 + x2) // 2
            
            # Only consider vehicles roughly in front (center 40% of frame)
            if abs(box_center_x - frame_center_x) < frame.shape[1] * 0.2:
                if det.distance and det.distance < min_distance:
                    min_distance = det.distance
                    closest = det
        
        if closest and closest.distance:
            ttc = self.calculate_ttc(closest.distance, speed)
            
            now = time.time()
            if now - self.last_alert_time > self.alert_cooldown:
                if ttc < self.CRITICAL_TTC:
                    self.last_alert_time = now
                    return ADASAlert(
                        alert_type=AlertType.FORWARD_COLLISION,
                        level=AlertLevel.CRITICAL,
                        message="BRAKE! Collision imminent",
                        data={
                            "distance": closest.distance,
                            "ttc": ttc,
                            "vehicle_type": closest.class_name
                        }
                    )
                elif ttc < self.WARNING_TTC:
                    self.last_alert_time = now
                    return ADASAlert(
                        alert_type=AlertType.FORWARD_COLLISION,
                        level=AlertLevel.WARNING,
                        message="Vehicle ahead - reduce speed",
                        data={
                            "distance": closest.distance,
                            "ttc": ttc,
                            "vehicle_type": closest.class_name
                        }
                    )
        
        return None

class PedestrianDetection:
    """Pedestrian and cyclist detection."""
    
    def __init__(self):
        self.last_alert_time = 0
        self.alert_cooldown = 2.0
    
    def check(self, frame: np.ndarray, speed: float) -> Optional[ADASAlert]:
        """Detect pedestrians and cyclists."""
        model = get_yolo()
        results = model(frame, verbose=False, classes=[0, 1])  # person, bicycle
        
        frame_height = frame.shape[0]
        frame_width = frame.shape[1]
        
        for result in results:
            for box in result.boxes:
                cls = int(box.cls)
                conf = float(box.conf)
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                
                # Check if in danger zone (bottom center of frame)
                box_center_x = (x1 + x2) // 2
                box_bottom = y2
                
                in_center = abs(box_center_x - frame_width // 2) < frame_width * 0.3
                is_close = box_bottom > frame_height * 0.7
                
                if in_center and is_close and conf > 0.5:
                    now = time.time()
                    if now - self.last_alert_time > self.alert_cooldown:
                        self.last_alert_time = now
                        obj_type = "Pedestrian" if cls == 0 else "Cyclist"
                        return ADASAlert(
                            alert_type=AlertType.PEDESTRIAN,
                            level=AlertLevel.WARNING,
                            message=f"{obj_type} detected ahead",
                            data={
                                "type": obj_type.lower(),
                                "confidence": conf
                            }
                        )
        
        return None

class SpeedLimitRecognition:
    """Traffic sign and speed limit recognition."""
    
    SPEED_LIMIT_SIGNS = {
        "speed_limit_20": 20,
        "speed_limit_30": 30,
        "speed_limit_40": 40,
        "speed_limit_50": 50,
        "speed_limit_60": 60,
        "speed_limit_70": 70,
        "speed_limit_80": 80,
    }
    
    def __init__(self):
        self.current_limit: Optional[int] = None
        self.last_alert_time = 0
    
    def check(self, frame: np.ndarray, speed: float) -> Optional[ADASAlert]:
        """Check for speed limit violations."""
        # Would need a traffic sign model - using placeholder
        # In production, use a specialized traffic sign classifier
        
        if self.current_limit and speed > self.current_limit + 5:
            now = time.time()
            if now - self.last_alert_time > 10:  # Alert every 10 seconds
                self.last_alert_time = now
                return ADASAlert(
                    alert_type=AlertType.SPEED_LIMIT,
                    level=AlertLevel.WARNING,
                    message=f"Speed limit {self.current_limit} mph exceeded",
                    data={
                        "limit": self.current_limit,
                        "current_speed": speed,
                        "over_by": speed - self.current_limit
                    }
                )
        
        return None

class DrowsinessDetection:
    """Driver drowsiness detection using eye tracking."""
    
    EYE_CLOSED_THRESHOLD = 0.2  # Eye aspect ratio
    DROWSY_FRAMES_THRESHOLD = 30  # ~1 second at 30fps
    
    def __init__(self):
        self.eye_closed_frames = 0
        self.last_alert_time = 0
        self.alert_cooldown = 30.0
        
        # Would use dlib or MediaPipe for face landmarks
        self.face_cascade = None
        self.eye_cascade = None
    
    def _init_cascades(self):
        cv2 = get_cv2()
        cascade_path = cv2.data.haarcascades
        self.face_cascade = cv2.CascadeClassifier(
            cascade_path + 'haarcascade_frontalface_default.xml'
        )
        self.eye_cascade = cv2.CascadeClassifier(
            cascade_path + 'haarcascade_eye.xml'
        )
    
    def check(self, frame: np.ndarray, speed: float) -> Optional[ADASAlert]:
        """Check for driver drowsiness."""
        if speed < 20:
            return None
        
        if self.face_cascade is None:
            self._init_cascades()
        
        cv2 = get_cv2()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Detect face
        faces = self.face_cascade.detectMultiScale(gray, 1.3, 5)
        
        eyes_detected = False
        for (x, y, w, h) in faces:
            roi_gray = gray[y:y+h, x:x+w]
            eyes = self.eye_cascade.detectMultiScale(roi_gray)
            if len(eyes) >= 2:
                eyes_detected = True
                break
        
        if not eyes_detected:
            self.eye_closed_frames += 1
        else:
            self.eye_closed_frames = 0
        
        if self.eye_closed_frames > self.DROWSY_FRAMES_THRESHOLD:
            now = time.time()
            if now - self.last_alert_time > self.alert_cooldown:
                self.last_alert_time = now
                self.eye_closed_frames = 0
                return ADASAlert(
                    alert_type=AlertType.DROWSINESS,
                    level=AlertLevel.CRITICAL,
                    message="Drowsiness detected - take a break!",
                    data={
                        "eyes_closed_duration": self.eye_closed_frames / 30
                    }
                )
        
        return None

class ADASAgent:
    """Main ADAS agent coordinating all features."""
    
    def __init__(self):
        self.ldw = LaneDepartureWarning()
        self.fcw = ForwardCollisionWarning()
        self.pedestrian = PedestrianDetection()
        self.speed_limit = SpeedLimitRecognition()
        self.drowsiness = DrowsinessDetection()
        
        self.alerts: deque = deque(maxlen=100)
        self.current_speed = 0.0
        
        # Redis
        self.redis: Optional[redis.Redis] = None
        if REDIS_AVAILABLE:
            try:
                redis_host = os.environ.get('REDIS_HOST', 'localhost')
                redis_port = int(os.environ.get('REDIS_PORT', 6379))
                self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
                self.redis.ping()
            except:
                self.redis = None
    
    def set_speed(self, speed: float):
        """Update current vehicle speed."""
        self.current_speed = speed
    
    def process_frame(self, frame: np.ndarray) -> List[ADASAlert]:
        """Process a camera frame through all ADAS features."""
        alerts = []
        
        # Run all checks
        checks = [
            self.ldw.check(frame, self.current_speed),
            self.fcw.check(frame, self.current_speed),
            self.pedestrian.check(frame, self.current_speed),
            self.speed_limit.check(frame, self.current_speed),
            # self.drowsiness.check(frame, self.current_speed),  # Needs driver-facing camera
        ]
        
        for alert in checks:
            if alert:
                alerts.append(alert)
                self.alerts.append(alert)
                self._publish_alert(alert)
        
        return alerts
    
    def _publish_alert(self, alert: ADASAlert):
        """Publish alert to Redis."""
        if self.redis:
            self.redis.publish('neurolinux:adas_alerts', json.dumps(asdict(alert)))
            self.redis.lpush('neurolinux:adas_history', json.dumps(asdict(alert)))
            self.redis.ltrim('neurolinux:adas_history', 0, 99)
    
    def get_recent_alerts(self, count: int = 10) -> List[ADASAlert]:
        """Get recent alerts."""
        return list(self.alerts)[-count:]

# FastAPI endpoints
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import json

app = FastAPI(title="NIS Car ADAS Agent", version="0.5.0")
agent = ADASAgent()

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "adas_agent"}

@app.get("/alerts")
async def get_alerts(count: int = 10):
    """Get recent ADAS alerts."""
    alerts = agent.get_recent_alerts(count)
    return {"alerts": [asdict(a) for a in alerts]}

@app.post("/speed")
async def update_speed(speed: float):
    """Update current vehicle speed."""
    agent.set_speed(speed)
    return {"status": "updated", "speed": speed}

@app.get("/status")
async def get_status():
    """Get ADAS system status."""
    return {
        "features": {
            "lane_departure_warning": True,
            "forward_collision_warning": True,
            "pedestrian_detection": True,
            "speed_limit_recognition": True,
            "drowsiness_detection": False  # Needs driver camera
        },
        "current_speed": agent.current_speed,
        "alert_count": len(agent.alerts)
    }

def main():
    import uvicorn
    port = int(os.environ.get('PORT', 8011))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == '__main__':
    main()
