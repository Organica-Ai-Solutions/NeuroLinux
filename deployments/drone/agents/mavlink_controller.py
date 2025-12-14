#!/usr/bin/env python3
"""
🚁 MAVLink Flight Controller Integration for NeuroLinux

Real flight control via MAVLink protocol for:
- Pixhawk/ArduPilot flight controllers
- PX4 autopilot systems
- SITL (Software In The Loop) simulation

Features:
- Connection management (serial, UDP, TCP)
- Telemetry streaming (position, attitude, battery, GPS)
- Flight mode control
- Waypoint missions
- Velocity/position commands
- Arming/disarming
- Emergency stop (RTL, Land, Kill)
- Heartbeat monitoring
"""

import asyncio
import logging
import time
import math
from typing import Optional, Dict, Any, List, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from collections import deque

logger = logging.getLogger(__name__)

# Try to import pymavlink
try:
    from pymavlink import mavutil
    from pymavlink.dialects.v20 import common as mavlink
    MAVLINK_AVAILABLE = True
except ImportError:
    MAVLINK_AVAILABLE = False
    logger.warning("pymavlink not installed. Install with: pip install pymavlink")


class FlightMode(Enum):
    """Common flight modes across ArduPilot and PX4"""
    STABILIZE = "STABILIZE"
    ALT_HOLD = "ALT_HOLD"
    LOITER = "LOITER"
    AUTO = "AUTO"
    GUIDED = "GUIDED"
    RTL = "RTL"
    LAND = "LAND"
    POSHOLD = "POSHOLD"
    BRAKE = "BRAKE"
    ACRO = "ACRO"
    SPORT = "SPORT"
    FLIP = "FLIP"
    AUTOTUNE = "AUTOTUNE"
    THROW = "THROW"
    AVOID_ADSB = "AVOID_ADSB"
    GUIDED_NOGPS = "GUIDED_NOGPS"
    SMART_RTL = "SMART_RTL"
    FLOWHOLD = "FLOWHOLD"
    FOLLOW = "FOLLOW"
    ZIGZAG = "ZIGZAG"


class ConnectionType(Enum):
    """MAVLink connection types"""
    SERIAL = "serial"
    UDP = "udp"
    TCP = "tcp"
    SITL = "sitl"


@dataclass
class VehicleState:
    """Current vehicle state from telemetry"""
    # Position
    latitude: float = 0.0
    longitude: float = 0.0
    altitude_msl: float = 0.0  # meters above sea level
    altitude_rel: float = 0.0  # meters above home
    
    # Attitude (radians)
    roll: float = 0.0
    pitch: float = 0.0
    yaw: float = 0.0
    
    # Velocity (m/s)
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    groundspeed: float = 0.0
    airspeed: float = 0.0
    
    # Battery
    battery_voltage: float = 0.0
    battery_current: float = 0.0
    battery_remaining: int = 100  # percentage
    
    # GPS
    gps_fix_type: int = 0
    gps_satellites: int = 0
    gps_hdop: float = 99.99
    
    # Status
    armed: bool = False
    flight_mode: str = "UNKNOWN"
    system_status: int = 0
    
    # Timestamps
    last_heartbeat: float = 0.0
    last_position: float = 0.0
    last_attitude: float = 0.0
    
    def is_healthy(self) -> bool:
        """Check if vehicle telemetry is healthy"""
        now = time.time()
        return (
            now - self.last_heartbeat < 3.0 and
            self.gps_fix_type >= 3 and
            self.battery_remaining > 10
        )


@dataclass
class Waypoint:
    """Mission waypoint"""
    seq: int
    lat: float
    lon: float
    alt: float
    command: int = 16  # MAV_CMD_NAV_WAYPOINT
    param1: float = 0  # Hold time
    param2: float = 0  # Acceptance radius
    param3: float = 0  # Pass through (0) or orbit
    param4: float = 0  # Yaw angle
    frame: int = 3  # MAV_FRAME_GLOBAL_RELATIVE_ALT
    current: int = 0
    autocontinue: int = 1


