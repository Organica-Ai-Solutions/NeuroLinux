#!/usr/bin/env python3
"""
NeuroLinux CAN Flight Agent
Integrates NIS Protocol v4.0 CAN Bus for drone control

This agent bridges NeuroLinux with NIS Protocol's production-grade
CAN Bus implementation for real-time drone control.
"""

import asyncio
import logging
import time
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field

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
class PIDGains:
    """PID controller gains"""
    kp: float = 1.0   # Proportional gain
    ki: float = 0.0   # Integral gain
    kd: float = 0.0   # Derivative gain
    
    # Anti-windup limits
    integral_max: float = 100.0
    integral_min: float = -100.0
    
    # Output limits
    output_max: float = 1.0
    output_min: float = -1.0


class PIDController:
    """
    PID Controller Implementation
    
    u(t) = Kp*e(t) + Ki*∫e(t)dt + Kd*de/dt
    
    Where:
    - u(t) = control output
    - e(t) = error (setpoint - measurement)
    - Kp = proportional gain
    - Ki = integral gain  
    - Kd = derivative gain
    """
    
    def __init__(self, gains: PIDGains = None, name: str = "PID"):
        self.gains = gains or PIDGains()
        self.name = name
        
        # State variables
        self._integral: float = 0.0
        self._prev_error: float = 0.0
        self._prev_time: float = 0.0
        self._first_run: bool = True
        
        # Derivative filter (low-pass to reduce noise)
        self._derivative_filter: float = 0.0
        self._derivative_alpha: float = 0.1  # Filter coefficient
        
        # Debug/telemetry
        self._last_p: float = 0.0
        self._last_i: float = 0.0
        self._last_d: float = 0.0
        self._last_output: float = 0.0
        
    def compute(self, setpoint: float, measurement: float, dt: float = None) -> float:
        """
        Compute PID output
        
        Args:
            setpoint: Desired value
            measurement: Current measured value
            dt: Time delta in seconds (auto-calculated if None)
            
        Returns:
            Control output u(t)
        """
        current_time = time.time()
        
        # Calculate dt if not provided
        if dt is None:
            if self._first_run:
                dt = 0.0025  # Default 400Hz
                self._first_run = False
            else:
                dt = current_time - self._prev_time
        
        self._prev_time = current_time
        
        # Prevent division by zero
        if dt <= 0:
            dt = 0.0025
            
        # Calculate error: e(t) = setpoint - measurement
        error = setpoint - measurement
        
        # ========== Proportional Term ==========
        # P = Kp * e(t)
        p_term = self.gains.kp * error
        
        # ========== Integral Term ==========
        # I = Ki * ∫e(t)dt
        self._integral += error * dt
        
        # Anti-windup: clamp integral
        self._integral = max(
            self.gains.integral_min,
            min(self.gains.integral_max, self._integral)
        )
        
        i_term = self.gains.ki * self._integral
        
        # ========== Derivative Term ==========
        # D = Kd * de/dt
        if self._first_run:
            derivative = 0.0
        else:
            derivative = (error - self._prev_error) / dt
            
        # Low-pass filter on derivative to reduce noise
        self._derivative_filter = (
            self._derivative_alpha * derivative + 
            (1 - self._derivative_alpha) * self._derivative_filter
        )
        
        d_term = self.gains.kd * self._derivative_filter
        
        # Store for next iteration
        self._prev_error = error
        
        # ========== Compute Output ==========
        # u(t) = P + I + D
        output = p_term + i_term + d_term
        
        # Clamp output
        output = max(
            self.gains.output_min,
            min(self.gains.output_max, output)
        )
        
        # Store for telemetry
        self._last_p = p_term
        self._last_i = i_term
        self._last_d = d_term
        self._last_output = output
        
        return output
    
    def reset(self):
        """Reset controller state"""
        self._integral = 0.0
        self._prev_error = 0.0
        self._derivative_filter = 0.0
        self._first_run = True
        
    def get_terms(self) -> Dict[str, float]:
        """Get individual PID terms for debugging"""
        return {
            "p": self._last_p,
            "i": self._last_i,
            "d": self._last_d,
            "output": self._last_output,
            "integral": self._integral
        }
        
    def set_gains(self, kp: float = None, ki: float = None, kd: float = None):
        """Update gains at runtime"""
        if kp is not None:
            self.gains.kp = kp
        if ki is not None:
            self.gains.ki = ki
        if kd is not None:
            self.gains.kd = kd


