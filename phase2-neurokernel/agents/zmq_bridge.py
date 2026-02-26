#!/usr/bin/env python3
"""
ZeroMQ Bridge - Connects NeuroKernel IPC to NIS Protocol

This bridge:
- Listens for ZeroMQ messages from NeuroKernel and agents
- Routes AI/ML requests to NIS Protocol via HTTP
- Routes hardware requests to neurolinux-core via HTTP
- Publishes responses back to ZeroMQ for agents
"""

import asyncio
import json
import logging
import os
import signal
import sys
import time
from typing import Dict, Any, Optional

import aiohttp
import zmq
import zmq.asyncio

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | ZMQ-Bridge | %(message)s'
)
logger = logging.getLogger("ZMQ-Bridge")


class ZeroMQBridge:
    """Bridge between ZeroMQ (NeuroKernel) and HTTP APIs (NIS/Hardware)"""
    
    # Configuration
    NIS_PROTOCOL_URL = os.environ.get('NIS_PROTOCOL_URL', 'http://localhost:8000')
    HARDWARE_API_URL = os.environ.get('HARDWARE_API_URL', 'http://localhost:8085')
    
    # ZeroMQ endpoints
    ZMQ_PUB_BIND = os.environ.get('ZMQ_PUB_BIND', 'tcp://*:5560')  # Publish to agents
    ZMQ_SUB_BIND = os.environ.get('ZMQ_SUB_BIND', 'tcp://*:5559')  # Receive from agents
    ZMQ_REP_BIND = os.environ.get('ZMQ_REP_BIND', 'tcp://*:5561')  # Request/Reply
    
    def __init__(self):
        self.running = False
        self.context = zmq.asyncio.Context()
        
        # Sockets
        self.pub_socket = None  # Publish events to agents
        self.sub_socket = None  # Subscribe to agent events
        self.rep_socket = None  # Request/Reply for synchronous calls
        
        # HTTP session
        self.http_session: Optional[aiohttp.ClientSession] = None
        
        # Stats
        self.messages_routed = 0
        self.nis_requests = 0
        self.hardware_requests = 0
        self.errors = 0
    
    async def setup(self):
        """Initialize sockets and HTTP session"""
        logger.info("Setting up ZeroMQ Bridge...")
        
        # Publisher socket - send to agents
        self.pub_socket = self.context.socket(zmq.PUB)
        self.pub_socket.bind(self.ZMQ_PUB_BIND)
        logger.info(f"PUB socket bound to {self.ZMQ_PUB_BIND}")
        
        # Subscriber socket - receive from agents
        self.sub_socket = self.context.socket(zmq.SUB)
        self.sub_socket.bind(self.ZMQ_SUB_BIND)
        self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, "")  # Subscribe to all
        logger.info(f"SUB socket bound to {self.ZMQ_SUB_BIND}")
        
        # Reply socket - synchronous requests
        self.rep_socket = self.context.socket(zmq.REP)
        self.rep_socket.bind(self.ZMQ_REP_BIND)
        logger.info(f"REP socket bound to {self.ZMQ_REP_BIND}")
        
        # HTTP session
        self.http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        
        logger.info("ZeroMQ Bridge setup complete")
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.http_session:
            await self.http_session.close()
        if self.pub_socket:
            self.pub_socket.close()
        if self.sub_socket:
            self.sub_socket.close()
        if self.rep_socket:
            self.rep_socket.close()
        self.context.term()
    
    async def route_to_nis(self, endpoint: str, method: str = "GET", data: Dict = None) -> Dict:
        """Route request to NIS Protocol"""
        url = f"{self.NIS_PROTOCOL_URL}{endpoint}"
        try:
            if method == "GET":
                async with self.http_session.get(url) as resp:
                    self.nis_requests += 1
                    if resp.status == 200:
                        return await resp.json()
                    return {"error": f"NIS returned {resp.status}"}
            else:
                async with self.http_session.post(url, json=data) as resp:
                    self.nis_requests += 1
                    if resp.status == 200:
                        return await resp.json()
                    return {"error": f"NIS returned {resp.status}"}
        except Exception as e:
            self.errors += 1
            return {"error": str(e)}
    
    async def route_to_hardware(self, endpoint: str, method: str = "GET", data: Dict = None, params: Dict = None) -> Dict:
        """Route request to Hardware API"""
        url = f"{self.HARDWARE_API_URL}{endpoint}"
        try:
            if method == "GET":
                async with self.http_session.get(url, params=params) as resp:
                    self.hardware_requests += 1
                    if resp.status == 200:
                        return await resp.json()
                    return {"error": f"Hardware returned {resp.status}"}
            else:
                async with self.http_session.post(url, json=data, params=params) as resp:
                    self.hardware_requests += 1
                    if resp.status == 200:
                        return await resp.json()
                    return {"error": f"Hardware returned {resp.status}"}
        except Exception as e:
            self.errors += 1
            return {"error": str(e)}
    
    async def handle_message(self, topic: str, payload: Dict) -> Optional[Dict]:
        """Route message to appropriate service"""
        self.messages_routed += 1
        
        # Determine routing based on topic
        if topic.startswith("nis.") or topic.startswith("ai."):
            # Route to NIS Protocol
            action = topic.split(".", 1)[1] if "." in topic else topic
            
            if action == "chat":
                return await self.route_to_nis("/chat/simple", "POST", payload)
            elif action == "consciousness":
                return await self.route_to_nis("/v4/consciousness/status")
            elif action == "reasoning":
                return await self.route_to_nis("/reasoning/analyze", "POST", payload)
            elif action == "memory.store":
                return await self.route_to_nis("/memory/store", "POST", payload)
            elif action == "memory.retrieve":
                key = payload.get("key", "")
                return await self.route_to_nis(f"/memory/retrieve/{key}")
            elif action == "vision.analyze":
                return await self.route_to_nis("/vision/analyze", "POST", payload)
            else:
                return await self.route_to_nis(f"/{action}", "POST", payload)
        
        elif topic.startswith("hw.") or topic.startswith("hardware."):
            # Route to Hardware API
            action = topic.split(".", 1)[1] if "." in topic else topic
            
            if action == "can.status":
                return await self.route_to_hardware("/v4/can/status")
            elif action == "can.send":
                return await self.route_to_hardware("/v4/can/send", "POST", params=payload)
            elif action == "can.connect":
                return await self.route_to_hardware("/v4/can/connect", "POST")
            elif action == "camera.status":
                return await self.route_to_hardware("/v4/camera/status")
            elif action == "camera.snapshot":
                return await self.route_to_hardware("/v4/camera/snapshot")
            elif action == "system.metrics":
                return await self.route_to_hardware("/v4/system/metrics")
            else:
                return await self.route_to_hardware(f"/v4/{action}")
        
        elif topic == "bridge.status":
            return {
                "status": "running",
                "messages_routed": self.messages_routed,
                "nis_requests": self.nis_requests,
                "hardware_requests": self.hardware_requests,
                "errors": self.errors
            }
        
        # Unknown topic - just forward as event
        return None
    
    async def publish_event(self, topic: str, data: Dict):
        """Publish event to agents via ZeroMQ"""
        message = json.dumps({
            "topic": topic,
            "timestamp": time.time(),
            "data": data
        })
        await self.pub_socket.send_string(f"{topic} {message}")
    
    async def sub_listener(self):
        """Listen for messages from agents"""
        logger.info("Starting SUB listener...")
        
        while self.running:
            try:
                message = await asyncio.wait_for(
                    self.sub_socket.recv_string(),
                    timeout=1.0
                )
                
                parts = message.split(" ", 1)
                if len(parts) == 2:
                    topic, payload_str = parts
                    try:
                        payload = json.loads(payload_str)
                        
                        # Handle message
                        response = await self.handle_message(topic, payload.get("data", {}))
                        
                        # Publish response if any
                        if response:
                            response_topic = f"{topic}.response"
                            await self.publish_event(response_topic, response)
                            
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON in message: {payload_str[:100]}")
                        
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"SUB listener error: {e}")
                self.errors += 1
    
    async def rep_handler(self):
        """Handle synchronous request/reply"""
        logger.info("Starting REP handler...")
        
        while self.running:
            try:
                message = await asyncio.wait_for(
                    self.rep_socket.recv_string(),
                    timeout=1.0
                )
                
                try:
                    request = json.loads(message)
                    topic = request.get("topic", "")
                    data = request.get("data", {})
                    
                    # Handle request
                    response = await self.handle_message(topic, data)
                    
                    # Send response
                    await self.rep_socket.send_string(json.dumps({
                        "success": response is not None and "error" not in response,
                        "data": response or {}
                    }))
                    
                except json.JSONDecodeError:
                    await self.rep_socket.send_string(json.dumps({
                        "success": False,
                        "error": "Invalid JSON"
                    }))
                    
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"REP handler error: {e}")
                self.errors += 1
                try:
                    await self.rep_socket.send_string(json.dumps({
                        "success": False,
                        "error": str(e)
                    }))
                except:
                    pass
    
    async def health_publisher(self):
        """Periodically publish bridge health"""
        while self.running:
            await self.publish_event("bridge.health", {
                "status": "running",
                "uptime": time.time(),
                "stats": {
                    "messages_routed": self.messages_routed,
                    "nis_requests": self.nis_requests,
                    "hardware_requests": self.hardware_requests,
                    "errors": self.errors
                }
            })
            await asyncio.sleep(10)
    
    async def run(self):
        """Run the bridge"""
        self.running = True
        await self.setup()
        
        logger.info("ZeroMQ Bridge running...")
        logger.info(f"  NIS Protocol: {self.NIS_PROTOCOL_URL}")
        logger.info(f"  Hardware API: {self.HARDWARE_API_URL}")
        
        # Start all handlers
        tasks = [
            asyncio.create_task(self.sub_listener()),
            asyncio.create_task(self.rep_handler()),
            asyncio.create_task(self.health_publisher())
        ]
        
        try:
            await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            pass
        finally:
            await self.cleanup()
            logger.info("ZeroMQ Bridge stopped")
    
    def stop(self):
        """Stop the bridge"""
        self.running = False


def main():
    bridge = ZeroMQBridge()
    
    def signal_handler(sig, frame):
        logger.info("Shutdown signal received")
        bridge.stop()
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    asyncio.run(bridge.run())


if __name__ == "__main__":
    main()
