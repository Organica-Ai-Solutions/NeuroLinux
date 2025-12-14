#!/usr/bin/env python3
"""
🔧 Shared Motor/Actuator Component for NeuroLinux Deployments

Hardware-agnostic motor control usable across:
- Drone (ESC/motor control via PWM or CAN)
- Automotive (steering, throttle, brakes)
- Smart City (PTZ cameras, barriers, gates)
- Droid (servos, stepper motors, grippers)

Features:
- PWM control (GPIO, PCA9685)
- CAN bus motor control
- Servo control
- Stepper motor control
- Speed ramping and smoothing
- Position feedback (encoders)
- Safety limits and emergency stop
"""

import asyncio
import logging
import time
import math
from typing import Optional, Dict, Any, List, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

# Try to import hardware libraries
try:
    import RPi.GPIO as GPIO
    GPIO_AVAILABLE = True
except ImportError:
    GPIO_AVAILABLE = False

try:
    from adafruit_pca9685 import PCA9685
    import board
    import busio
    PCA9685_AVAILABLE = True
except ImportError:
    PCA9685_AVAILABLE = False


class MotorType(Enum):
    """Types of motors/actuators"""
    BRUSHLESS_ESC = "brushless_esc"  # Drone motors
    BRUSHED_DC = "brushed_dc"
    SERVO = "servo"
    STEPPER = "stepper"
    LINEAR_ACTUATOR = "linear_actuator"


class ControlMode(Enum):
    """Motor control modes"""
    PWM = "pwm"
    CAN = "can"
    I2C = "i2c"
    SERIAL = "serial"


@dataclass
class MotorConfig:
    """Motor configuration"""
    motor_id: str
    motor_type: MotorType
    control_mode: ControlMode
    channel: int  # PWM channel or CAN ID
    min_value: float = 0.0
    max_value: float = 100.0
    center_value: float = 50.0  # For servos
    inverted: bool = False
    ramp_rate: float = 100.0  # units per second
    deadband: float = 0.0


@dataclass
class MotorState:
    """Current motor state"""
    motor_id: str
    target_value: float = 0.0
    current_value: float = 0.0
    actual_position: Optional[float] = None  # From encoder
    actual_velocity: Optional[float] = None
    temperature: Optional[float] = None
    current_draw: Optional[float] = None
    enabled: bool = False
    fault: bool = False
    last_update: float = field(default_factory=time.time)


class MotorController(ABC):
    """Abstract motor controller interface"""
    
    @abstractmethod
    async def initialize(self) -> bool:
        pass
    
    @abstractmethod
    async def set_value(self, channel: int, value: float):
        pass
    
    @abstractmethod
    async def get_value(self, channel: int) -> float:
        pass
    
    @abstractmethod
    async def shutdown(self):
        pass


class PWMController(MotorController):
    """GPIO PWM motor controller"""
    
    def __init__(self, frequency: int = 50):
        self.frequency = frequency
        self.pwm_instances: Dict[int, Any] = {}
        self.initialized = False
        
    async def initialize(self) -> bool:
        if not GPIO_AVAILABLE:
            logger.warning("GPIO not available, using simulation")
            self.initialized = True
            return True
            
        try:
            GPIO.setmode(GPIO.BCM)
            self.initialized = True
            logger.info("PWM controller initialized")
            return True
        except Exception as e:
            logger.error(f"PWM init failed: {e}")
            return False
    
    async def set_value(self, channel: int, value: float):
        """Set PWM duty cycle (0-100)"""
        if not GPIO_AVAILABLE:
            return
            
        if channel not in self.pwm_instances:
            GPIO.setup(channel, GPIO.OUT)
            self.pwm_instances[channel] = GPIO.PWM(channel, self.frequency)
            self.pwm_instances[channel].start(0)
        
        # Convert to duty cycle
        duty = max(0, min(100, value))
        self.pwm_instances[channel].ChangeDutyCycle(duty)
    
    async def get_value(self, channel: int) -> float:
        return 0.0  # PWM doesn't have feedback
    
    async def shutdown(self):
        if GPIO_AVAILABLE:
            for pwm in self.pwm_instances.values():
                pwm.stop()
            GPIO.cleanup()


