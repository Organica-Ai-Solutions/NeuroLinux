#!/usr/bin/env python3
"""
NeuroLinux Traffic Agent
Vehicle detection and traffic flow analysis for smart cities
"""

import asyncio
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass, field
from collections import defaultdict
import time
import json

# NIS Protocol imports
try:
    from nis_protocol import Agent, AgentType
except ImportError:
    class AgentType:
        EMBODIMENT = "embodiment"
    class Agent:
        pass

# OpenCV
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

# YOLO
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False

# MQTT
try:
    import paho.mqtt.client as mqtt
    MQTT_AVAILABLE = True
except ImportError:
    MQTT_AVAILABLE = False


@dataclass
class CountingLine:
    """Line for counting vehicles"""
    name: str
    start: Tuple[int, int]
    end: Tuple[int, int]
    direction: str = "both"  # in, out, both
    counts: Dict[str, int] = field(default_factory=lambda: defaultdict(int))


@dataclass
class TrackedVehicle:
    """Tracked vehicle info"""
    track_id: int
    class_name: str
    bbox: Tuple[int, int, int, int]
    center: Tuple[int, int]
    crossed_lines: List[str] = field(default_factory=list)
    first_seen: float = field(default_factory=time.time)
    last_seen: float = field(default_factory=time.time)


@dataclass
class TrafficStats:
    """Traffic statistics"""
    total_count: int = 0
    counts_by_class: Dict[str, int] = field(default_factory=dict)
    counts_by_line: Dict[str, Dict[str, int]] = field(default_factory=dict)
    average_speed: float = 0.0
    congestion_level: str = "low"  # low, medium, high
    timestamp: float = field(default_factory=time.time)


