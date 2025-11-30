#!/usr/bin/env python3
"""
NeuroLinux CAN Flight Agent
Integrates NIS Protocol v4.0 CAN Bus for drone control

This agent bridges NeuroLinux with NIS Protocol's production-grade
CAN Bus implementation for real-time drone control.
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass

# NIS Protocol v4.0 CAN Bus imports
try:
    from nis_protocol.agents.robotics import (
        UnifiedRoboticsAgent,
        RobotType,
        ControlMode,
        FlightController,
        FlightMode,
        SafetyMonitor,
        SafetyLevel,
        StateEstimator,
        SensorFusion,
        MotorController,
        Watchdog
    )
    from nis_protocol.agents.robotics.can_bus_interface import (
        CANBusInterface,
        CANConfig,
        CANProtocol,
        CANInterface,
        CANBaudrate
    )
    from nis_protocol.agents.robotics.can_protocol import (
        CANProtocolManager,
        NISMessageID,
        MessagePriority
    )
    NIS_AVAILABLE = True
except ImportError:
    NIS_AVAILABLE = False
    logging.warning("NIS Protocol v4.0 not available - using simulation mode")

logger = logging.getLogger(__name__)


@dataclass
class CANFlightConfig:
    """CAN Flight Agent configuration"""
    # CAN Bus settings
    can_interface: str = "can0"
    can_baudrate: int = 1000000  # 1 Mbps
    can_protocol: str = "dronecan"  # dronecan, canopen, j1939, nis
    node_id: int = 100
    
    # Safety settings
    max_altitude: float = 120.0  # meters
    max_speed: float = 15.0  # m/s
    geofence_radius: float = 500.0  # meters
    battery_critical: float = 20.0  # percent
    
    # Control loop
    control_rate_hz: float = 400.0
    telemetry_rate_hz: float = 50.0


class CANFlightAgent:
    """
    NeuroLinux CAN Flight Agent
    
    Provides real-time drone control via CAN Bus using NIS Protocol v4.0's
    production-grade robotics system.
    
    Features:
    - DroneCAN/UAVCAN protocol support
    - 400Hz motor control loop
    - Extended Kalman Filter state estimation
    - Multi-sensor fusion (IMU, GPS, Baro, Mag)
    - Geofencing and safety monitoring
    - Watchdog and health monitoring
    """
    
    def __init__(self, config: CANFlightConfig = None):
        self.config = config or CANFlightConfig()
        self.logger = logging.getLogger(f"{__name__}.CANFlight")
        
        # NIS Protocol components
        self.can_interface: Optional[CANBusInterface] = None
        self.protocol_manager: Optional[CANProtocolManager] = None
        self.flight_controller: Optional[FlightController] = None
        self.safety_monitor: Optional[SafetyMonitor] = None
        self.state_estimator: Optional[StateEstimator] = None
        self.sensor_fusion: Optional[SensorFusion] = None
        self.motor_controller: Optional[MotorController] = None
        self.watchdog: Optional[Watchdog] = None
        
        # State
        self._running = False
        self._armed = False
        self._flight_mode = FlightMode.STABILIZE if NIS_AVAILABLE else None
        
    async def start(self) -> bool:
        """Initialize CAN Bus and all subsystems"""
        if not NIS_AVAILABLE:
            self.logger.warning("Running in simulation mode (NIS Protocol not available)")
            self._running = True
            return True
            
        try:
            # Initialize CAN Bus interface
            can_config = CANConfig(
                interface=CANInterface.SOCKETCAN,
                channel=self.config.can_interface,
                baudrate=self.config.can_baudrate,
                protocol=CANProtocol[self.config.can_protocol.upper()],
                node_id=self.config.node_id
            )
            
            self.can_interface = CANBusInterface(can_config)
            await self.can_interface.connect()
            
            # Initialize protocol manager
            self.protocol_manager = CANProtocolManager(
                node_id=self.config.node_id,
                protocol=self.config.can_protocol
            )
            
            # Initialize subsystems
            self.state_estimator = StateEstimator()
            self.sensor_fusion = SensorFusion()
            self.motor_controller = MotorController()
            self.safety_monitor = SafetyMonitor()
            self.watchdog = Watchdog()
            self.flight_controller = FlightController()
            
            # Register CAN message handlers
            self._register_handlers()
            
            # Start control loops
            self._running = True
            asyncio.create_task(self._control_loop())
            asyncio.create_task(self._telemetry_loop())
            asyncio.create_task(self._safety_loop())
            
            self.logger.info(f"CAN Flight Agent started on {self.config.can_interface}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start CAN Flight Agent: {e}")
            return False
            
    async def stop(self):
        """Stop agent and cleanup"""
        self._running = False
        
        if self._armed:
            await self.disarm()
            
        if self.can_interface:
            await self.can_interface.disconnect()
            
        self.logger.info("CAN Flight Agent stopped")
        
    def _register_handlers(self):
        """Register CAN message handlers"""
        if not self.protocol_manager:
            return
            
        # IMU data handler
        self.protocol_manager.register_handler(
            NISMessageID.IMU_RAW,
            self._handle_imu
        )
        
        # GPS data handler
        self.protocol_manager.register_handler(
            NISMessageID.GPS_POSITION,
            self._handle_gps
        )
        
        # ESC status handler
        self.protocol_manager.register_handler(
            NISMessageID.ESC_STATUS,
            self._handle_esc_status
        )
        
        # Safety status handler
        self.protocol_manager.register_handler(
            NISMessageID.SAFETY_STATUS,
            self._handle_safety
        )
        
    def _handle_imu(self, msg: Dict[str, Any]):
        """Handle IMU data from CAN"""
        if self.sensor_fusion:
            self.sensor_fusion.update_imu(
                accel=(msg['accel_x'], msg['accel_y'], msg['accel_z']),
                gyro=(0, 0, msg['gyro_z'])  # Simplified
            )
            
    def _handle_gps(self, msg: Dict[str, Any]):
        """Handle GPS data from CAN"""
        if self.sensor_fusion:
            self.sensor_fusion.update_gps(
                lat=msg['latitude'],
                lon=msg['longitude'],
                alt=0  # From separate message
            )
            
    def _handle_esc_status(self, msg: Dict[str, Any]):
        """Handle ESC telemetry from CAN"""
        if self.motor_controller:
            self.motor_controller.update_esc_status(
                index=msg['esc_index'],
                voltage=msg['voltage'],
                current=msg['current'],
                temperature=msg['temperature'],
                rpm=msg['rpm']
            )
            
    def _handle_safety(self, msg: Dict[str, Any]):
        """Handle safety status from CAN"""
        if self.safety_monitor:
            self.safety_monitor.update_status(
                armed=msg['armed'],
                failsafe=msg['failsafe_active'],
                battery_pct=msg['battery_pct']
            )
            
    async def _control_loop(self):
        """Main control loop at 400Hz"""
        dt = 1.0 / self.config.control_rate_hz
        
        while self._running:
            try:
                if self._armed and self.motor_controller:
                    # Get state estimate
                    state = self.state_estimator.get_state() if self.state_estimator else None
                    
                    # Compute motor commands
                    motor_cmds = self.motor_controller.compute_outputs(state)
                    
                    # Send via CAN
                    if self.protocol_manager:
                        arb_id, data = self.protocol_manager.encode_message(
                            NISMessageID.MOTOR_COMMAND,
                            motor1=motor_cmds[0],
                            motor2=motor_cmds[1],
                            motor3=motor_cmds[2],
                            motor4=motor_cmds[3]
                        )
                        await self.can_interface.send(arb_id, data)
                        
            except Exception as e:
                self.logger.error(f"Control loop error: {e}")
                
            await asyncio.sleep(dt)
            
    async def _telemetry_loop(self):
        """Telemetry publishing loop at 50Hz"""
        dt = 1.0 / self.config.telemetry_rate_hz
        
        while self._running:
            try:
                # Send heartbeat
                if self.protocol_manager and self.can_interface:
                    arb_id, data = self.protocol_manager.encode_message(
                        NISMessageID.HEARTBEAT,
                        uptime_sec=int(asyncio.get_event_loop().time()),
                        health=0,  # OK
                        mode=self._flight_mode.value if self._flight_mode else 0,
                        vendor_status=0
                    )
                    await self.can_interface.send(arb_id, data)
                    
            except Exception as e:
                self.logger.error(f"Telemetry loop error: {e}")
                
            await asyncio.sleep(dt)
            
    async def _safety_loop(self):
        """Safety monitoring loop at 10Hz"""
        while self._running:
            try:
                if self.safety_monitor:
                    status = self.safety_monitor.check()
                    
                    if status.level == SafetyLevel.CRITICAL:
                        self.logger.critical(f"Safety critical: {status.message}")
                        await self.emergency_stop()
                    elif status.level == SafetyLevel.WARNING:
                        self.logger.warning(f"Safety warning: {status.message}")
                        
            except Exception as e:
                self.logger.error(f"Safety loop error: {e}")
                
            await asyncio.sleep(0.1)
            
    # ==================== Flight Commands ====================
    
    async def arm(self) -> bool:
        """Arm the drone"""
        if not self._running:
            return False
            
        # Safety checks
        if self.safety_monitor:
            if not self.safety_monitor.pre_arm_check():
                self.logger.error("Pre-arm check failed")
                return False
                
        # Send arm command via CAN
        if self.protocol_manager and self.can_interface:
            arb_id, data = self.protocol_manager.encode_message(
                NISMessageID.ARM_COMMAND,
                armed=1,
                flags=0
            )
            await self.can_interface.send(arb_id, data)
            
        self._armed = True
        self.logger.info("Drone armed")
        return True
        
    async def disarm(self) -> bool:
        """Disarm the drone"""
        if self.protocol_manager and self.can_interface:
            arb_id, data = self.protocol_manager.encode_message(
                NISMessageID.ARM_COMMAND,
                armed=0,
                flags=0
            )
            await self.can_interface.send(arb_id, data)
            
        self._armed = False
        self.logger.info("Drone disarmed")
        return True
        
    async def emergency_stop(self):
        """Emergency stop - immediate motor cutoff"""
        self.logger.critical("EMERGENCY STOP")
        
        if self.protocol_manager and self.can_interface:
            arb_id, data = self.protocol_manager.encode_message(
                NISMessageID.EMERGENCY_STOP,
                stop_type=2,  # Kill
                reason=1  # Safety triggered
            )
            await self.can_interface.send(arb_id, data)
            
        self._armed = False
        
    async def set_attitude(self, roll: float, pitch: float, yaw_rate: float, thrust: float):
        """Set attitude setpoint"""
        if not self._armed:
            return
            
        if self.protocol_manager and self.can_interface:
            arb_id, data = self.protocol_manager.encode_message(
                NISMessageID.ATTITUDE_COMMAND,
                roll=roll,
                pitch=pitch,
                yaw_rate=yaw_rate,
                thrust=thrust
            )
            await self.can_interface.send(arb_id, data)
            
    def get_status(self) -> Dict[str, Any]:
        """Get current status"""
        return {
            "running": self._running,
            "armed": self._armed,
            "flight_mode": self._flight_mode.name if self._flight_mode else "UNKNOWN",
            "can_interface": self.config.can_interface,
            "protocol": self.config.can_protocol,
            "node_id": self.config.node_id,
            "nis_available": NIS_AVAILABLE
        }


# ==================== Standalone Testing ====================

async def main():
    """Test CAN Flight Agent"""
    config = CANFlightConfig(
        can_interface="vcan0",  # Virtual CAN for testing
        can_protocol="nis"
    )
    
    agent = CANFlightAgent(config)
    
    if await agent.start():
        print(f"Status: {agent.get_status()}")
        
        # Wait for a bit
        await asyncio.sleep(5)
        
        await agent.stop()
    else:
        print("Failed to start agent")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