@dataclass
class AttitudeController:
    """
    Cascaded PID attitude controller for quadcopter
    
    Outer loop: Angle control (roll, pitch, yaw)
    Inner loop: Rate control (angular velocities)
    """
    
    # Outer loop (angle) PID gains
    roll_angle: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=4.5, ki=0.0, kd=0.0, output_max=250, output_min=-250), "roll_angle"
    ))
    pitch_angle: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=4.5, ki=0.0, kd=0.0, output_max=250, output_min=-250), "pitch_angle"
    ))
    yaw_angle: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=4.0, ki=0.0, kd=0.0, output_max=250, output_min=-250), "yaw_angle"
    ))
    
    # Inner loop (rate) PID gains
    roll_rate: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=0.7, ki=0.1, kd=0.004, integral_max=50, output_max=500, output_min=-500), "roll_rate"
    ))
    pitch_rate: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=0.7, ki=0.1, kd=0.004, integral_max=50, output_max=500, output_min=-500), "pitch_rate"
    ))
    yaw_rate: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=1.0, ki=0.2, kd=0.0, integral_max=50, output_max=500, output_min=-500), "yaw_rate"
    ))
    
    def compute(
        self,
        setpoint_roll: float,
        setpoint_pitch: float, 
        setpoint_yaw_rate: float,
        current_roll: float,
        current_pitch: float,
        current_yaw: float,
        gyro_x: float,
        gyro_y: float,
        gyro_z: float,
        dt: float
    ) -> Tuple[float, float, float]:
        """
        Compute attitude control outputs
        
        Returns: (roll_output, pitch_output, yaw_output)
        """
        # Outer loop: angle -> rate setpoint
        roll_rate_sp = self.roll_angle.compute(setpoint_roll, current_roll, dt)
        pitch_rate_sp = self.pitch_angle.compute(setpoint_pitch, current_pitch, dt)
        
        # Inner loop: rate -> motor mixing input
        roll_out = self.roll_rate.compute(roll_rate_sp, gyro_x, dt)
        pitch_out = self.pitch_rate.compute(pitch_rate_sp, gyro_y, dt)
        yaw_out = self.yaw_rate.compute(setpoint_yaw_rate, gyro_z, dt)
        
        return roll_out, pitch_out, yaw_out
    
    def reset_all(self):
        """Reset all controllers"""
        self.roll_angle.reset()
        self.pitch_angle.reset()
        self.yaw_angle.reset()
        self.roll_rate.reset()
        self.pitch_rate.reset()
        self.yaw_rate.reset()


@dataclass
class AltitudeController:
    """PID altitude/vertical velocity controller"""
    
    altitude: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=1.5, ki=0.3, kd=0.5, integral_max=100, output_max=2.0, output_min=-2.0), "altitude"
    ))
    vertical_velocity: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=0.5, ki=0.1, kd=0.02, integral_max=50, output_max=1.0, output_min=0.0), "vz"
    ))
    
    def compute(
        self,
        setpoint_alt: float,
        current_alt: float,
        current_vz: float,
        dt: float
    ) -> float:
        """
        Compute throttle output for altitude hold
        
        Returns: throttle (0.0 to 1.0)
        """
        # Outer loop: altitude -> vertical velocity setpoint
        vz_setpoint = self.altitude.compute(setpoint_alt, current_alt, dt)
        
        # Inner loop: vertical velocity -> throttle
        # Add hover throttle offset (~0.5 for typical quad)
        hover_throttle = 0.5
        throttle = hover_throttle + self.vertical_velocity.compute(vz_setpoint, current_vz, dt)
        
        # Clamp throttle
        return max(0.0, min(1.0, throttle))
    
    def reset_all(self):
        self.altitude.reset()
        self.vertical_velocity.reset()


