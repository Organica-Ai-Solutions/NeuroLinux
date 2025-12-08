#!/usr/bin/env python3
"""
NeuroLinux Perception Agent
Handles sensor data collection and preprocessing

Responsibilities:
- Collect data from sensors (camera, microphone, GPIO)
- Preprocess and normalize data
- Publish to message bus for other agents
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("perception-agent")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))


class PerceptionAgent:
    """Agent for sensor perception and data collection"""
    
    def __init__(self):
        self.redis = None
        self.running = False
        self.sensors = {}
        
    async def connect(self):
        """Connect to Redis"""
        try:
            import redis.asyncio as redis
            self.redis = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
            await self.redis.ping()
            logger.info("Connected to Redis")
            return True
        except Exception as e:
            logger.warning(f"Redis connection failed: {e}")
            return False
    
    async def detect_sensors(self) -> Dict[str, bool]:
        """Detect available sensors"""
        sensors = {
            "camera": os.path.exists("/dev/video0"),
            "microphone": os.path.exists("/dev/snd"),
            "gpio": os.path.exists("/sys/class/gpio"),
            "i2c": os.path.exists("/dev/i2c-1"),
            "spi": os.path.exists("/dev/spidev0.0"),
            "can": os.path.exists("/sys/class/net/can0") or os.path.exists("/sys/class/net/slcan0"),
        }
        self.sensors = sensors
        return sensors
    
    async def read_gpio(self) -> Dict[str, Any]:
        """Read GPIO pin states"""
        data = {"pins": {}, "timestamp": datetime.utcnow().isoformat()}
        
        try:
            gpio_path = "/sys/class/gpio"
            if os.path.exists(gpio_path):
                for item in os.listdir(gpio_path):
                    if item.startswith("gpio") and item[4:].isdigit():
                        pin = int(item[4:])
                        try:
                            with open(f"{gpio_path}/{item}/value", "r") as f:
                                data["pins"][pin] = int(f.read().strip())
                        except:
                            pass
        except Exception as e:
            logger.debug(f"GPIO read error: {e}")
        
        return data
    
    async def read_i2c_sensors(self) -> Dict[str, Any]:
        """Read I2C sensor data (placeholder)"""
        # Would implement specific sensor protocols here
        return {"timestamp": datetime.utcnow().isoformat(), "sensors": {}}
    
    async def read_environment(self) -> Dict[str, Any]:
        """Read environmental data"""
        data = {
            "timestamp": datetime.utcnow().isoformat(),
            "cpu_temp": 0,
            "ambient_light": None,
            "humidity": None,
            "pressure": None,
        }
        
        try:
            with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
                data["cpu_temp"] = int(f.read().strip()) / 1000
        except:
            pass
        
        return data
    
    async def publish(self, channel: str, data: Dict[str, Any]):
        """Publish data to Redis"""
        if self.redis:
            try:
                await self.redis.publish(channel, json.dumps(data))
                await self.redis.set(f"perception:{channel}", json.dumps(data), ex=60)
            except Exception as e:
                logger.error(f"Publish error: {e}")
    
    async def perception_loop(self):
        """Main perception loop"""
        while self.running:
            try:
                # Read environment
                env_data = await self.read_environment()
                await self.publish("environment", env_data)
                
                # Read GPIO if available
                if self.sensors.get("gpio"):
                    gpio_data = await self.read_gpio()
                    await self.publish("gpio", gpio_data)
                
                # Read I2C sensors if available
                if self.sensors.get("i2c"):
                    i2c_data = await self.read_i2c_sensors()
                    await self.publish("i2c", i2c_data)
                
            except Exception as e:
                logger.error(f"Perception loop error: {e}")
            
            await asyncio.sleep(1)
    
    async def run(self):
        """Run the agent"""
        logger.info("Starting Perception Agent")
        
        await self.connect()
        await self.detect_sensors()
        
        logger.info(f"Detected sensors: {self.sensors}")
        
        self.running = True
        
        try:
            await self.perception_loop()
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            self.running = False
            if self.redis:
                await self.redis.close()


async def main():
    agent = PerceptionAgent()
    await agent.run()


if __name__ == "__main__":
    asyncio.run(main())
