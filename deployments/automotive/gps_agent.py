#!/usr/bin/env python3
"""
NIS Car - GPS Agent
Reads GPS data from serial NMEA device and streams location to Redis/Kafka

Supports:
- NEO-M8N GPS Module (USB/UART)
- Any NMEA-compatible GPS receiver
- gpsd daemon
"""

import asyncio
import json
import logging
import os
import re
from datetime import datetime
from typing import Optional, Dict, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def parse_nmea_gga(sentence: str) -> Optional[Dict[str, Any]]:
    """Parse NMEA GGA sentence for position fix"""
    # $GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,47.0,M,,*47
    try:
        parts = sentence.split(',')
        if len(parts) < 15 or not parts[0].endswith('GGA'):
            return None
        
        time_str = parts[1]
        lat = parts[2]
        lat_dir = parts[3]
        lon = parts[4]
        lon_dir = parts[5]
        fix_quality = int(parts[6]) if parts[6] else 0
        num_sats = int(parts[7]) if parts[7] else 0
        hdop = float(parts[8]) if parts[8] else 0
        altitude = float(parts[9]) if parts[9] else 0
        
        if fix_quality == 0:
            return None
        
        # Convert to decimal degrees
        lat_deg = float(lat[:2]) + float(lat[2:]) / 60
        if lat_dir == 'S':
            lat_deg = -lat_deg
        
        lon_deg = float(lon[:3]) + float(lon[3:]) / 60
        if lon_dir == 'W':
            lon_deg = -lon_deg
        
        return {
            'latitude': round(lat_deg, 6),
            'longitude': round(lon_deg, 6),
            'altitude': altitude,
            'satellites': num_sats,
            'hdop': hdop,
            'fix_quality': fix_quality,
            'time': time_str,
        }
    except Exception as e:
        logger.debug(f"GGA parse error: {e}")
        return None


def parse_nmea_rmc(sentence: str) -> Optional[Dict[str, Any]]:
    """Parse NMEA RMC sentence for speed and heading"""
    # $GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A
    try:
        parts = sentence.split(',')
        if len(parts) < 12 or not parts[0].endswith('RMC'):
            return None
        
        status = parts[2]
        if status != 'A':  # A=Active, V=Void
            return None
        
        speed_knots = float(parts[7]) if parts[7] else 0
        heading = float(parts[8]) if parts[8] else 0
        date_str = parts[9]
        
        # Convert knots to km/h
        speed_kmh = speed_knots * 1.852
        
        return {
            'speed_gps': round(speed_kmh, 1),
            'heading': round(heading, 1),
            'date': date_str,
        }
    except Exception as e:
        logger.debug(f"RMC parse error: {e}")
        return None