@dataclass
class PositionController:
    """PID position controller (GPS-based)"""
    
    pos_x: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=1.0, ki=0.05, kd=0.3, integral_max=10, output_max=15, output_min=-15), "pos_x"
    ))
    pos_y: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=1.0, ki=0.05, kd=0.3, integral_max=10, output_max=15, output_min=-15), "pos_y"
    ))
    vel_x: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=0.5, ki=0.02, kd=0.1, integral_max=5, output_max=30, output_min=-30), "vel_x"
    ))
    vel_y: PIDController = field(default_factory=lambda: PIDController(
        PIDGains(kp=0.5, ki=0.02, kd=0.1, integral_max=5, output_max=30, output_min=-30), "vel_y"
    ))
    
    def compute(
        self,
        setpoint_x: float,
        setpoint_y: float,
        current_x: float,
        current_y: float,
        current_vx: float,
        current_vy: float,
        current_yaw: float,
        dt: float
    ) -> Tuple[float, float]:
        """
        Compute desired roll/pitch angles for position hold
        
        Returns: (roll_setpoint, pitch_setpoint) in degrees
        """
        import math
        
        # Outer loop: position -> velocity setpoint
        vx_sp = self.pos_x.compute(setpoint_x, current_x, dt)
        vy_sp = self.pos_y.compute(setpoint_y, current_y, dt)
        
        # Inner loop: velocity -> acceleration (desired tilt)
        ax = self.vel_x.compute(vx_sp, current_vx, dt)
        ay = self.vel_y.compute(vy_sp, current_vy, dt)
        
        # Convert to body frame (rotate by yaw)
        cos_yaw = math.cos(math.radians(current_yaw))
        sin_yaw = math.sin(math.radians(current_yaw))
        
        ax_body = ax * cos_yaw + ay * sin_yaw
        ay_body = -ax * sin_yaw + ay * cos_yaw
        
        # Convert acceleration to tilt angle (simplified)
        # pitch = atan(ax/g), roll = atan(ay/g)
        g = 9.81
        pitch_sp = math.degrees(math.atan2(ax_body, g))
        roll_sp = math.degrees(math.atan2(-ay_body, g))
        
        # Limit tilt angles
        max_tilt = 30.0  # degrees
        pitch_sp = max(-max_tilt, min(max_tilt, pitch_sp))
        roll_sp = max(-max_tilt, min(max_tilt, roll_sp))
        
        return roll_sp, pitch_sp
    
    def reset_all(self):
        self.pos_x.reset()
        self.pos_y.reset()
        self.vel_x.reset()
        self.vel_y.reset()