class MAVLinkController:
    """
    MAVLink flight controller for real drone control
    
    Supports:
    - ArduPilot (Copter, Plane, Rover)
    - PX4
    - SITL simulation
    """
    
    # ArduPilot mode mappings
    ARDUPILOT_MODES = {
        0: "STABILIZE", 1: "ACRO", 2: "ALT_HOLD", 3: "AUTO",
        4: "GUIDED", 5: "LOITER", 6: "RTL", 7: "CIRCLE",
        9: "LAND", 11: "DRIFT", 13: "SPORT", 14: "FLIP",
        15: "AUTOTUNE", 16: "POSHOLD", 17: "BRAKE", 18: "THROW",
        19: "AVOID_ADSB", 20: "GUIDED_NOGPS", 21: "SMART_RTL",
        22: "FLOWHOLD", 23: "FOLLOW", 24: "ZIGZAG"
    }
    
    def __init__(
        self,
        connection_string: str = "udp:127.0.0.1:14550",
        source_system: int = 255,
        source_component: int = 0,
        baud: int = 57600
    ):
        """
        Initialize MAVLink controller
        
        Args:
            connection_string: MAVLink connection string
                - Serial: "/dev/ttyUSB0" or "/dev/ttyACM0"
                - UDP: "udp:127.0.0.1:14550"
                - TCP: "tcp:127.0.0.1:5760"
                - SITL: "udp:127.0.0.1:14550"
            source_system: MAVLink system ID
            source_component: MAVLink component ID
            baud: Serial baud rate (for serial connections)
        """
        self.connection_string = connection_string
        self.source_system = source_system
        self.source_component = source_component
        self.baud = baud
        
        self.connection: Optional[Any] = None
        self.state = VehicleState()
        self.connected = False
        self.running = False
        
        # Message handlers
        self._message_handlers: Dict[str, List[Callable]] = {}
        
        # Telemetry history
        self.position_history: deque = deque(maxlen=100)
        self.attitude_history: deque = deque(maxlen=100)
        
        # Mission
        self.mission_items: List[Waypoint] = []
        self.current_mission_item = 0
        
        # Callbacks
        self.on_state_change: Optional[Callable[[VehicleState], None]] = None
        self.on_mode_change: Optional[Callable[[str], None]] = None
        self.on_armed_change: Optional[Callable[[bool], None]] = None
        
    async def connect(self) -> bool:
        """Establish MAVLink connection"""
        if not MAVLINK_AVAILABLE:
            logger.error("pymavlink not available")
            return False
            
        try:
            logger.info(f"Connecting to {self.connection_string}...")
            
            self.connection = mavutil.mavlink_connection(
                self.connection_string,
                baud=self.baud,
                source_system=self.source_system,
                source_component=self.source_component
            )
            
            # Wait for heartbeat
            logger.info("Waiting for heartbeat...")
            msg = self.connection.wait_heartbeat(timeout=10)
            
            if msg:
                self.connected = True
                self.state.last_heartbeat = time.time()
                logger.info(f"Connected! System {self.connection.target_system}, Component {self.connection.target_component}")
                
                # Request data streams
                await self._request_data_streams()
                
                return True
            else:
                logger.error("No heartbeat received")
                return False
                
        except Exception as e:
            logger.error(f"Connection failed: {e}")
            return False
    
    async def _request_data_streams(self):
        """Request telemetry data streams"""
        if not self.connection:
            return
            
        # Request all data streams at 4Hz
        self.connection.mav.request_data_stream_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_DATA_STREAM_ALL,
            4,  # Hz
            1   # Start
        )
        
        # Request specific streams at higher rates
        streams = [
            (mavutil.mavlink.MAV_DATA_STREAM_POSITION, 10),
            (mavutil.mavlink.MAV_DATA_STREAM_EXTRA1, 10),  # Attitude
            (mavutil.mavlink.MAV_DATA_STREAM_EXTRA2, 2),   # VFR_HUD
            (mavutil.mavlink.MAV_DATA_STREAM_EXTENDED_STATUS, 2),
        ]
        
        for stream_id, rate in streams:
            self.connection.mav.request_data_stream_send(
                self.connection.target_system,
                self.connection.target_component,
                stream_id,
                rate,
                1
            )
    
    async def disconnect(self):
        """Close MAVLink connection"""
        self.running = False
        self.connected = False
        if self.connection:
            self.connection.close()
            self.connection = None
        logger.info("Disconnected")
    
    async def run(self):
        """Main telemetry loop"""
        self.running = True
        
        while self.running and self.connected:
            try:
                # Process incoming messages
                msg = self.connection.recv_match(blocking=False)
                
                if msg:
                    await self._process_message(msg)
                    
                await asyncio.sleep(0.01)  # 100Hz loop
                
            except Exception as e:
                logger.error(f"Telemetry error: {e}")
                await asyncio.sleep(0.1)
    
    async def _process_message(self, msg):
        """Process incoming MAVLink message"""
        msg_type = msg.get_type()
        
        if msg_type == "HEARTBEAT":
            self._handle_heartbeat(msg)
        elif msg_type == "GLOBAL_POSITION_INT":
            self._handle_global_position(msg)
        elif msg_type == "ATTITUDE":
            self._handle_attitude(msg)
        elif msg_type == "VFR_HUD":
            self._handle_vfr_hud(msg)
        elif msg_type == "SYS_STATUS":
            self._handle_sys_status(msg)
        elif msg_type == "GPS_RAW_INT":
            self._handle_gps_raw(msg)
        elif msg_type == "BATTERY_STATUS":
            self._handle_battery(msg)
        elif msg_type == "MISSION_CURRENT":
            self._handle_mission_current(msg)
        elif msg_type == "MISSION_ITEM_REACHED":
            self._handle_mission_reached(msg)
            
        # Call registered handlers
        if msg_type in self._message_handlers:
            for handler in self._message_handlers[msg_type]:
                try:
                    handler(msg)
                except Exception as e:
                    logger.error(f"Handler error for {msg_type}: {e}")
    
    def _handle_heartbeat(self, msg):
        """Handle heartbeat message"""
        old_armed = self.state.armed
        old_mode = self.state.flight_mode
        
        self.state.last_heartbeat = time.time()
        self.state.armed = (msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED) != 0
        self.state.system_status = msg.system_status
        
        # Decode flight mode
        if msg.autopilot == mavutil.mavlink.MAV_AUTOPILOT_ARDUPILOTMEGA:
            self.state.flight_mode = self.ARDUPILOT_MODES.get(msg.custom_mode, f"MODE_{msg.custom_mode}")
        else:
            self.state.flight_mode = f"MODE_{msg.custom_mode}"
            
        # Callbacks
        if self.state.armed != old_armed and self.on_armed_change:
            self.on_armed_change(self.state.armed)
        if self.state.flight_mode != old_mode and self.on_mode_change:
            self.on_mode_change(self.state.flight_mode)
    
    def _handle_global_position(self, msg):
        """Handle global position message"""
        self.state.latitude = msg.lat / 1e7
        self.state.longitude = msg.lon / 1e7
        self.state.altitude_msl = msg.alt / 1000.0
        self.state.altitude_rel = msg.relative_alt / 1000.0
        self.state.vx = msg.vx / 100.0
        self.state.vy = msg.vy / 100.0
        self.state.vz = msg.vz / 100.0
        self.state.last_position = time.time()
        
        # Store history
        self.position_history.append({
            "lat": self.state.latitude,
            "lon": self.state.longitude,
            "alt": self.state.altitude_rel,
            "time": self.state.last_position
        })
        
        if self.on_state_change:
            self.on_state_change(self.state)
    
    def _handle_attitude(self, msg):
        """Handle attitude message"""
        self.state.roll = msg.roll
        self.state.pitch = msg.pitch
        self.state.yaw = msg.yaw
        self.state.last_attitude = time.time()
        
        self.attitude_history.append({
            "roll": math.degrees(self.state.roll),
            "pitch": math.degrees(self.state.pitch),
            "yaw": math.degrees(self.state.yaw),
            "time": self.state.last_attitude
        })
    
    def _handle_vfr_hud(self, msg):
        """Handle VFR HUD message"""
        self.state.groundspeed = msg.groundspeed
        self.state.airspeed = msg.airspeed
    
    def _handle_sys_status(self, msg):
        """Handle system status message"""
        self.state.battery_voltage = msg.voltage_battery / 1000.0
        self.state.battery_current = msg.current_battery / 100.0
        self.state.battery_remaining = msg.battery_remaining
    
    def _handle_gps_raw(self, msg):
        """Handle GPS raw message"""
        self.state.gps_fix_type = msg.fix_type
        self.state.gps_satellites = msg.satellites_visible
        self.state.gps_hdop = msg.eph / 100.0 if msg.eph != 65535 else 99.99
    
    def _handle_battery(self, msg):
        """Handle battery status message"""
        if msg.voltages[0] != 65535:
            self.state.battery_voltage = msg.voltages[0] / 1000.0
        self.state.battery_remaining = msg.battery_remaining
    
    def _handle_mission_current(self, msg):
        """Handle mission current message"""
        self.current_mission_item = msg.seq
    
    def _handle_mission_reached(self, msg):
        """Handle mission item reached message"""
        logger.info(f"Reached waypoint {msg.seq}")
    
    # ==================== COMMANDS ====================
    
    async def arm(self, force: bool = False) -> bool:
        """Arm the vehicle"""
        if not self.connected:
            return False
            
        logger.info("Arming...")
        
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0,
            1,  # Arm
            21196 if force else 0,  # Force arm magic number
            0, 0, 0, 0, 0
        )
        
        # Wait for arm
        for _ in range(30):
            await asyncio.sleep(0.1)
            if self.state.armed:
                logger.info("Armed!")
                return True
                
        logger.error("Arm failed")
        return False
    
    async def disarm(self, force: bool = False) -> bool:
        """Disarm the vehicle"""
        if not self.connected:
            return False
            
        logger.info("Disarming...")
        
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0,
            0,  # Disarm
            21196 if force else 0,
            0, 0, 0, 0, 0
        )
        
        for _ in range(30):
            await asyncio.sleep(0.1)
            if not self.state.armed:
                logger.info("Disarmed!")
                return True
                
        logger.error("Disarm failed")
        return False
    
    async def set_mode(self, mode: str) -> bool:
        """Set flight mode"""
        if not self.connected:
            return False
            
        # Find mode number
        mode_num = None
        for num, name in self.ARDUPILOT_MODES.items():
            if name == mode.upper():
                mode_num = num
                break
                
        if mode_num is None:
            logger.error(f"Unknown mode: {mode}")
            return False
            
        logger.info(f"Setting mode to {mode}...")
        
        self.connection.mav.set_mode_send(
            self.connection.target_system,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            mode_num
        )
        
        for _ in range(30):
            await asyncio.sleep(0.1)
            if self.state.flight_mode == mode.upper():
                logger.info(f"Mode set to {mode}")
                return True
                
        logger.error(f"Failed to set mode to {mode}")
        return False
    
    async def takeoff(self, altitude: float = 10.0) -> bool:
        """Takeoff to specified altitude"""
        if not self.connected or not self.state.armed:
            return False
            
        logger.info(f"Taking off to {altitude}m...")
        
        # Set GUIDED mode first
        if not await self.set_mode("GUIDED"):
            return False
            
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
            0,
            0, 0, 0, 0, 0, 0,
            altitude
        )
        
        # Wait for takeoff
        for _ in range(100):
            await asyncio.sleep(0.1)
            if self.state.altitude_rel >= altitude * 0.9:
                logger.info(f"Takeoff complete at {self.state.altitude_rel:.1f}m")
                return True
                
        logger.warning("Takeoff timeout")
        return False
    
    async def land(self) -> bool:
        """Land the vehicle"""
        logger.info("Landing...")
        return await self.set_mode("LAND")
    
    async def rtl(self) -> bool:
        """Return to launch"""
        logger.info("Returning to launch...")
        return await self.set_mode("RTL")
    
    async def goto(self, lat: float, lon: float, alt: float) -> bool:
        """Go to GPS position"""
        if not self.connected:
            return False
            
        logger.info(f"Going to ({lat}, {lon}) at {alt}m")
        
        # Ensure GUIDED mode
        if self.state.flight_mode != "GUIDED":
            if not await self.set_mode("GUIDED"):
                return False
        
        self.connection.mav.mission_item_send(
            self.connection.target_system,
            self.connection.target_component,
            0,  # seq
            mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT,
            mavutil.mavlink.MAV_CMD_NAV_WAYPOINT,
            2,  # current (2 = guided mode target)
            1,  # autocontinue
            0, 0, 0, 0,  # params
            lat, lon, alt
        )
        
        return True
    
    async def set_velocity(self, vx: float, vy: float, vz: float, yaw_rate: float = 0) -> bool:
        """Set velocity in body frame (m/s)"""
        if not self.connected:
            return False
            
        self.connection.mav.set_position_target_local_ned_send(
            0,  # time_boot_ms
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_FRAME_BODY_NED,
            0b0000011111000111,  # type_mask (velocity only)
            0, 0, 0,  # position (ignored)
            vx, vy, vz,  # velocity
            0, 0, 0,  # acceleration (ignored)
            0, yaw_rate  # yaw, yaw_rate
        )
        
        return True
    
    async def set_position_ned(self, north: float, east: float, down: float) -> bool:
        """Set position in NED frame relative to home"""
        if not self.connected:
            return False
            
        self.connection.mav.set_position_target_local_ned_send(
            0,
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_FRAME_LOCAL_NED,
            0b0000111111111000,  # type_mask (position only)
            north, east, down,
            0, 0, 0,
            0, 0, 0,
            0, 0
        )
        
        return True
    
    async def emergency_stop(self) -> bool:
        """Emergency motor kill"""
        logger.warning("EMERGENCY STOP!")
        
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_FLIGHTTERMINATION,
            0,
            1,  # Terminate
            0, 0, 0, 0, 0, 0
        )
        
        return True
    
    # ==================== MISSIONS ====================
    
    async def upload_mission(self, waypoints: List[Waypoint]) -> bool:
        """Upload mission to vehicle"""
        if not self.connected:
            return False
            
        logger.info(f"Uploading mission with {len(waypoints)} waypoints...")
        
        # Clear existing mission
        self.connection.mav.mission_clear_all_send(
            self.connection.target_system,
            self.connection.target_component
        )
        await asyncio.sleep(0.5)
        
        # Send mission count
        self.connection.mav.mission_count_send(
            self.connection.target_system,
            self.connection.target_component,
            len(waypoints)
        )
        
        # Wait for mission requests and send items
        for wp in waypoints:
            # Wait for request
            msg = self.connection.recv_match(type='MISSION_REQUEST', blocking=True, timeout=5)
            if not msg:
                logger.error("Mission upload timeout")
                return False
                
            # Send waypoint
            self.connection.mav.mission_item_send(
                self.connection.target_system,
                self.connection.target_component,
                wp.seq,
                wp.frame,
                wp.command,
                wp.current,
                wp.autocontinue,
                wp.param1, wp.param2, wp.param3, wp.param4,
                wp.lat, wp.lon, wp.alt
            )
        
        # Wait for ack
        msg = self.connection.recv_match(type='MISSION_ACK', blocking=True, timeout=5)
        if msg and msg.type == 0:
            logger.info("Mission uploaded successfully")
            self.mission_items = waypoints
            return True
        else:
            logger.error("Mission upload failed")
            return False
    
    async def start_mission(self) -> bool:
        """Start the uploaded mission"""
        if not self.connected:
            return False
            
        logger.info("Starting mission...")
        
        # Set AUTO mode
        if not await self.set_mode("AUTO"):
            return False
            
        # Arm if needed
        if not self.state.armed:
            if not await self.arm():
                return False
        
        return True
    
    # ==================== UTILITIES ====================
    
    def register_handler(self, msg_type: str, handler: Callable):
        """Register a message handler"""
        if msg_type not in self._message_handlers:
            self._message_handlers[msg_type] = []
        self._message_handlers[msg_type].append(handler)
    
    def get_distance_to(self, lat: float, lon: float) -> float:
        """Get distance to a GPS point in meters"""
        R = 6371000  # Earth radius in meters
        
        lat1 = math.radians(self.state.latitude)
        lat2 = math.radians(lat)
        dlat = math.radians(lat - self.state.latitude)
        dlon = math.radians(lon - self.state.longitude)
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    def get_bearing_to(self, lat: float, lon: float) -> float:
        """Get bearing to a GPS point in degrees"""
        lat1 = math.radians(self.state.latitude)
        lat2 = math.radians(lat)
        dlon = math.radians(lon - self.state.longitude)
        
        x = math.sin(dlon) * math.cos(lat2)
        y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
        
        bearing = math.atan2(x, y)
        return (math.degrees(bearing) + 360) % 360
    
    def get_telemetry(self) -> Dict[str, Any]:
        """Get current telemetry as dict"""
        return {
            "position": {
                "lat": self.state.latitude,
                "lon": self.state.longitude,
                "alt_msl": self.state.altitude_msl,
                "alt_rel": self.state.altitude_rel
            },
            "attitude": {
                "roll": math.degrees(self.state.roll),
                "pitch": math.degrees(self.state.pitch),
                "yaw": math.degrees(self.state.yaw)
            },
            "velocity": {
                "vx": self.state.vx,
                "vy": self.state.vy,
                "vz": self.state.vz,
                "groundspeed": self.state.groundspeed
            },
            "battery": {
                "voltage": self.state.battery_voltage,
                "current": self.state.battery_current,
                "remaining": self.state.battery_remaining
            },
            "gps": {
                "fix_type": self.state.gps_fix_type,
                "satellites": self.state.gps_satellites,
                "hdop": self.state.gps_hdop
            },
            "status": {
                "armed": self.state.armed,
                "mode": self.state.flight_mode,
                "healthy": self.state.is_healthy()
            }
        }