class PCA9685Controller(MotorController):
    """I2C PCA9685 PWM controller (16 channels)"""
    
    def __init__(self, address: int = 0x40, frequency: int = 50):
        self.address = address
        self.frequency = frequency
        self.pca: Optional[Any] = None
        self.initialized = False
        
    async def initialize(self) -> bool:
        if not PCA9685_AVAILABLE:
            logger.warning("PCA9685 not available, using simulation")
            self.initialized = True
            return True
            
        try:
            i2c = busio.I2C(board.SCL, board.SDA)
            self.pca = PCA9685(i2c, address=self.address)
            self.pca.frequency = self.frequency
            self.initialized = True
            logger.info(f"PCA9685 initialized at 0x{self.address:02x}")
            return True
        except Exception as e:
            logger.error(f"PCA9685 init failed: {e}")
            return False
    
    async def set_value(self, channel: int, value: float):
        """Set PWM value (0-100 -> 0-65535)"""
        if not self.pca:
            return
            
        # Convert percentage to 16-bit value
        pwm_value = int((value / 100.0) * 65535)
        pwm_value = max(0, min(65535, pwm_value))
        self.pca.channels[channel].duty_cycle = pwm_value
    
    async def get_value(self, channel: int) -> float:
        if not self.pca:
            return 0.0
        return (self.pca.channels[channel].duty_cycle / 65535.0) * 100.0
    
    async def shutdown(self):
        if self.pca:
            for i in range(16):
                self.pca.channels[i].duty_cycle = 0
            self.pca.deinit()


class CANMotorController(MotorController):
    """CAN bus motor controller"""
    
    def __init__(self, interface: str = "can0", bitrate: int = 500000):
        self.interface = interface
        self.bitrate = bitrate
        self.bus: Optional[Any] = None
        self.initialized = False
        
    async def initialize(self) -> bool:
        try:
            import can
            self.bus = can.interface.Bus(channel=self.interface, bustype='socketcan')
            self.initialized = True
            logger.info(f"CAN motor controller initialized on {self.interface}")
            return True
        except Exception as e:
            logger.warning(f"CAN init failed: {e}, using simulation")
            self.initialized = True
            return True
    
    async def set_value(self, channel: int, value: float):
        """Send motor command via CAN"""
        if not self.bus:
            return
            
        try:
            import can
            # Pack value as 16-bit integer
            value_int = int(value * 100)  # 0-10000 for 0-100%
            data = [
                (value_int >> 8) & 0xFF,
                value_int & 0xFF,
                0, 0, 0, 0, 0, 0
            ]
            msg = can.Message(arbitration_id=0x200 + channel, data=data, is_extended_id=False)
            self.bus.send(msg)
        except Exception as e:
            logger.error(f"CAN send failed: {e}")
    
    async def get_value(self, channel: int) -> float:
        return 0.0  # Would need to read feedback messages
    
    async def shutdown(self):
        if self.bus:
            self.bus.shutdown()


