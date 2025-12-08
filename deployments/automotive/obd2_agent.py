#!/usr/bin/env python3
"""
NIS Car - OBD-II Agent
Reads vehicle telemetry via CAN bus and streams to Kafka/Redis

Supports:
- Longan Serial CAN Module (UART)
- MCP2515 SPI CAN Controller
- ELM327 Bluetooth/USB adapters
"""

import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from typing import Optional, Dict, Any

# OBD-II PIDs (Mode 01)
OBD_PIDS = {
    0x00: ("pids_supported_01_20", None),
    0x04: ("engine_load", lambda x: x[0] * 100 / 255),
    0x05: ("coolant_temp", lambda x: x[0] - 40),
    0x06: ("short_fuel_trim_1", lambda x: (x[0] - 128) * 100 / 128),
    0x07: ("long_fuel_trim_1", lambda x: (x[0] - 128) * 100 / 128),
    0x0B: ("intake_pressure", lambda x: x[0]),
    0x0C: ("rpm", lambda x: ((x[0] * 256) + x[1]) / 4),
    0x0D: ("speed", lambda x: x[0]),
    0x0E: ("timing_advance", lambda x: (x[0] / 2) - 64),
    0x0F: ("intake_temp", lambda x: x[0] - 40),
    0x10: ("maf", lambda x: ((x[0] * 256) + x[1]) / 100),
    0x11: ("throttle", lambda x: x[0] * 100 / 255),
    0x1C: ("obd_standard", lambda x: x[0]),
    0x1F: ("runtime", lambda x: (x[0] * 256) + x[1]),
    0x21: ("distance_mil", lambda x: (x[0] * 256) + x[1]),
    0x2F: ("fuel_level", lambda x: x[0] * 100 / 255),
    0x33: ("barometric", lambda x: x[0]),
    0x42: ("control_voltage", lambda x: ((x[0] * 256) + x[1]) / 1000),
    0x46: ("ambient_temp", lambda x: x[0] - 40),
    0x5C: ("oil_temp", lambda x: x[0] - 40),
}

# Priority PIDs for fast polling
FAST_PIDS = [0x0C, 0x0D, 0x04, 0x05, 0x11]  # RPM, Speed, Load, Coolant, Throttle
SLOW_PIDS = [0x0F, 0x10, 0x2F, 0x42, 0x46, 0x5C]  # Intake, MAF, Fuel, Voltage, Ambient, Oil

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)
logger = logging.getLogger(__name__)


