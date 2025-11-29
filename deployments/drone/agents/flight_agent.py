#!/usr/bin/env python3
"""
NeuroLinux Flight Agent
MAVLink interface for drone control via NIS Protocol
"""

import asyncio
from typing import Optional, Tuple
from dataclasses import dataclass
from enum import Enum

# NIS Protocol imports
try:
    from nis_protocol import Agent, AgentType, Message
    from nis_protocol.agents import EmbodimentAgent
except ImportError:
    # Fallback for standalone testing
    class AgentType:
        EMBODIMENT = "embodiment"
    class Agent:
        pass
    class EmbodimentAgent:
        pass

# MAVLink imports
try:
    from pymavlink import mavutil
    MAVLINK_AVAILABLE = True
except ImportError:
    MAVLINK_AVAILABLE = False
    print("Warning: pymavlink not installed. Install with: pip install pymavlink")


class FlightMode(Enum):
    """PX4/ArduPilot flight modes"""
    MANUAL = "MANUAL"
    STABILIZE = "STABILIZE"
    LOITER = "LOITER"
    AUTO = "AUTO"
    GUIDED = "GUIDED"
    RTL = "RTL"
    LAND = "LAND"


@dataclass
class DroneState:
    """Current drone state"""
    armed: bool = False
    mode: str = "UNKNOWN"
    latitude: float = 0.0
    longitude: float = 0.0
    altitude: float = 0.0
    heading: float = 0.0
    groundspeed: float = 0.0
    airspeed: float = 0.0
    battery_voltage: float = 0.0
    battery_percent: int = 0
    gps_satellites: int = 0
    gps_fix: int = 0