class MotorComponent:
    """
    Shared motor control component
    
    Usage:
        motors = MotorComponent()
        await motors.initialize()
        
        # Add motors
        motors.add_motor(MotorConfig(
            motor_id="motor1",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.PWM,
            channel=18,
            min_value=0,
            max_value=180
        ))
        
        # Control
        await motors.set_motor("motor1", 90)
        await motors.ramp_motor("motor1", 180, duration=2.0)
    """
    
    def __init__(self):
        self.motors: Dict[str, MotorConfig] = {}
        self.states: Dict[str, MotorState] = {}
        self.controllers: Dict[ControlMode, MotorController] = {}
        self.initialized = False
        self.running = False
        self.emergency_stop_active = False
        
        # Callbacks
        self.on_fault: Optional[Callable[[str, str], None]] = None
        self.on_position_reached: Optional[Callable[[str], None]] = None
        
    async def initialize(self) -> bool:
        """Initialize motor controllers"""
        # Initialize PWM controller
        pwm = PWMController()
        if await pwm.initialize():
            self.controllers[ControlMode.PWM] = pwm
        
        # Initialize PCA9685 if available
        pca = PCA9685Controller()
        if await pca.initialize():
            self.controllers[ControlMode.I2C] = pca
        
        # Initialize CAN controller
        can_ctrl = CANMotorController()
        if await can_ctrl.initialize():
            self.controllers[ControlMode.CAN] = can_ctrl
        
        self.initialized = True
        logger.info("Motor component initialized")
        return True
    
    def add_motor(self, config: MotorConfig):
        """Add a motor configuration"""
        self.motors[config.motor_id] = config
        self.states[config.motor_id] = MotorState(motor_id=config.motor_id)
        logger.info(f"Added motor: {config.motor_id} ({config.motor_type.value})")
    
    async def set_motor(self, motor_id: str, value: float, immediate: bool = False) -> bool:
        """Set motor value"""
        if self.emergency_stop_active:
            logger.warning("Emergency stop active, ignoring command")
            return False
            
        if motor_id not in self.motors:
            logger.error(f"Unknown motor: {motor_id}")
            return False
        
        config = self.motors[motor_id]
        state = self.states[motor_id]
        
        # Apply limits
        value = max(config.min_value, min(config.max_value, value))
        
        # Apply inversion
        if config.inverted:
            value = config.max_value - (value - config.min_value)
        
        # Apply deadband
        if abs(value - config.center_value) < config.deadband:
            value = config.center_value
        
        state.target_value = value
        
        if immediate:
            state.current_value = value
            await self._output_value(config, value)
        
        state.last_update = time.time()
        return True
    
    async def ramp_motor(self, motor_id: str, target: float, duration: float = 1.0) -> bool:
        """Ramp motor to target value over duration"""
        if motor_id not in self.motors:
            return False
        
        config = self.motors[motor_id]
        state = self.states[motor_id]
        
        start_value = state.current_value
        target = max(config.min_value, min(config.max_value, target))
        
        steps = int(duration * 50)  # 50 Hz update rate
        step_size = (target - start_value) / steps if steps > 0 else 0
        
        for i in range(steps):
            if self.emergency_stop_active:
                return False
            
            value = start_value + step_size * (i + 1)
            await self.set_motor(motor_id, value, immediate=True)
            await asyncio.sleep(duration / steps)
        
        return True
    
    async def _output_value(self, config: MotorConfig, value: float):
        """Output value to hardware"""
        controller = self.controllers.get(config.control_mode)
        if controller:
            # Convert to PWM percentage based on motor type
            if config.motor_type == MotorType.SERVO:
                # Servo: map value to 2.5-12.5% duty cycle (0-180 degrees)
                duty = 2.5 + (value / 180.0) * 10.0
            elif config.motor_type == MotorType.BRUSHLESS_ESC:
                # ESC: map 0-100% to 5-10% duty cycle (1000-2000us at 50Hz)
                duty = 5.0 + (value / 100.0) * 5.0
            else:
                # Direct percentage
                duty = value
            
            await controller.set_value(config.channel, duty)
    
    async def run(self):
        """Main control loop with ramping"""
        self.running = True
        
        while self.running:
            for motor_id, config in self.motors.items():
                state = self.states[motor_id]
                
                if self.emergency_stop_active:
                    state.current_value = config.center_value if config.motor_type == MotorType.SERVO else 0
                    await self._output_value(config, state.current_value)
                    continue
                
                # Ramp towards target
                if state.current_value != state.target_value:
                    diff = state.target_value - state.current_value
                    max_step = config.ramp_rate / 50.0  # 50 Hz loop
                    
                    if abs(diff) <= max_step:
                        state.current_value = state.target_value
                    else:
                        state.current_value += max_step if diff > 0 else -max_step
                    
                    await self._output_value(config, state.current_value)
            
            await asyncio.sleep(0.02)  # 50 Hz
    
    async def emergency_stop(self):
        """Activate emergency stop"""
        logger.warning("EMERGENCY STOP ACTIVATED")
        self.emergency_stop_active = True
        
        # Immediately stop all motors
        for motor_id, config in self.motors.items():
            state = self.states[motor_id]
            if config.motor_type == MotorType.SERVO:
                state.current_value = config.center_value
            else:
                state.current_value = 0
            await self._output_value(config, state.current_value)
    
    async def release_emergency_stop(self):
        """Release emergency stop"""
        logger.info("Emergency stop released")
        self.emergency_stop_active = False
    
    async def shutdown(self):
        """Shutdown all motors"""
        self.running = False
        
        # Set all motors to safe values
        for motor_id, config in self.motors.items():
            if config.motor_type == MotorType.SERVO:
                await self.set_motor(motor_id, config.center_value, immediate=True)
            else:
                await self.set_motor(motor_id, 0, immediate=True)
        
        # Shutdown controllers
        for controller in self.controllers.values():
            await controller.shutdown()
        
        logger.info("Motor component shutdown complete")
    
    def get_state(self, motor_id: str) -> Optional[MotorState]:
        """Get motor state"""
        return self.states.get(motor_id)
    
    def get_all_states(self) -> Dict[str, Dict[str, Any]]:
        """Get all motor states"""
        return {
            motor_id: {
                "target": state.target_value,
                "current": state.current_value,
                "enabled": state.enabled,
                "fault": state.fault
            }
            for motor_id, state in self.states.items()
        }


# Deployment-specific motor configurations