class OBD2Agent:
    """OBD-II Agent for vehicle telemetry"""
    
    def __init__(self, interface: str = "slcan0", kafka_servers: str = "localhost:9092"):
        self.interface = interface
        self.kafka_servers = kafka_servers
        self.telemetry: Dict[str, Any] = {}
        self.connected = False
        self.can_socket = None
        self.kafka_producer = None
        self.redis_client = None
        
    async def connect_can(self) -> bool:
        """Connect to CAN interface"""
        try:
            import can
            self.can_bus = can.interface.Bus(
                channel=self.interface,
                bustype='socketcan',
                bitrate=500000
            )
            self.connected = True
            logger.info(f"Connected to CAN interface: {self.interface}")
            return True
        except Exception as e:
            logger.warning(f"CAN connection failed: {e}")
            logger.info("Running in simulation mode")
            return False
    
    async def connect_kafka(self) -> bool:
        """Connect to Kafka"""
        try:
            from aiokafka import AIOKafkaProducer
            self.kafka_producer = AIOKafkaProducer(
                bootstrap_servers=self.kafka_servers,
                value_serializer=lambda v: json.dumps(v).encode('utf-8')
            )
            await self.kafka_producer.start()
            logger.info(f"Connected to Kafka: {self.kafka_servers}")
            return True
        except Exception as e:
            logger.warning(f"Kafka connection failed: {e}")
            return False
    
    async def connect_redis(self) -> bool:
        """Connect to Redis"""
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
    
    def send_obd_request(self, pid: int) -> Optional[bytes]:
        """Send OBD-II request and get response"""
        if not self.connected or not self.can_bus:
            return None
        
        try:
            import can
            # OBD-II request: 7DF (broadcast) or 7E0-7E7 (specific ECU)
            msg = can.Message(
                arbitration_id=0x7DF,
                data=[0x02, 0x01, pid, 0x00, 0x00, 0x00, 0x00, 0x00],
                is_extended_id=False
            )
            self.can_bus.send(msg)
            
            # Wait for response (7E8-7EF)
            response = self.can_bus.recv(timeout=0.1)
            if response and 0x7E8 <= response.arbitration_id <= 0x7EF:
                return response.data
        except Exception as e:
            logger.error(f"OBD request failed for PID {hex(pid)}: {e}")
        
        return None
    
    def parse_obd_response(self, pid: int, data: bytes) -> Optional[float]:
        """Parse OBD-II response data"""
        if pid not in OBD_PIDS:
            return None
        
        name, parser = OBD_PIDS[pid]
        if parser is None:
            return None
        
        try:
            # Response format: [length, 0x41, pid, data...]
            if len(data) >= 4 and data[1] == 0x41 and data[2] == pid:
                value = parser(data[3:])
                self.telemetry[name] = value
                return value
        except Exception as e:
            logger.error(f"Parse error for PID {hex(pid)}: {e}")
        
        return None
    
    async def poll_fast_pids(self):
        """Poll high-priority PIDs"""
        for pid in FAST_PIDS:
            response = self.send_obd_request(pid)
            if response:
                self.parse_obd_response(pid, response)
            await asyncio.sleep(0.02)  # 50Hz max
    
    async def poll_slow_pids(self):
        """Poll low-priority PIDs"""
        for pid in SLOW_PIDS:
            response = self.send_obd_request(pid)
            if response:
                self.parse_obd_response(pid, response)
            await asyncio.sleep(0.1)
    
    def simulate_telemetry(self):
        """Generate simulated telemetry for testing"""
        import random
        
        base_speed = self.telemetry.get('speed', 60)
        base_rpm = self.telemetry.get('rpm', 2500)
        
        self.telemetry.update({
            'speed': max(0, min(200, base_speed + random.uniform(-5, 5))),
            'rpm': max(800, min(7000, base_rpm + random.uniform(-100, 100))),
            'engine_load': random.uniform(20, 60),
            'coolant_temp': random.uniform(85, 95),
            'intake_temp': random.uniform(25, 40),
            'throttle': random.uniform(10, 50),
            'maf': random.uniform(8, 20),
            'fuel_level': max(0, self.telemetry.get('fuel_level', 75) - 0.001),
            'control_voltage': random.uniform(12.4, 14.2),
            'ambient_temp': random.uniform(20, 30),
        })
    
    async def publish_telemetry(self):
        """Publish telemetry to Kafka and Redis"""
        payload = {
            'timestamp': datetime.utcnow().isoformat(),
            'vehicle_id': os.getenv('VEHICLE_ID', 'nis-car-001'),
            'telemetry': self.telemetry,
            'connected': self.connected,
        }
        
        # Publish to Kafka
        if self.kafka_producer:
            try:
                await self.kafka_producer.send('vehicle.telemetry', payload)
            except Exception as e:
                logger.error(f"Kafka publish failed: {e}")
        
        # Publish to Redis (for real-time dashboard)
        if self.redis_client:
            try:
                await self.redis_client.set(
                    f"vehicle:{payload['vehicle_id']}:telemetry",
                    json.dumps(payload),
                    ex=60  # Expire after 60s
                )
                await self.redis_client.publish(
                    'vehicle.telemetry',
                    json.dumps(payload)
                )
            except Exception as e:
                logger.error(f"Redis publish failed: {e}")
        
        # Log summary
        logger.info(
            f"Speed: {self.telemetry.get('speed', 0):.0f} km/h | "
            f"RPM: {self.telemetry.get('rpm', 0):.0f} | "
            f"Temp: {self.telemetry.get('coolant_temp', 0):.0f}°C"
        )
    
    async def run(self):
        """Main agent loop"""
        logger.info("Starting NIS Car OBD-II Agent")
        
        # Connect to services
        await self.connect_can()
        await self.connect_kafka()
        await self.connect_redis()
        
        # Initialize telemetry
        self.telemetry = {
            'speed': 0,
            'rpm': 800,
            'engine_load': 0,
            'coolant_temp': 20,
            'intake_temp': 20,
            'throttle': 0,
            'maf': 0,
            'fuel_level': 75,
            'control_voltage': 12.6,
            'ambient_temp': 25,
        }
        
        fast_poll_interval = 0.1  # 10Hz for fast PIDs
        slow_poll_interval = 1.0  # 1Hz for slow PIDs
        publish_interval = 0.5   # 2Hz for publishing
        
        last_slow_poll = 0
        last_publish = 0
        
        try:
            while True:
                now = asyncio.get_event_loop().time()
                
                if self.connected:
                    # Poll fast PIDs
                    await self.poll_fast_pids()
                    
                    # Poll slow PIDs periodically
                    if now - last_slow_poll >= slow_poll_interval:
                        await self.poll_slow_pids()
                        last_slow_poll = now
                else:
                    # Simulation mode
                    self.simulate_telemetry()
                
                # Publish telemetry
                if now - last_publish >= publish_interval:
                    await self.publish_telemetry()
                    last_publish = now
                
                await asyncio.sleep(fast_poll_interval)
                
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            if self.kafka_producer:
                await self.kafka_producer.stop()
            if self.redis_client:
                await self.redis_client.close()
            if self.can_bus:
                self.can_bus.shutdown()


async def main():
    interface = os.getenv('CAN_INTERFACE', 'slcan0')
    kafka_servers = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    
    agent = OBD2Agent(interface=interface, kafka_servers=kafka_servers)
    await agent.run()


if __name__ == '__main__':
    asyncio.run(main())
