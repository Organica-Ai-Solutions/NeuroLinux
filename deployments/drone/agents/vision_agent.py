#!/usr/bin/env python3
"""
NeuroLinux Vision Agent
Computer vision for drone navigation and object detection
"""

import asyncio
from typing import List, Tuple, Optional
from dataclasses import dataclass
import time

# NIS Protocol imports
try:
    from nis_protocol import Agent, AgentType
    from nis_protocol.agents import EmbodimentAgent
except ImportError:
    class AgentType:
        EMBODIMENT = "embodiment"
    class EmbodimentAgent:
        pass

# OpenCV
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("Warning: OpenCV not installed. Install with: pip install opencv-python")

# YOLO (Ultralytics)
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("Warning: Ultralytics not installed. Install with: pip install ultralytics")


@dataclass
class Detection:
    """Object detection result"""
    class_name: str
    confidence: float
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    center: Tuple[int, int]
    area: int


@dataclass
class TrackingTarget:
    """Tracking target info"""
    id: int
    detection: Detection
    velocity: Tuple[float, float]
    frames_tracked: int


class VisionAgent(EmbodimentAgent):
    """
    NIS Protocol agent for computer vision.
    
    Provides object detection, tracking, and visual navigation
    for drone operations.
    """
    
    name = "vision_agent"
    agent_type = AgentType.EMBODIMENT
    description = "Computer vision for drones"
    
    # Classes relevant for drone operations
    RELEVANT_CLASSES = {
        'person', 'car', 'truck', 'bus', 'motorcycle', 'bicycle',
        'bird', 'cat', 'dog', 'horse', 'sheep', 'cow',
        'airplane', 'boat', 'traffic light', 'stop sign'
    }
    
    def __init__(
        self,
        camera_id: int = 0,
        resolution: Tuple[int, int] = (640, 480),
        fps: int = 30,
        model: str = "yolov8n.pt"  # nano model for Pi
    ):
        self.camera_id = camera_id
        self.resolution = resolution
        self.fps = fps
        self.model_path = model
        
        self.cap: Optional[cv2.VideoCapture] = None
        self.model: Optional[YOLO] = None
        self.trackers: dict = {}
        self._prev_centers: dict = {}  # target_class -> center tuple
        self._frames_tracked: dict = {}  # target_class -> int
        self._running = False
        self._frame_count = 0
        self._last_fps_time = time.time()
        self._current_fps = 0.0
        
    async def start(self) -> bool:
        """Initialize camera and model"""
        if not CV2_AVAILABLE:
            print("Error: OpenCV not available")
            return False
            
        # Initialize camera
        self.cap = cv2.VideoCapture(self.camera_id)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
        self.cap.set(cv2.CAP_PROP_FPS, self.fps)
        
        if not self.cap.isOpened():
            print(f"Error: Could not open camera {self.camera_id}")
            return False
            
        # Initialize YOLO model
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(self.model_path)
                print(f"Loaded model: {self.model_path}")
            except Exception as e:
                print(f"Warning: Could not load YOLO model: {e}")
                self.model = None
        
        self._running = True
        print(f"Vision agent started: {self.resolution[0]}x{self.resolution[1]} @ {self.fps}fps")
        return True
    
    async def stop(self):
        """Release camera resources"""
        self._running = False
        if self.cap:
            self.cap.release()
            
    def capture_frame(self) -> Optional[np.ndarray]:
        """Capture single frame from camera"""
        if not self.cap or not self.cap.isOpened():
            return None
            
        ret, frame = self.cap.read()
        if not ret:
            return None
            
        self._update_fps()
        return frame
    
    def _update_fps(self):
        """Update FPS counter"""
        self._frame_count += 1
        now = time.time()
        elapsed = now - self._last_fps_time
        if elapsed >= 1.0:
            self._current_fps = self._frame_count / elapsed
            self._frame_count = 0
            self._last_fps_time = now
    
    async def detect_objects(
        self,
        frame: np.ndarray,
        confidence_threshold: float = 0.5
    ) -> List[Detection]:
        """
        Detect objects in frame using YOLO.
        
        Args:
            frame: Input image (BGR)
            confidence_threshold: Minimum confidence for detection
            
        Returns:
            List of Detection objects
        """
        if not self.model:
            return []
            
        detections = []
        
        # Run inference
        results = self.model(frame, verbose=False)[0]
        
        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < confidence_threshold:
                continue
                
            cls_id = int(box.cls[0])
            cls_name = self.model.names[cls_id]
            
            # Filter to relevant classes
            if cls_name not in self.RELEVANT_CLASSES:
                continue
            
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            center = ((x1 + x2) // 2, (y1 + y2) // 2)
            area = (x2 - x1) * (y2 - y1)
            
            detections.append(Detection(
                class_name=cls_name,
                confidence=conf,
                bbox=(x1, y1, x2, y2),
                center=center,
                area=area
            ))
        
        return detections
    
    async def detect_obstacles(
        self,
        frame: np.ndarray,
        min_area: int = 1000
    ) -> List[Detection]:
        """
        Detect potential obstacles (large objects).
        
        Args:
            frame: Input image
            min_area: Minimum bounding box area to consider
            
        Returns:
            List of obstacle detections
        """
        detections = await self.detect_objects(frame)
        return [d for d in detections if d.area >= min_area]
    
    async def detect_landing_zone(
        self,
        frame: np.ndarray
    ) -> Optional[Tuple[int, int]]:
        """
        Detect safe landing zone (flat, clear area).
        
        Uses color segmentation to find ground/grass areas
        without obstacles.
        
        Returns:
            Center point of best landing zone, or None
        """
        if not CV2_AVAILABLE:
            return None
            
        # Convert to HSV
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Detect green/brown areas (grass/ground)
        lower_green = np.array([35, 40, 40])
        upper_green = np.array([85, 255, 255])
        mask_green = cv2.inRange(hsv, lower_green, upper_green)
        
        lower_brown = np.array([10, 40, 40])
        upper_brown = np.array([30, 255, 200])
        mask_brown = cv2.inRange(hsv, lower_brown, upper_brown)
        
        mask = cv2.bitwise_or(mask_green, mask_brown)
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return None
            
        # Find largest clear area
        largest = max(contours, key=cv2.contourArea)
        
        if cv2.contourArea(largest) < 5000:  # Minimum area
            return None
            
        # Get center
        M = cv2.moments(largest)
        if M["m00"] == 0:
            return None
            
        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])
        
        return (cx, cy)
    
    async def track_target(
        self,
        frame: np.ndarray,
        target_class: str = "person"
    ) -> Optional[TrackingTarget]:
        """
        Track specific target class.
        
        Args:
            frame: Input image
            target_class: Class name to track
            
        Returns:
            TrackingTarget if found, None otherwise
        """
        detections = await self.detect_objects(frame)
        
        # Find target class
        targets = [d for d in detections if d.class_name == target_class]
        
        if not targets:
            self._prev_centers.pop(target_class, None)
            self._frames_tracked.pop(target_class, None)
            return None

        # Return largest (closest) target
        target = max(targets, key=lambda d: d.area)

        # Compute velocity from previous frame center
        prev = self._prev_centers.get(target_class)
        if prev is not None:
            vx = float(target.center[0] - prev[0])
            vy = float(target.center[1] - prev[1])
            velocity = (vx, vy)
        else:
            velocity = (0.0, 0.0)

        # Update tracking state
        self._prev_centers[target_class] = target.center
        self._frames_tracked[target_class] = self._frames_tracked.get(target_class, 0) + 1

        return TrackingTarget(
            id=0,
            detection=target,
            velocity=velocity,
            frames_tracked=self._frames_tracked[target_class]
        )
    
    def draw_detections(
        self,
        frame: np.ndarray,
        detections: List[Detection]
    ) -> np.ndarray:
        """Draw detection boxes on frame"""
        output = frame.copy()
        
        for det in detections:
            x1, y1, x2, y2 = det.bbox
            
            # Color based on class
            if det.class_name == 'person':
                color = (0, 255, 0)  # Green
            elif det.class_name in ('car', 'truck', 'bus'):
                color = (0, 0, 255)  # Red
            else:
                color = (255, 255, 0)  # Cyan
            
            # Draw box
            cv2.rectangle(output, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{det.class_name}: {det.confidence:.2f}"
            cv2.putText(output, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Draw FPS
        cv2.putText(output, f"FPS: {self._current_fps:.1f}", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return output
    
    def get_fps(self) -> float:
        """Get current FPS"""
        return self._current_fps


# ==================== Standalone Testing ====================

async def main():
    """Test vision agent"""
    agent = VisionAgent(camera_id=0)
    
    if await agent.start():
        print("Vision agent running. Press 'q' to quit.")
        
        while True:
            frame = agent.capture_frame()
            if frame is None:
                continue
                
            # Detect objects
            detections = await agent.detect_objects(frame)
            
            # Draw results
            output = agent.draw_detections(frame, detections)
            
            # Display
            cv2.imshow("NeuroLinux Vision", output)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        
        await agent.stop()
        cv2.destroyAllWindows()
    else:
        print("Failed to start vision agent")


if __name__ == "__main__":
    asyncio.run(main())
