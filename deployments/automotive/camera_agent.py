#!/usr/bin/env python3
"""
NIS Car - Camera Agent
Captures video from Pi Camera and performs basic computer vision

Features:
- Lane detection
- Object detection (vehicles, pedestrians)
- Speed sign recognition
- Dashcam recording
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import OpenCV
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    logger.warning("OpenCV not available - running in simulation mode")


class CameraAgent:
    """Camera agent for vehicle vision processing"""
    
    def __init__(
        self,
        camera_id: int = 0,
        width: int = 640,
        height: int = 480,
        fps: int = 30,
        record_path: str = "/home/pi/dashcam"
    ):
        self.camera_id = camera_id
        self.width = width
        self.height = height
        self.fps = fps
        self.record_path = record_path
        self.cap = None
        self.redis_client = None
        self.recording = False
        self.video_writer = None
        
        # Detection state
        self.detections: Dict[str, Any] = {
            "lanes": [],
            "objects": [],
            "signs": [],
            "timestamp": None,
        }
    
    async def connect_camera(self) -> bool:
        """Initialize camera capture"""
        if not CV2_AVAILABLE:
            logger.info("OpenCV not available, using simulation")
            return False
        
        try:
            # Try Pi Camera first (libcamera)
            self.cap = cv2.VideoCapture(self.camera_id, cv2.CAP_V4L2)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)
            
            if self.cap.isOpened():
                logger.info(f"Camera {self.camera_id} opened: {self.width}x{self.height}@{self.fps}fps")
                return True
            else:
                logger.warning("Failed to open camera")
                return False
        except Exception as e:
            logger.error(f"Camera init error: {e}")
            return False
    
    async def connect_redis(self) -> bool:
        """Connect to Redis for publishing detections"""
        try:
            import redis.asyncio as redis
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis")
            return True
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            return False
    
    def detect_lanes(self, frame: np.ndarray) -> List[Dict]:
        """Simple lane detection using Canny + Hough transform"""
        if frame is None:
            return []
        
        # Convert to grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # Apply Gaussian blur
        blur = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # Canny edge detection
        edges = cv2.Canny(blur, 50, 150)
        
        # Define region of interest (lower half of frame)
        height, width = edges.shape
        mask = np.zeros_like(edges)
        polygon = np.array([[
            (0, height),
            (width, height),
            (width, height // 2),
            (0, height // 2)
        ]], np.int32)
        cv2.fillPoly(mask, polygon, 255)
        masked = cv2.bitwise_and(edges, mask)
        
        # Hough line detection
        lines = cv2.HoughLinesP(
            masked,
            rho=1,
            theta=np.pi / 180,
            threshold=50,
            minLineLength=50,
            maxLineGap=100
        )
        
        lanes = []
        if lines is not None:
            for line in lines[:10]:  # Limit to 10 lines
                x1, y1, x2, y2 = line[0]
                lanes.append({
                    "start": [int(x1), int(y1)],
                    "end": [int(x2), int(y2)],
                })
        
        return lanes
    
    def detect_objects(self, frame: np.ndarray) -> List[Dict]:
        """Placeholder for object detection (requires ML model)"""
        # In production, use YOLO, MobileNet-SSD, or similar
        # For now, return simulated detections
        return []
    
    def detect_signs(self, frame: np.ndarray) -> List[Dict]:
        """Placeholder for sign detection (requires ML model)"""
        # In production, use trained classifier for road signs
        return []
    
    def start_recording(self):
        """Start dashcam recording"""
        if self.recording or not CV2_AVAILABLE:
            return
        
        os.makedirs(self.record_path, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(self.record_path, f"dashcam_{timestamp}.mp4")
        
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.video_writer = cv2.VideoWriter(
            filename, fourcc, self.fps, (self.width, self.height)
        )
        self.recording = True
        logger.info(f"Recording started: {filename}")
    
    def stop_recording(self):
        """Stop dashcam recording"""
        if not self.recording:
            return
        
        if self.video_writer:
            self.video_writer.release()
            self.video_writer = None
        self.recording = False
        logger.info("Recording stopped")
    
    def simulate_detections(self) -> Dict[str, Any]:
        """Generate simulated detection data"""
        import random
        
        # Simulate lane lines
        lanes = [
            {"start": [100, 480], "end": [280, 300]},
            {"start": [540, 480], "end": [360, 300]},
        ]
        
        # Occasionally detect objects
        objects = []
        if random.random() < 0.3:
            objects.append({
                "type": random.choice(["car", "truck", "pedestrian", "bicycle"]),
                "confidence": round(random.uniform(0.7, 0.95), 2),
                "bbox": [
                    random.randint(100, 400),
                    random.randint(200, 350),
                    random.randint(50, 150),
                    random.randint(50, 150),
                ],
                "distance": round(random.uniform(5, 50), 1),
            })
        
        # Occasionally detect signs
        signs = []
        if random.random() < 0.1:
            signs.append({
                "type": random.choice(["speed_limit", "stop", "yield", "no_entry"]),
                "value": random.choice([30, 50, 60, 80, 100]),
                "confidence": round(random.uniform(0.8, 0.98), 2),
            })
        
        return {
            "lanes": lanes,
            "objects": objects,
            "signs": signs,
            "timestamp": datetime.utcnow().isoformat(),
            "frame_size": [self.width, self.height],
            "recording": self.recording,
        }
    
    async def process_frame(self) -> Optional[Dict[str, Any]]:
        """Capture and process a single frame"""
        if not CV2_AVAILABLE or self.cap is None:
            return self.simulate_detections()
        
        ret, frame = self.cap.read()
        if not ret:
            return None
        
        # Run detections
        self.detections = {
            "lanes": self.detect_lanes(frame),
            "objects": self.detect_objects(frame),
            "signs": self.detect_signs(frame),
            "timestamp": datetime.utcnow().isoformat(),
            "frame_size": [self.width, self.height],
            "recording": self.recording,
        }
        
        # Write to dashcam if recording
        if self.recording and self.video_writer:
            self.video_writer.write(frame)
        
        return self.detections
    
    async def publish_detections(self, detections: Dict[str, Any]):
        """Publish detections to Redis"""
        if not self.redis_client or not detections:
            return
        
        payload = {
            "timestamp": detections["timestamp"],
            "vehicle_id": os.getenv('VEHICLE_ID', 'nis-car-001'),
            "vision": detections,
        }
        
        try:
            await self.redis_client.set(
                f"vehicle:{payload['vehicle_id']}:vision",
                json.dumps(payload),
                ex=5
            )
            await self.redis_client.publish('vehicle.vision', json.dumps(payload))
        except Exception as e:
            logger.error(f"Redis publish failed: {e}")
    
    async def run(self):
        """Main agent loop"""
        logger.info("Starting NIS Car Camera Agent")
        
        camera_connected = await self.connect_camera()
        await self.connect_redis()
        
        if not camera_connected:
            logger.info("Running in simulation mode")
        
        try:
            while True:
                detections = await self.process_frame()
                
                if detections:
                    await self.publish_detections(detections)
                    
                    # Log summary
                    obj_count = len(detections.get("objects", []))
                    sign_count = len(detections.get("signs", []))
                    lane_count = len(detections.get("lanes", []))
                    
                    if obj_count > 0 or sign_count > 0:
                        logger.info(
                            f"Detected: {lane_count} lanes, "
                            f"{obj_count} objects, {sign_count} signs"
                        )
                
                # Target ~10 FPS for processing
                await asyncio.sleep(0.1)
                
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.stop_recording()
            if self.cap:
                self.cap.release()
            if self.redis_client:
                await self.redis_client.close()


async def main():
    camera_id = int(os.getenv('CAMERA_ID', 0))
    width = int(os.getenv('CAMERA_WIDTH', 640))
    height = int(os.getenv('CAMERA_HEIGHT', 480))
    
    agent = CameraAgent(
        camera_id=camera_id,
        width=width,
        height=height,
    )
    await agent.run()


if __name__ == '__main__':
    asyncio.run(main())