class GPSAgent:
    """GPS Agent for vehicle location tracking"""
    
    def __init__(self, port: str = "/dev/ttyUSB0", baudrate: int = 9600):
        self.port = port
        self.baudrate = baudrate
        self.location: Dict[str, Any] = {}
        self.redis_client = None
        self.kafka_producer = None
        self.serial = None
        
    async def connect_serial(self) -> bool:
        """Connect to GPS serial port"""
        try:
            import serial_asyncio
            self.reader, self.writer = await serial_asyncio.open_serial_connection(
                url=self.port,
                baudrate=self.baudrate
            )
            logger.info(f"Connected to GPS: {self.port}")
            return True
        except Exception as e:
            logger.warning(f"GPS serial connection failed: {e}")
            return False
    
    async def connect_gpsd(self) -> bool:
        """Connect to gpsd daemon"""
        try:
            import gps
            self.gpsd = gps.gps(mode=gps.WATCH_ENABLE)
            logger.info("Connected to gpsd")
            return True
        except Exception as e:
            logger.warning(f"gpsd connection failed: {e}")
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
    
    async def read_nmea(self):
        """Read and parse NMEA sentences from serial"""
        try:
            while True:
                line = await self.reader.readline()
                sentence = line.decode('ascii', errors='ignore').strip()
                
                if sentence.startswith('$'):
                    # Parse GGA for position
                    gga = parse_nmea_gga(sentence)
                    if gga:
                        self.location.update(gga)
                    
                    # Parse RMC for speed/heading
                    rmc = parse_nmea_rmc(sentence)
                    if rmc:
                        self.location.update(rmc)
                        
        except Exception as e:
            logger.error(f"NMEA read error: {e}")
    
    async def read_gpsd(self):
        """Read from gpsd daemon"""
        try:
            while True:
                report = self.gpsd.next()
                if report['class'] == 'TPV':
                    self.location = {
                        'latitude': getattr(report, 'lat', None),
                        'longitude': getattr(report, 'lon', None),
                        'altitude': getattr(report, 'alt', None),
                        'speed_gps': getattr(report, 'speed', 0) * 3.6,  # m/s to km/h
                        'heading': getattr(report, 'track', None),
                        'fix_quality': 1 if getattr(report, 'mode', 0) >= 2 else 0,
                    }
                await asyncio.sleep(0.1)
        except Exception as e:
            logger.error(f"gpsd read error: {e}")
    
    def simulate_location(self):
        """Generate simulated GPS data"""
        import random
        
        # Simulate driving around a location
        base_lat = self.location.get('latitude', 40.7128)
        base_lon = self.location.get('longitude', -74.0060)
        
        self.location = {
            'latitude': round(base_lat + random.uniform(-0.001, 0.001), 6),
            'longitude': round(base_lon + random.uniform(-0.001, 0.001), 6),
            'altitude': round(50 + random.uniform(-5, 5), 1),
            'speed_gps': round(random.uniform(0, 80), 1),
            'heading': round(random.uniform(0, 360), 1),
            'satellites': random.randint(6, 12),
            'hdop': round(random.uniform(0.8, 2.0), 1),
            'fix_quality': 1,
        }
    
    async def publish_location(self):
        """Publish location to Redis"""
        if not self.location:
            return
        
        payload = {
            'timestamp': datetime.utcnow().isoformat(),
            'vehicle_id': os.getenv('VEHICLE_ID', 'nis-car-001'),
            'location': self.location,
        }
        
        if self.redis_client:
            try:
                await self.redis_client.set(
                    f"vehicle:{payload['vehicle_id']}:location",
                    json.dumps(payload),
                    ex=60
                )
                await self.redis_client.publish('vehicle.location', json.dumps(payload))
            except Exception as e:
                logger.error(f"Redis publish failed: {e}")
        
        logger.info(
            f"GPS: {self.location.get('latitude', 0):.6f}, "
            f"{self.location.get('longitude', 0):.6f} | "
            f"Speed: {self.location.get('speed_gps', 0):.1f} km/h | "
            f"Heading: {self.location.get('heading', 0):.0f}°"
        )
    
    async def run(self):
        """Main agent loop"""
        logger.info("Starting NIS Car GPS Agent")
        
        # Try to connect to GPS
        serial_connected = await self.connect_serial()
        gpsd_connected = False
        
        if not serial_connected:
            gpsd_connected = await self.connect_gpsd()
        
        await self.connect_redis()
        
        simulation_mode = not (serial_connected or gpsd_connected)
        if simulation_mode:
            logger.info("Running in simulation mode")
        
        # Start GPS reader task
        if serial_connected:
            asyncio.create_task(self.read_nmea())
        elif gpsd_connected:
            asyncio.create_task(self.read_gpsd())
        
        try:
            while True:
                if simulation_mode:
                    self.simulate_location()
                
                await self.publish_location()
                await asyncio.sleep(1)  # 1 Hz update rate
                
        except KeyboardInterrupt:
            logger.info("Shutting down...")
        finally:
            if self.redis_client:
                await self.redis_client.close()


async def main():
    port = os.getenv('GPS_PORT', '/dev/ttyUSB0')
    baudrate = int(os.getenv('GPS_BAUDRATE', 9600))
    
    agent = GPSAgent(port=port, baudrate=baudrate)
    await agent.run()


if __name__ == '__main__':
    asyncio.run(main())