class TrafficAgent(Agent):
    """
    NIS Protocol agent for traffic monitoring.
    
    Detects and counts vehicles, analyzes traffic flow,
    and publishes data to city network.
    """
    
    name = "traffic_agent"
    agent_type = AgentType.EMBODIMENT
    description = "Traffic monitoring and analysis"
    
    # Vehicle classes to detect
    VEHICLE_CLASSES = {'car', 'truck', 'bus', 'motorcycle', 'bicycle'}
    
    def __init__(
        self,
        camera_id: int = 0,
        resolution: Tuple[int, int] = (1280, 720),
        fps: int = 15,
        model: str = "yolov8n.pt",
        mqtt_broker: str = "localhost",
        mqtt_port: int = 1883,
        mqtt_topic: str = "city/traffic/node_01"
    ):
        self.camera_id = camera_id
        self.resolution = resolution
        self.fps = fps
        self.model_path = model
        self.mqtt_broker = mqtt_broker
        self.mqtt_port = mqtt_port
        self.mqtt_topic = mqtt_topic
        
        self.cap: Optional[cv2.VideoCapture] = None
        self.model: Optional[YOLO] = None
        self.mqtt_client: Optional[mqtt.Client] = None
        
        self.counting_lines: List[CountingLine] = []
        self.tracked_vehicles: Dict[int, TrackedVehicle] = {}
        self.stats = TrafficStats()
        
        self._running = False
        self._next_track_id = 0
        self._last_publish_time = time.time()
        self._publish_interval = 60  # seconds
        
    async def start(self) -> bool:
        """Initialize camera, model, and MQTT"""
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
            
        # Initialize YOLO
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(self.model_path)
                print(f"Loaded model: {self.model_path}")
            except Exception as e:
                print(f"Warning: Could not load model: {e}")
                
        # Initialize MQTT
        if MQTT_AVAILABLE:
            try:
                self.mqtt_client = mqtt.Client()
                self.mqtt_client.connect(self.mqtt_broker, self.mqtt_port)
                self.mqtt_client.loop_start()
                print(f"Connected to MQTT broker: {self.mqtt_broker}")
            except Exception as e:
                print(f"Warning: MQTT connection failed: {e}")
                
        self._running = True
        print("Traffic agent started")
        return True
        
    async def stop(self):
        """Cleanup resources"""
        self._running = False
        
        if self.cap:
            self.cap.release()
            
        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            
    def add_counting_line(
        self,
        name: str,
        start: Tuple[int, int],
        end: Tuple[int, int],
        direction: str = "both"
    ):
        """Add a counting line"""
        self.counting_lines.append(CountingLine(
            name=name,
            start=start,
            end=end,
            direction=direction
        ))
        
    async def process_frame(self, frame: np.ndarray) -> List[TrackedVehicle]:
        """
        Process frame for vehicle detection and counting.
        
        Args:
            frame: Input image (BGR)
            
        Returns:
            List of tracked vehicles
        """
        if not self.model:
            return []
            
        # Run detection
        results = self.model(frame, verbose=False)[0]
        
        current_detections = []
        
        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < 0.5:
                continue
                
            cls_id = int(box.cls[0])
            cls_name = self.model.names[cls_id]
            
            if cls_name not in self.VEHICLE_CLASSES:
                continue
                
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            center = ((x1 + x2) // 2, (y1 + y2) // 2)
            
            current_detections.append({
                'class': cls_name,
                'bbox': (x1, y1, x2, y2),
                'center': center,
                'conf': conf
            })
            
        # Simple tracking (match by proximity)
        self._update_tracking(current_detections)
        
        # Check line crossings
        self._check_line_crossings()
        
        # Publish if interval elapsed
        if time.time() - self._last_publish_time >= self._publish_interval:
            await self._publish_stats()
            self._last_publish_time = time.time()
            
        return list(self.tracked_vehicles.values())
        
    def _update_tracking(self, detections: List[dict]):
        """Update vehicle tracking with new detections"""
        matched_tracks = set()
        matched_detections = set()
        
        # Match existing tracks to detections
        for track_id, vehicle in self.tracked_vehicles.items():
            best_match = None
            best_dist = float('inf')
            
            for i, det in enumerate(detections):
                if i in matched_detections:
                    continue
                    
                dist = self._distance(vehicle.center, det['center'])
                if dist < best_dist and dist < 100:  # Max 100px movement
                    best_dist = dist
                    best_match = i
                    
            if best_match is not None:
                det = detections[best_match]
                vehicle.bbox = det['bbox']
                vehicle.center = det['center']
                vehicle.last_seen = time.time()
                matched_tracks.add(track_id)
                matched_detections.add(best_match)
                
        # Remove old tracks
        stale_tracks = [
            tid for tid, v in self.tracked_vehicles.items()
            if time.time() - v.last_seen > 2.0  # 2 second timeout
        ]
        for tid in stale_tracks:
            del self.tracked_vehicles[tid]
            
        # Add new tracks
        for i, det in enumerate(detections):
            if i not in matched_detections:
                track_id = self._next_track_id
                self._next_track_id += 1
                
                self.tracked_vehicles[track_id] = TrackedVehicle(
                    track_id=track_id,
                    class_name=det['class'],
                    bbox=det['bbox'],
                    center=det['center']
                )
                
    def _check_line_crossings(self):
        """Check if vehicles crossed counting lines"""
        for vehicle in self.tracked_vehicles.values():
            for line in self.counting_lines:
                if line.name in vehicle.crossed_lines:
                    continue
                    
                if self._crossed_line(vehicle.center, line):
                    vehicle.crossed_lines.append(line.name)
                    line.counts[vehicle.class_name] += 1
                    self.stats.total_count += 1
                    
                    print(f"Vehicle crossed {line.name}: {vehicle.class_name}")
                    
    def _crossed_line(
        self,
        point: Tuple[int, int],
        line: CountingLine
    ) -> bool:
        """Check if point is near the counting line"""
        # Simple proximity check
        px, py = point
        x1, y1 = line.start
        x2, y2 = line.end
        
        # Distance from point to line segment
        line_len = self._distance(line.start, line.end)
        if line_len == 0:
            return False
            
        t = max(0, min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / (line_len ** 2)))
        proj_x = x1 + t * (x2 - x1)
        proj_y = y1 + t * (y2 - y1)
        
        dist = self._distance(point, (proj_x, proj_y))
        return dist < 20  # Within 20 pixels
        
    def _distance(self, p1: Tuple, p2: Tuple) -> float:
        """Euclidean distance"""
        return ((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2) ** 0.5
        
    async def _publish_stats(self):
        """Publish traffic statistics to MQTT"""
        # Compile stats
        self.stats.counts_by_class = {}
        self.stats.counts_by_line = {}
        
        for line in self.counting_lines:
            self.stats.counts_by_line[line.name] = dict(line.counts)
            for cls, count in line.counts.items():
                self.stats.counts_by_class[cls] = \
                    self.stats.counts_by_class.get(cls, 0) + count
                    
        # Determine congestion level
        total_per_minute = self.stats.total_count / (self._publish_interval / 60)
        if total_per_minute < 10:
            self.stats.congestion_level = "low"
        elif total_per_minute < 30:
            self.stats.congestion_level = "medium"
        else:
            self.stats.congestion_level = "high"
            
        self.stats.timestamp = time.time()
        
        # Publish
        if self.mqtt_client:
            payload = {
                "total_count": self.stats.total_count,
                "counts_by_class": self.stats.counts_by_class,
                "counts_by_line": self.stats.counts_by_line,
                "congestion_level": self.stats.congestion_level,
                "timestamp": self.stats.timestamp
            }
            
            self.mqtt_client.publish(
                self.mqtt_topic,
                json.dumps(payload)
            )
            
            print(f"Published stats: {self.stats.total_count} vehicles, {self.stats.congestion_level} congestion")
            
        # Reset counts for next interval
        for line in self.counting_lines:
            line.counts.clear()
        self.stats.total_count = 0
        
    def get_stats(self) -> TrafficStats:
        """Get current traffic statistics"""
        return self.stats
        
    def draw_overlay(self, frame: np.ndarray) -> np.ndarray:
        """Draw counting lines and detections on frame"""
        output = frame.copy()
        
        # Draw counting lines
        for line in self.counting_lines:
            cv2.line(output, line.start, line.end, (0, 255, 255), 2)
            cv2.putText(output, line.name, line.start,
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
                       
        # Draw tracked vehicles
        for vehicle in self.tracked_vehicles.values():
            x1, y1, x2, y2 = vehicle.bbox
            color = (0, 255, 0) if not vehicle.crossed_lines else (0, 0, 255)
            
            cv2.rectangle(output, (x1, y1), (x2, y2), color, 2)
            cv2.putText(output, f"{vehicle.class_name} #{vehicle.track_id}",
                       (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                       
        # Draw stats
        cv2.putText(output, f"Total: {self.stats.total_count}",
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(output, f"Congestion: {self.stats.congestion_level}",
                   (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
                   
        return output


# ==================== Standalone Testing ====================

async def main():
    """Test traffic agent"""
    agent = TrafficAgent(camera_id=0)
    
    if await agent.start():
        # Add counting lines
        agent.add_counting_line("northbound", (100, 400), (600, 400))
        agent.add_counting_line("southbound", (100, 500), (600, 500))
        
        print("Traffic agent running. Press 'q' to quit.")
        
        while True:
            ret, frame = agent.cap.read()
            if not ret:
                continue
                
            # Process frame
            await agent.process_frame(frame)
            
            # Draw overlay
            output = agent.draw_overlay(frame)
            
            # Display
            cv2.imshow("Traffic Monitor", output)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
        await agent.stop()
        cv2.destroyAllWindows()
    else:
        print("Failed to start traffic agent")


if __name__ == "__main__":
    asyncio.run(main())