def mix_motors_quadx(roll: float, pitch: float, yaw: float, throttle: float) -> List[float]:
    """
    Motor mixing for X-configuration quadcopter
    
    Motor layout (top view):
        1 (CW)     2 (CCW)
           \     /
            \   /
             \ /
              X
             / \
            /   \
           /     \
        4 (CCW)   3 (CW)
    
    Returns: [motor1, motor2, motor3, motor4] (0.0 to 1.0)
    """
    # Normalize inputs
    throttle = max(0.0, min(1.0, throttle))
    
    # Motor mixing matrix for X-quad
    # Each motor: throttle + roll_contrib + pitch_contrib + yaw_contrib
    motor1 = throttle - roll + pitch + yaw  # Front-right (CW)
    motor2 = throttle + roll + pitch - yaw  # Front-left (CCW)
    motor3 = throttle + roll - pitch + yaw  # Rear-left (CW)
    motor4 = throttle - roll - pitch - yaw  # Rear-right (CCW)
    
    # Normalize to 0-1 range
    motors = [motor1, motor2, motor3, motor4]
    
    # Scale if any motor exceeds limits
    max_motor = max(motors)
    min_motor = min(motors)
    
    if max_motor > 1.0:
        # Scale down all motors
        scale = 1.0 / max_motor
        motors = [m * scale for m in motors]
    
    if min_motor < 0.0:
        # Shift up all motors
        motors = [m - min_motor for m in motors]
        # Re-scale if needed
        max_motor = max(motors)
        if max_motor > 1.0:
            scale = 1.0 / max_motor
            motors = [m * scale for m in motors]
    
    return [max(0.0, min(1.0, m)) for m in motors]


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
    
    # PID tuning presets
    pid_preset: str = "default"  # default, aggressive, smooth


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
        
        # PID Controllers - u(t) = Kp*e(t) + Ki*∫e(t)dt + Kd*de/dt
        self.attitude_controller = AttitudeController()
        self.altitude_controller = AltitudeController()
        self.position_controller = PositionController()
        
        # Setpoints
        self._setpoint_roll: float = 0.0      # degrees
        self._setpoint_pitch: float = 0.0     # degrees
        self._setpoint_yaw_rate: float = 0.0  # deg/s
        self._setpoint_throttle: float = 0.0  # 0-1
        self._setpoint_altitude: float = 0.0  # meters
        self._setpoint_pos_x: float = 0.0     # meters (NED)
        self._setpoint_pos_y: float = 0.0     # meters (NED)
        
        # Current state (from sensors)
        self._current_roll: float = 0.0
        self._current_pitch: float = 0.0
        self._current_yaw: float = 0.0
        self._current_altitude: float = 0.0
        self._current_vz: float = 0.0
        self._gyro_x: float = 0.0
        self._gyro_y: float = 0.0
        self._gyro_z: float = 0.0
        self._pos_x: float = 0.0
        self._pos_y: float = 0.0
        self._vel_x: float = 0.0
        self._vel_y: float = 0.0
        
        # State
        self._running = False
        self._armed = False
        self._flight_mode = FlightMode.STABILIZE if NIS_AVAILABLE else None
        self._last_control_time: float = 0.0
        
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
        """Handle IMU data from CAN - updates state for PID controllers"""
        # Update gyro rates for inner loop
        self._gyro_x = msg.get('gyro_x', 0.0)
        self._gyro_y = msg.get('gyro_y', 0.0)
        self._gyro_z = msg.get('gyro_z', 0.0)
        
        # Update attitude from sensor fusion or direct
        self._current_roll = msg.get('roll', self._current_roll)
        self._current_pitch = msg.get('pitch', self._current_pitch)
        self._current_yaw = msg.get('yaw', self._current_yaw)
        
        if self.sensor_fusion:
            self.sensor_fusion.update_imu(
                accel=(msg.get('accel_x', 0), msg.get('accel_y', 0), msg.get('accel_z', 0)),
                gyro=(self._gyro_x, self._gyro_y, self._gyro_z)
            )
            
    def _handle_gps(self, msg: Dict[str, Any]):
        """Handle GPS data from CAN - updates position for PID controllers"""
        # Update position state
        self._pos_x = msg.get('pos_x', self._pos_x)
        self._pos_y = msg.get('pos_y', self._pos_y)
        self._vel_x = msg.get('vel_x', self._vel_x)
        self._vel_y = msg.get('vel_y', self._vel_y)
        
        if self.sensor_fusion:
            self.sensor_fusion.update_gps(
                lat=msg.get('latitude', 0),
                lon=msg.get('longitude', 0),
                alt=msg.get('altitude', 0)
            )
    
    def _handle_baro(self, msg: Dict[str, Any]):
        """Handle barometer data from CAN - updates altitude for PID controllers"""
        self._current_altitude = msg.get('altitude', self._current_altitude)
        self._current_vz = msg.get('vertical_speed', self._current_vz)
            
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
        """
        Main control loop at 400Hz
        
        Implements cascaded PID control:
        u(t) = Kp*e(t) + Ki*∫e(t)dt + Kd*de/dt
        
        Control hierarchy:
        1. Position controller -> roll/pitch setpoints
        2. Altitude controller -> throttle
        3. Attitude controller -> motor mixing inputs
        4. Motor mixer -> individual motor commands
        """
        dt = 1.0 / self.config.control_rate_hz
        self._last_control_time = time.time()
        
        while self._running:
            try:
                current_time = time.time()
                actual_dt = current_time - self._last_control_time
                self._last_control_time = current_time
                
                # Use actual dt but clamp to reasonable range
                actual_dt = max(0.001, min(0.01, actual_dt))
                
                if self._armed:
                    # ========== Position Control (if in position hold mode) ==========
                    # Outer loop: position -> attitude setpoints
                    if self._flight_mode and hasattr(self._flight_mode, 'name') and 'POSITION' in str(self._flight_mode.name):
                        roll_sp, pitch_sp = self.position_controller.compute(
                            setpoint_x=self._setpoint_pos_x,
                            setpoint_y=self._setpoint_pos_y,
                            current_x=self._pos_x,
                            current_y=self._pos_y,
                            current_vx=self._vel_x,
                            current_vy=self._vel_y,
                            current_yaw=self._current_yaw,
                            dt=actual_dt
                        )
                        self._setpoint_roll = roll_sp
                        self._setpoint_pitch = pitch_sp
                    
                    # ========== Altitude Control ==========
                    # Compute throttle from altitude error
                    if self._flight_mode and hasattr(self._flight_mode, 'name') and 'ALT' in str(self._flight_mode.name):
                        throttle = self.altitude_controller.compute(
                            setpoint_alt=self._setpoint_altitude,
                            current_alt=self._current_altitude,
                            current_vz=self._current_vz,
                            dt=actual_dt
                        )
                    else:
                        throttle = self._setpoint_throttle
                    
                    # ========== Attitude Control ==========
                    # Cascaded PID: angle -> rate -> motor output
                    roll_out, pitch_out, yaw_out = self.attitude_controller.compute(
                        setpoint_roll=self._setpoint_roll,
                        setpoint_pitch=self._setpoint_pitch,
                        setpoint_yaw_rate=self._setpoint_yaw_rate,
                        current_roll=self._current_roll,
                        current_pitch=self._current_pitch,
                        current_yaw=self._current_yaw,
                        gyro_x=self._gyro_x,
                        gyro_y=self._gyro_y,
                        gyro_z=self._gyro_z,
                        dt=actual_dt
                    )
                    
                    # ========== Motor Mixing ==========
                    # Convert attitude outputs to motor commands
                    # Normalize PID outputs to mixing range
                    roll_mix = roll_out / 500.0   # Scale from ±500 to ±1
                    pitch_mix = pitch_out / 500.0
                    yaw_mix = yaw_out / 500.0
                    
                    motor_cmds = mix_motors_quadx(
                        roll=roll_mix,
                        pitch=pitch_mix,
                        yaw=yaw_mix,
                        throttle=throttle
                    )
                    
                    # ========== Send Motor Commands via CAN ==========
                    if self.protocol_manager and self.can_interface:
                        arb_id, data = self.protocol_manager.encode_message(
                            NISMessageID.MOTOR_COMMAND,
                            motor1=int(motor_cmds[0] * 2000),  # Scale to 0-2000 for ESC
                            motor2=int(motor_cmds[1] * 2000),
                            motor3=int(motor_cmds[2] * 2000),
                            motor4=int(motor_cmds[3] * 2000)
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
    
    # ==================== Control Input Methods ====================
    
    def set_rc_input(self, roll: float, pitch: float, yaw_rate: float, throttle: float):
        """
        Set RC-style control inputs (for manual/stabilize mode)
        
        Args:
            roll: Roll angle setpoint in degrees (-30 to +30)
            pitch: Pitch angle setpoint in degrees (-30 to +30)
            yaw_rate: Yaw rate setpoint in deg/s (-180 to +180)
            throttle: Throttle 0.0 to 1.0
        """
        self._setpoint_roll = max(-30, min(30, roll))
        self._setpoint_pitch = max(-30, min(30, pitch))
        self._setpoint_yaw_rate = max(-180, min(180, yaw_rate))
        self._setpoint_throttle = max(0.0, min(1.0, throttle))
    
    def set_altitude_hold(self, altitude: float):
        """Set altitude hold setpoint in meters"""
        self._setpoint_altitude = max(0, min(self.config.max_altitude, altitude))
    
    def set_position_hold(self, x: float, y: float):
        """Set position hold setpoint in meters (NED frame)"""
        self._setpoint_pos_x = x
        self._setpoint_pos_y = y
    
    def reset_controllers(self):
        """Reset all PID controllers (call on arm/disarm)"""
        self.attitude_controller.reset_all()
        self.altitude_controller.reset_all()
        self.position_controller.reset_all()
        self.logger.info("PID controllers reset")
    
    def get_pid_telemetry(self) -> Dict[str, Any]:
        """Get PID controller telemetry for tuning/debugging"""
        return {
            "attitude": {
                "roll_angle": self.attitude_controller.roll_angle.get_terms(),
                "pitch_angle": self.attitude_controller.pitch_angle.get_terms(),
                "yaw_angle": self.attitude_controller.yaw_angle.get_terms(),
                "roll_rate": self.attitude_controller.roll_rate.get_terms(),
                "pitch_rate": self.attitude_controller.pitch_rate.get_terms(),
                "yaw_rate": self.attitude_controller.yaw_rate.get_terms(),
            },
            "altitude": {
                "altitude": self.altitude_controller.altitude.get_terms(),
                "vertical_velocity": self.altitude_controller.vertical_velocity.get_terms(),
            },
            "position": {
                "pos_x": self.position_controller.pos_x.get_terms(),
                "pos_y": self.position_controller.pos_y.get_terms(),
                "vel_x": self.position_controller.vel_x.get_terms(),
                "vel_y": self.position_controller.vel_y.get_terms(),
            },
            "state": {
                "roll": self._current_roll,
                "pitch": self._current_pitch,
                "yaw": self._current_yaw,
                "altitude": self._current_altitude,
                "gyro": [self._gyro_x, self._gyro_y, self._gyro_z],
            },
            "setpoints": {
                "roll": self._setpoint_roll,
                "pitch": self._setpoint_pitch,
                "yaw_rate": self._setpoint_yaw_rate,
                "throttle": self._setpoint_throttle,
                "altitude": self._setpoint_altitude,
            }
        }
    
    def tune_pid(self, controller: str, kp: float = None, ki: float = None, kd: float = None):
        """
        Runtime PID tuning
        
        Args:
            controller: One of 'roll_rate', 'pitch_rate', 'yaw_rate', 
                       'roll_angle', 'pitch_angle', 'altitude', etc.
            kp, ki, kd: New gain values (None to keep current)
        """
        pid_map = {
            "roll_rate": self.attitude_controller.roll_rate,
            "pitch_rate": self.attitude_controller.pitch_rate,
            "yaw_rate": self.attitude_controller.yaw_rate,
            "roll_angle": self.attitude_controller.roll_angle,
            "pitch_angle": self.attitude_controller.pitch_angle,
            "yaw_angle": self.attitude_controller.yaw_angle,
            "altitude": self.altitude_controller.altitude,
            "vertical_velocity": self.altitude_controller.vertical_velocity,
            "pos_x": self.position_controller.pos_x,
            "pos_y": self.position_controller.pos_y,
            "vel_x": self.position_controller.vel_x,
            "vel_y": self.position_controller.vel_y,
        }
        
        if controller in pid_map:
            pid_map[controller].set_gains(kp=kp, ki=ki, kd=kd)
            self.logger.info(f"Tuned {controller}: Kp={kp}, Ki={ki}, Kd={kd}")
        else:
            self.logger.warning(f"Unknown controller: {controller}")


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