class FlightAgent(EmbodimentAgent if MAVLINK_AVAILABLE else Agent):
    """
    NIS Protocol agent for drone flight control.
    
    Provides high-level flight commands that interface with
    PX4/ArduPilot via MAVLink protocol.
    """
    
    name = "flight_agent"
    agent_type = AgentType.EMBODIMENT
    description = "MAVLink flight controller interface"
    
    def __init__(
        self,
        port: str = "/dev/ttyAMA0",
        baud: int = 921600,
        system_id: int = 1,
        component_id: int = 1
    ):
        self.port = port
        self.baud = baud
        self.system_id = system_id
        self.component_id = component_id
        
        self.connection: Optional[mavutil.mavlink_connection] = None
        self.state = DroneState()
        self._running = False
        self._state_task: Optional[asyncio.Task] = None
        
    async def connect(self) -> bool:
        """Establish MAVLink connection to flight controller"""
        if not MAVLINK_AVAILABLE:
            print("Error: pymavlink not available")
            return False
            
        try:
            self.connection = mavutil.mavlink_connection(
                self.port,
                baud=self.baud,
                source_system=self.system_id,
                source_component=self.component_id
            )
            
            # Wait for heartbeat
            print(f"Waiting for heartbeat on {self.port}...")
            self.connection.wait_heartbeat(timeout=10)
            print(f"Connected to system {self.connection.target_system}")
            
            # Start state update loop
            self._running = True
            self._state_task = asyncio.create_task(self._update_state_loop())
            
            return True
            
        except Exception as e:
            print(f"Connection failed: {e}")
            return False
    
    async def disconnect(self):
        """Close MAVLink connection"""
        self._running = False
        if self._state_task:
            self._state_task.cancel()
        if self.connection:
            self.connection.close()
            
    async def _update_state_loop(self):
        """Continuously update drone state from MAVLink messages"""
        while self._running:
            try:
                msg = self.connection.recv_match(blocking=False)
                if msg:
                    self._process_message(msg)
                await asyncio.sleep(0.01)  # 100Hz update rate
            except Exception as e:
                print(f"State update error: {e}")
                await asyncio.sleep(0.1)
                
    def _process_message(self, msg):
        """Process incoming MAVLink message"""
        msg_type = msg.get_type()
        
        if msg_type == "HEARTBEAT":
            self.state.armed = msg.base_mode & mavutil.mavlink.MAV_MODE_FLAG_SAFETY_ARMED
            self.state.mode = mavutil.mode_string_v10(msg)
            
        elif msg_type == "GLOBAL_POSITION_INT":
            self.state.latitude = msg.lat / 1e7
            self.state.longitude = msg.lon / 1e7
            self.state.altitude = msg.relative_alt / 1000.0
            self.state.heading = msg.hdg / 100.0
            
        elif msg_type == "VFR_HUD":
            self.state.groundspeed = msg.groundspeed
            self.state.airspeed = msg.airspeed
            
        elif msg_type == "SYS_STATUS":
            self.state.battery_voltage = msg.voltage_battery / 1000.0
            self.state.battery_percent = msg.battery_remaining
            
        elif msg_type == "GPS_RAW_INT":
            self.state.gps_satellites = msg.satellites_visible
            self.state.gps_fix = msg.fix_type
    
    # ==================== Flight Commands ====================
    
    async def arm(self) -> bool:
        """Arm the drone motors"""
        if not self.connection:
            return False
            
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0,  # confirmation
            1,  # arm
            0, 0, 0, 0, 0, 0
        )
        
        # Wait for arm confirmation
        for _ in range(50):  # 5 second timeout
            if self.state.armed:
                print("Armed successfully")
                return True
            await asyncio.sleep(0.1)
            
        print("Arm failed")
        return False
    
    async def disarm(self) -> bool:
        """Disarm the drone motors"""
        if not self.connection:
            return False
            
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_COMPONENT_ARM_DISARM,
            0,
            0,  # disarm
            0, 0, 0, 0, 0, 0
        )
        
        for _ in range(50):
            if not self.state.armed:
                print("Disarmed successfully")
                return True
            await asyncio.sleep(0.1)
            
        print("Disarm failed")
        return False
    
    async def takeoff(self, altitude: float = 10.0) -> bool:
        """
        Take off to specified altitude.
        
        Args:
            altitude: Target altitude in meters (default 10m)
        """
        if not self.connection:
            return False
            
        # Set GUIDED mode first
        await self.set_mode(FlightMode.GUIDED)
        
        # Arm if not armed
        if not self.state.armed:
            if not await self.arm():
                return False
        
        # Send takeoff command
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_NAV_TAKEOFF,
            0,
            0, 0, 0, 0, 0, 0,
            altitude
        )
        
        print(f"Taking off to {altitude}m...")
        
        # Wait for altitude
        for _ in range(300):  # 30 second timeout
            if self.state.altitude >= altitude * 0.95:
                print(f"Reached {self.state.altitude:.1f}m")
                return True
            await asyncio.sleep(0.1)
            
        print(f"Takeoff timeout at {self.state.altitude:.1f}m")
        return False
    
    async def land(self) -> bool:
        """Land the drone at current position"""
        if not self.connection:
            return False
            
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_NAV_LAND,
            0,
            0, 0, 0, 0, 0, 0, 0
        )
        
        print("Landing...")
        
        # Wait for landing
        for _ in range(600):  # 60 second timeout
            if self.state.altitude < 0.5 and not self.state.armed:
                print("Landed successfully")
                return True
            await asyncio.sleep(0.1)
            
        return False
    
    async def goto(
        self,
        latitude: float,
        longitude: float,
        altitude: float,
        groundspeed: float = 5.0
    ) -> bool:
        """
        Navigate to GPS coordinates.
        
        Args:
            latitude: Target latitude in degrees
            longitude: Target longitude in degrees
            altitude: Target altitude in meters (relative)
            groundspeed: Travel speed in m/s
        """
        if not self.connection:
            return False
            
        # Set speed
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_CHANGE_SPEED,
            0,
            0,  # speed type (0=airspeed, 1=groundspeed)
            groundspeed,
            -1,  # throttle (-1 = no change)
            0, 0, 0, 0
        )
        
        # Send position target
        self.connection.mav.set_position_target_global_int_send(
            0,  # time_boot_ms
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
            0b0000111111111000,  # type_mask (position only)
            int(latitude * 1e7),
            int(longitude * 1e7),
            altitude,
            0, 0, 0,  # velocity
            0, 0, 0,  # acceleration
            0, 0  # yaw, yaw_rate
        )
        
        print(f"Navigating to ({latitude:.6f}, {longitude:.6f}, {altitude}m)")
        
        # Wait for arrival (within 2m)
        for _ in range(600):  # 60 second timeout
            dist = self._haversine_distance(
                self.state.latitude, self.state.longitude,
                latitude, longitude
            )
            if dist < 2.0 and abs(self.state.altitude - altitude) < 1.0:
                print("Arrived at waypoint")
                return True
            await asyncio.sleep(0.1)
            
        print("Navigation timeout")
        return False
    
    async def return_to_home(self) -> bool:
        """Return to launch position and land"""
        return await self.set_mode(FlightMode.RTL)
    
    async def set_mode(self, mode: FlightMode) -> bool:
        """Set flight mode"""
        if not self.connection:
            return False
            
        mode_id = self.connection.mode_mapping().get(mode.value)
        if mode_id is None:
            print(f"Unknown mode: {mode.value}")
            return False
            
        self.connection.mav.set_mode_send(
            self.connection.target_system,
            mavutil.mavlink.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED,
            mode_id
        )
        
        for _ in range(50):
            if self.state.mode == mode.value:
                print(f"Mode set to {mode.value}")
                return True
            await asyncio.sleep(0.1)
            
        print(f"Failed to set mode {mode.value}")
        return False
    
    async def emergency_stop(self):
        """Emergency motor kill - USE WITH CAUTION"""
        if not self.connection:
            return
            
        print("!!! EMERGENCY STOP !!!")
        
        self.connection.mav.command_long_send(
            self.connection.target_system,
            self.connection.target_component,
            mavutil.mavlink.MAV_CMD_DO_FLIGHTTERMINATION,
            0,
            1,  # terminate
            0, 0, 0, 0, 0, 0
        )
    
    # ==================== Utility Methods ====================
    
    def _haversine_distance(
        self,
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> float:
        """Calculate distance between two GPS points in meters"""
        from math import radians, sin, cos, sqrt, atan2
        
        R = 6371000  # Earth radius in meters
        
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
        c = 2 * atan2(sqrt(a), sqrt(1-a))
        
        return R * c
    
    def get_state(self) -> DroneState:
        """Get current drone state"""
        return self.state
    
    def is_connected(self) -> bool:
        """Check if connected to flight controller"""
        return self.connection is not None and self._running


# ==================== Standalone Testing ====================

async def main():
    """Test flight agent"""
    agent = FlightAgent(port="/dev/ttyAMA0")
    
    if await agent.connect():
        print(f"State: {agent.get_state()}")
        
        # Simple test sequence (uncomment to run)
        # await agent.arm()
        # await agent.takeoff(5)
        # await asyncio.sleep(5)
        # await agent.land()
        
        await agent.disconnect()
    else:
        print("Failed to connect")


if __name__ == "__main__":
    asyncio.run(main())
