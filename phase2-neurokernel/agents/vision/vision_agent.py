#!/usr/bin/env python3
"""
Vision Agent - Visual perception and image analysis

Responsibilities:
- Camera frame capture and processing
- Object detection and recognition
- Scene understanding
- Visual anomaly detection
- Feeds visual data to NIS Protocol for AI analysis
"""

import asyncio
import base64
import os
import sys
import time
from typing import Dict, Any, List, Optional

# Add parent directory to path for base_agent import
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base_agent import BaseAgent, run_agent


class VisionAgent(BaseAgent):
    """Vision processing agent for NeuroKernel"""
    
    def __init__(self):
        super().__init__("vision", "perception")
        
        # Vision-specific state
        self.camera_available = False
        self.frame_count = 0
        self.detections: List[Dict] = []
        self.last_frame_time = 0
        self.processing_interval = float(os.environ.get('VISION_INTERVAL', '1.0'))
        
        # Subscribe to vision-related topics
        self.subscribed_topics.extend([
            'vision.capture',
            'vision.analyze',
            'vision.detect'
        ])
    
    async def on_start(self):
        """Initialize vision system"""
        self.logger.info("Initializing vision system...")
        
        # Check camera availability
        camera_status = await self.hardware_camera_status()
        self.camera_available = camera_status.get('detected', False)
        
        if self.camera_available:
            self.logger.info("✓ Camera detected and available")
        else:
            self.logger.warning("Camera not detected - running in simulation mode")
    
    async def on_stop(self):
        """Cleanup vision system"""
        self.logger.info(f"Vision agent processed {self.frame_count} frames")
    
    async def run(self):
        """Main vision processing loop"""
        self.logger.info("Vision agent running...")
        
        while self.running:
            try:
                # Process frame if camera available
                if self.camera_available:
                    await self.process_frame()
                else:
                    # Simulation mode - generate synthetic data
                    await self.simulate_vision()
                
                # Wait for next processing interval
                await asyncio.sleep(self.processing_interval)
                
            except Exception as e:
                self.logger.error(f"Vision processing error: {e}")
                self.metrics['errors'] += 1
                await asyncio.sleep(1)
    
    async def process_frame(self):
        """Capture and process a camera frame"""
        try:
            # Get snapshot from neurolinux-agent (/camera/snapshot returns {image_base64})
            async with self.http_session.get(
                f"{self.HARDWARE_API_URL}/camera/snapshot"
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()

                    self.frame_count += 1
                    self.last_frame_time = time.time()
                    self.metrics['requests_processed'] += 1
                    self.metrics['last_activity'] = self.last_frame_time

                    # image_base64 is the key in the new agent response
                    img = data.get('image_base64', data.get('image'))
                    if img:
                        await self.analyze_frame(img)
                    
                    # Publish frame event
                    await self.publish_event('vision.frame', {
                        'frame_number': self.frame_count,
                        'timestamp': self.last_frame_time,
                        'camera_status': 'active'
                    })
                    
        except Exception as e:
            self.logger.error(f"Frame capture error: {e}")
    
    async def analyze_frame(self, image_data: str):
        """Send frame to NIS Protocol for AI analysis"""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/vision/analyze",
                json={
                    "image": image_data,
                    "tasks": ["detect_objects", "scene_classification"]
                }
            ) as resp:
                if resp.status == 200:
                    result = await resp.json()
                    
                    # Store detections
                    if 'detections' in result:
                        self.detections = result['detections']
                        
                        # Publish detection event
                        await self.publish_event('vision.detections', {
                            'count': len(self.detections),
                            'objects': [d.get('class', 'unknown') for d in self.detections]
                        })
                    
                    # Store in memory for other agents
                    await self.nis_memory_store(
                        'vision.last_analysis',
                        result,
                        memory_type='short_term'
                    )
                    
        except Exception as e:
            self.logger.debug(f"Vision analysis unavailable: {e}")
    
    async def simulate_vision(self):
        """Simulate vision data when camera unavailable"""
        self.frame_count += 1
        self.last_frame_time = time.time()
        self.metrics['requests_processed'] += 1
        self.metrics['last_activity'] = self.last_frame_time
        
        # Simulate periodic detections
        if self.frame_count % 10 == 0:
            simulated_detections = [
                {"class": "person", "confidence": 0.95, "bbox": [100, 100, 200, 300]},
                {"class": "object", "confidence": 0.87, "bbox": [300, 150, 400, 250]}
            ]
            
            await self.publish_event('vision.detections', {
                'count': len(simulated_detections),
                'objects': [d['class'] for d in simulated_detections],
                'simulated': True
            })
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle vision-specific events"""
        if topic == 'vision.capture':
            # Force capture request
            await self.process_frame()
            
        elif topic == 'vision.analyze':
            # Analyze provided image
            if 'image' in data:
                await self.analyze_frame(data['image'])
                
        elif topic == 'vision.detect':
            # Return current detections
            await self.publish_event('vision.detections.response', {
                'detections': self.detections,
                'frame_count': self.frame_count
            })

    async def describe_scene(self, detections: list) -> str:
        """Use LLM to describe the current scene based on detections."""
        if not detections:
            return "No objects detected in scene."
        obj_list = ", ".join([f"{d.get('class', 'object')} ({d.get('confidence', 0):.0%})" for d in detections])
        result = await self.nis_reasoning(
            query=f"Describe this scene for a drone navigation system: {obj_list}",
            context={"role": "vision", "agent": "drone"}
        )
        return result.get("result", result.get("response", "Scene analysis unavailable"))


if __name__ == '__main__':
    run_agent(VisionAgent)