# ==================== SIMULATION MODE ====================

class MAVLinkSimulator:
    """
    Simulated MAVLink controller for testing without hardware
    """
    
    def __init__(self):
        self.state = VehicleState()
        self.state.latitude = 37.7749
        self.state.longitude = -122.4194
        self.state.altitude_rel = 0
        self.state.battery_remaining = 100
        self.state.gps_fix_type = 3
        self.state.gps_satellites = 12
        self.connected = True
        self.running = False
        
        self.target_lat = self.state.latitude
        self.target_lon = self.state.longitude
        self.target_alt = 0
        
    async def connect(self) -> bool:
        logger.info("Simulator connected")
        self.connected = True
        return True
    
    async def disconnect(self):
        self.running = False
        self.connected = False
    
    async def run(self):
        """Simulation loop"""
        self.running = True
        
        while self.running:
            # Simulate movement towards target
            if self.state.armed:
                # Move towards target
                dlat = (self.target_lat - self.state.latitude) * 0.01
                dlon = (self.target_lon - self.state.longitude) * 0.01
                dalt = (self.target_alt - self.state.altitude_rel) * 0.05
                
                self.state.latitude += dlat
                self.state.longitude += dlon
                self.state.altitude_rel += dalt
                
                # Simulate battery drain
                self.state.battery_remaining = max(0, self.state.battery_remaining - 0.001)
                
            self.state.last_heartbeat = time.time()
            self.state.last_position = time.time()
            
            await asyncio.sleep(0.1)
    
    async def arm(self, force: bool = False) -> bool:
        self.state.armed = True
        self.state.flight_mode = "GUIDED"
        return True
    
    async def disarm(self, force: bool = False) -> bool:
        self.state.armed = False
        return True
    
    async def set_mode(self, mode: str) -> bool:
        self.state.flight_mode = mode.upper()
        return True
    
    async def takeoff(self, altitude: float = 10.0) -> bool:
        self.target_alt = altitude
        return True
    
    async def land(self) -> bool:
        self.target_alt = 0
        self.state.flight_mode = "LAND"
        return True
    
    async def rtl(self) -> bool:
        self.target_lat = 37.7749
        self.target_lon = -122.4194
        self.target_alt = 0
        self.state.flight_mode = "RTL"
        return True
    
    async def goto(self, lat: float, lon: float, alt: float) -> bool:
        self.target_lat = lat
        self.target_lon = lon
        self.target_alt = alt
        return True
    
    def get_telemetry(self) -> Dict[str, Any]:
        return {
            "position": {
                "lat": self.state.latitude,
                "lon": self.state.longitude,
                "alt_rel": self.state.altitude_rel
            },
            "status": {
                "armed": self.state.armed,
                "mode": self.state.flight_mode,
                "battery": self.state.battery_remaining
            },
            "simulated": True
        }


def create_controller(connection_string: str = None, simulate: bool = False) -> MAVLinkController:
    """
    Factory function to create appropriate controller
    
    Args:
        connection_string: MAVLink connection string (None for auto-detect)
        simulate: Force simulation mode
    """
    if simulate or not MAVLINK_AVAILABLE:
        logger.info("Using simulated MAVLink controller")
        return MAVLinkSimulator()
    
    if connection_string is None:
        # Auto-detect
        import os
        if os.path.exists("/dev/ttyACM0"):
            connection_string = "/dev/ttyACM0"
        elif os.path.exists("/dev/ttyUSB0"):
            connection_string = "/dev/ttyUSB0"
        else:
            connection_string = "udp:127.0.0.1:14550"
    
    return MAVLinkController(connection_string)