class DroneMotors(MotorComponent):
    """Motor component configured for quadcopter"""
    
    def __init__(self, esc_protocol: str = "pwm"):
        super().__init__()
        self.esc_protocol = esc_protocol
        
    async def initialize(self) -> bool:
        await super().initialize()
        
        # Add 4 motors for quadcopter
        for i, channel in enumerate([18, 19, 20, 21]):
            self.add_motor(MotorConfig(
                motor_id=f"motor_{i+1}",
                motor_type=MotorType.BRUSHLESS_ESC,
                control_mode=ControlMode.PWM,
                channel=channel,
                min_value=0,
                max_value=100,
                ramp_rate=200  # Fast response for flight
            ))
        
        return True
    
    async def set_throttle(self, throttle: float):
        """Set all motors to same throttle"""
        for i in range(1, 5):
            await self.set_motor(f"motor_{i}", throttle)
    
    async def set_motor_mix(self, throttle: float, roll: float, pitch: float, yaw: float):
        """Set motors with mixing for attitude control"""
        # Quadcopter X configuration mixing
        m1 = throttle - roll + pitch + yaw  # Front right
        m2 = throttle + roll + pitch - yaw  # Front left
        m3 = throttle + roll - pitch + yaw  # Rear left
        m4 = throttle - roll - pitch - yaw  # Rear right
        
        await self.set_motor("motor_1", max(0, min(100, m1)))
        await self.set_motor("motor_2", max(0, min(100, m2)))
        await self.set_motor("motor_3", max(0, min(100, m3)))
        await self.set_motor("motor_4", max(0, min(100, m4)))


class AutomotiveMotors(MotorComponent):
    """Motor component configured for automotive"""
    
    async def initialize(self) -> bool:
        await super().initialize()
        
        # Steering servo
        self.add_motor(MotorConfig(
            motor_id="steering",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.PWM,
            channel=18,
            min_value=0,
            max_value=180,
            center_value=90,
            ramp_rate=180  # degrees per second
        ))
        
        # Throttle (ESC or motor driver)
        self.add_motor(MotorConfig(
            motor_id="throttle",
            motor_type=MotorType.BRUSHED_DC,
            control_mode=ControlMode.PWM,
            channel=19,
            min_value=0,
            max_value=100,
            ramp_rate=50  # Smooth acceleration
        ))
        
        # Brake servo
        self.add_motor(MotorConfig(
            motor_id="brake",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.PWM,
            channel=20,
            min_value=0,
            max_value=100,
            ramp_rate=200  # Fast brake response
        ))
        
        return True
    
    async def steer(self, angle: float):
        """Set steering angle (-90 to +90 degrees)"""
        # Convert to servo range (0-180)
        servo_angle = 90 + angle
        await self.set_motor("steering", servo_angle)
    
    async def accelerate(self, throttle: float):
        """Set throttle (0-100%)"""
        await self.set_motor("throttle", throttle)
    
    async def brake(self, force: float):
        """Apply brake (0-100%)"""
        await self.set_motor("brake", force)


class DroidMotors(MotorComponent):
    """Motor component configured for humanoid/service robot"""
    
    async def initialize(self) -> bool:
        await super().initialize()
        
        # Head pan/tilt
        self.add_motor(MotorConfig(
            motor_id="head_pan",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.I2C,
            channel=0,
            min_value=0,
            max_value=180,
            center_value=90
        ))
        
        self.add_motor(MotorConfig(
            motor_id="head_tilt",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.I2C,
            channel=1,
            min_value=30,
            max_value=150,
            center_value=90
        ))
        
        # Arm servos (left)
        for i, name in enumerate(["shoulder", "elbow", "wrist"]):
            self.add_motor(MotorConfig(
                motor_id=f"left_{name}",
                motor_type=MotorType.SERVO,
                control_mode=ControlMode.I2C,
                channel=2 + i,
                min_value=0,
                max_value=180,
                center_value=90
            ))
        
        # Arm servos (right)
        for i, name in enumerate(["shoulder", "elbow", "wrist"]):
            self.add_motor(MotorConfig(
                motor_id=f"right_{name}",
                motor_type=MotorType.SERVO,
                control_mode=ControlMode.I2C,
                channel=5 + i,
                min_value=0,
                max_value=180,
                center_value=90
            ))
        
        # Gripper
        self.add_motor(MotorConfig(
            motor_id="gripper",
            motor_type=MotorType.SERVO,
            control_mode=ControlMode.I2C,
            channel=8,
            min_value=0,
            max_value=90  # 0=closed, 90=open
        ))
        
        return True
    
    async def look_at(self, pan: float, tilt: float):
        """Point head at pan/tilt angles"""
        await self.set_motor("head_pan", 90 + pan)
        await self.set_motor("head_tilt", 90 + tilt)
    
    async def wave(self):
        """Wave gesture"""
        await self.set_motor("right_shoulder", 180)
        await asyncio.sleep(0.5)
        
        for _ in range(3):
            await self.ramp_motor("right_elbow", 45, 0.3)
            await self.ramp_motor("right_elbow", 135, 0.3)
        
        await self.set_motor("right_shoulder", 90)
        await self.set_motor("right_elbow", 90)
    
    async def grip(self, amount: float = 0):
        """Close gripper (0=closed, 90=open)"""
        await self.set_motor("gripper", amount)
