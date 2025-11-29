#!/usr/bin/env python3
"""
NeuroLinux Motor Agent
Motor control for wheeled robots and robotic arms
"""

import asyncio
from typing import Tuple, Optional, List
from dataclasses import dataclass
from enum import Enum
import math
import time

# NIS Protocol imports
try:
    from nis_protocol import Agent, AgentType
except ImportError:
    class AgentType:
        EMBODIMENT = "embodiment"
    class Agent:
        pass

# GPIO library
try:
    import pigpio
    PIGPIO_AVAILABLE = True
except ImportError:
    PIGPIO_AVAILABLE = False
    print("Warning: pigpio not installed. Install with: pip install pigpio")

# I2C for PCA9685
try:
    import smbus2
    SMBUS_AVAILABLE = True
except ImportError:
    SMBUS_AVAILABLE = False


class MotorDriver(Enum):
    """Supported motor drivers"""
    L298N = "l298n"
    PCA9685 = "pca9685"
    ODRIVE = "odrive"


@dataclass
class MotorConfig:
    """Motor configuration"""
    pin_a: int
    pin_b: int
    pwm_pin: int
    max_rpm: int = 200
    encoder_pin: Optional[int] = None
    encoder_ppr: int = 20  # Pulses per revolution


@dataclass
class WheelOdometry:
    """Wheel odometry data"""
    x: float = 0.0
    y: float = 0.0
    theta: float = 0.0
    linear_velocity: float = 0.0
    angular_velocity: float = 0.0


class MotorAgent(Agent):
    """
    NIS Protocol agent for motor control.
    
    Supports differential drive robots with L298N or PCA9685 drivers.
    """
    
    name = "motor_agent"
    agent_type = AgentType.EMBODIMENT
    description = "Motor control for robots"
    
    # PWM frequency
    PWM_FREQ = 1000  # Hz
    
    def __init__(
        self,
        driver: MotorDriver = MotorDriver.L298N,
        left_motor: MotorConfig = None,
        right_motor: MotorConfig = None,
        wheel_base: float = 0.2,  # meters
        wheel_radius: float = 0.033  # meters
    ):
        self.driver = driver
        self.left_motor = left_motor or MotorConfig(17, 27, 12)
        self.right_motor = right_motor or MotorConfig(22, 23, 13)
        self.wheel_base = wheel_base
        self.wheel_radius = wheel_radius
        
        self.pi: Optional[pigpio.pi] = None
        self.odometry = WheelOdometry()
        self._running = False
        self._last_odom_time = time.time()
        
        # Current motor speeds (-100 to 100)
        self._left_speed = 0
        self._right_speed = 0
        
    async def start(self) -> bool:
        """Initialize motor driver"""
        if not PIGPIO_AVAILABLE:
            print("Error: pigpio not available")
            return False
            
        try:
            self.pi = pigpio.pi()
            if not self.pi.connected:
                print("Error: Could not connect to pigpio daemon")
                print("Start with: sudo pigpiod")
                return False
                
            # Setup motor pins
            self._setup_motor(self.left_motor)
            self._setup_motor(self.right_motor)
            
            self._running = True
            
            # Start odometry update
            asyncio.create_task(self._odometry_loop())
            
            print("Motor agent started")
            return True
            
        except Exception as e:
            print(f"Motor init failed: {e}")
            return False
            
    def _setup_motor(self, motor: MotorConfig):
        """Setup GPIO pins for motor"""
        self.pi.set_mode(motor.pin_a, pigpio.OUTPUT)
        self.pi.set_mode(motor.pin_b, pigpio.OUTPUT)
        self.pi.set_mode(motor.pwm_pin, pigpio.OUTPUT)
        self.pi.set_PWM_frequency(motor.pwm_pin, self.PWM_FREQ)
        
    async def stop(self):
        """Stop motors and cleanup"""
        await self.set_speeds(0, 0)
        self._running = False
        
        if self.pi:
            self.pi.stop()
            
    async def _odometry_loop(self):
        """Update odometry from wheel speeds"""
        while self._running:
            now = time.time()
            dt = now - self._last_odom_time
            self._last_odom_time = now
            
            # Calculate velocities from wheel speeds
            # Speed is -100 to 100, convert to m/s
            max_speed = (self.left_motor.max_rpm / 60) * 2 * math.pi * self.wheel_radius
            
            v_left = (self._left_speed / 100) * max_speed
            v_right = (self._right_speed / 100) * max_speed
            
            # Differential drive kinematics
            v = (v_left + v_right) / 2
            omega = (v_right - v_left) / self.wheel_base
            
            # Update pose
            self.odometry.theta += omega * dt
            self.odometry.x += v * math.cos(self.odometry.theta) * dt
            self.odometry.y += v * math.sin(self.odometry.theta) * dt
            self.odometry.linear_velocity = v
            self.odometry.angular_velocity = omega
            
            await asyncio.sleep(0.02)  # 50Hz update
            
    # ==================== Motor Control ====================
    
    async def set_speeds(self, left: int, right: int):
        """
        Set motor speeds.
        
        Args:
            left: Left motor speed (-100 to 100)
            right: Right motor speed (-100 to 100)
        """
        left = max(-100, min(100, left))
        right = max(-100, min(100, right))
        
        self._left_speed = left
        self._right_speed = right
        
        self._set_motor_speed(self.left_motor, left)
        self._set_motor_speed(self.right_motor, right)
        
    def _set_motor_speed(self, motor: MotorConfig, speed: int):
        """Set individual motor speed"""
        if not self.pi:
            return
            
        # Direction
        if speed >= 0:
            self.pi.write(motor.pin_a, 1)
            self.pi.write(motor.pin_b, 0)
        else:
            self.pi.write(motor.pin_a, 0)
            self.pi.write(motor.pin_b, 1)
            
        # PWM duty cycle (0-255)
        duty = int(abs(speed) * 255 / 100)
        self.pi.set_PWM_dutycycle(motor.pwm_pin, duty)
        
    async def forward(self, speed: int = 50):
        """Move forward"""
        await self.set_speeds(speed, speed)
        
    async def backward(self, speed: int = 50):
        """Move backward"""
        await self.set_speeds(-speed, -speed)
        
    async def turn_left(self, speed: int = 50):
        """Turn left (in place)"""
        await self.set_speeds(-speed, speed)
        
    async def turn_right(self, speed: int = 50):
        """Turn right (in place)"""
        await self.set_speeds(speed, -speed)
        
    async def stop_motors(self):
        """Stop all motors"""
        await self.set_speeds(0, 0)
        
    async def move(self, linear: float, angular: float):
        """
        Move with specified velocities.
        
        Args:
            linear: Linear velocity in m/s
            angular: Angular velocity in rad/s
        """
        # Convert to wheel speeds
        max_speed = (self.left_motor.max_rpm / 60) * 2 * math.pi * self.wheel_radius
        
        v_left = linear - (angular * self.wheel_base / 2)
        v_right = linear + (angular * self.wheel_base / 2)
        
        # Convert to percentage
        left_pct = int((v_left / max_speed) * 100)
        right_pct = int((v_right / max_speed) * 100)
        
        await self.set_speeds(left_pct, right_pct)
        
    # ==================== Navigation Helpers ====================
    
    async def drive_distance(self, distance: float, speed: int = 50):
        """
        Drive forward/backward specified distance.
        
        Args:
            distance: Distance in meters (negative for backward)
            speed: Speed percentage
        """
        start_x = self.odometry.x
        start_y = self.odometry.y
        
        if distance >= 0:
            await self.forward(speed)
        else:
            await self.backward(speed)
            distance = abs(distance)
            
        while self._running:
            traveled = math.sqrt(
                (self.odometry.x - start_x)**2 +
                (self.odometry.y - start_y)**2
            )
            if traveled >= distance:
                break
            await asyncio.sleep(0.02)
            
        await self.stop_motors()
        
    async def rotate_angle(self, angle: float, speed: int = 50):
        """
        Rotate by specified angle.
        
        Args:
            angle: Angle in radians (positive = left)
            speed: Speed percentage
        """
        start_theta = self.odometry.theta
        target_theta = start_theta + angle
        
        if angle >= 0:
            await self.turn_left(speed)
        else:
            await self.turn_right(speed)
            
        while self._running:
            if angle >= 0:
                if self.odometry.theta >= target_theta:
                    break
            else:
                if self.odometry.theta <= target_theta:
                    break
            await asyncio.sleep(0.02)
            
        await self.stop_motors()
        
    async def go_to_point(
        self,
        x: float,
        y: float,
        speed: int = 50,
        tolerance: float = 0.05
    ):
        """
        Navigate to point using simple go-to-goal.
        
        Args:
            x, y: Target position in meters
            speed: Speed percentage
            tolerance: Arrival tolerance in meters
        """
        while self._running:
            # Calculate error
            dx = x - self.odometry.x
            dy = y - self.odometry.y
            distance = math.sqrt(dx**2 + dy**2)
            
            if distance < tolerance:
                break
                
            # Calculate heading to goal
            goal_theta = math.atan2(dy, dx)
            theta_error = goal_theta - self.odometry.theta
            
            # Normalize angle
            while theta_error > math.pi:
                theta_error -= 2 * math.pi
            while theta_error < -math.pi:
                theta_error += 2 * math.pi
                
            # Simple proportional control
            angular = 2.0 * theta_error
            linear = speed / 100 * 0.3  # Max 0.3 m/s
            
            # Reduce speed when turning
            if abs(theta_error) > 0.5:
                linear *= 0.3
                
            await self.move(linear, angular)
            await asyncio.sleep(0.02)
            
        await self.stop_motors()
        
    # ==================== Status ====================
    
    def get_odometry(self) -> WheelOdometry:
        """Get current odometry"""
        return self.odometry
        
    def reset_odometry(self):
        """Reset odometry to zero"""
        self.odometry = WheelOdometry()
        
    def get_speeds(self) -> Tuple[int, int]:
        """Get current motor speeds"""
        return (self._left_speed, self._right_speed)


# ==================== Servo/Arm Control ====================

class ServoAgent(Agent):
    """
    NIS Protocol agent for servo control.
    
    Uses PCA9685 for multi-servo control (robotic arms).
    """
    
    name = "servo_agent"
    agent_type = AgentType.EMBODIMENT
    
    # PCA9685 registers
    PCA9685_ADDR = 0x40
    MODE1 = 0x00
    PRESCALE = 0xFE
    LED0_ON_L = 0x06
    
    def __init__(
        self,
        i2c_bus: int = 1,
        address: int = 0x40,
        frequency: int = 50
    ):
        self.i2c_bus = i2c_bus
        self.address = address
        self.frequency = frequency
        
        self.bus: Optional[smbus2.SMBus] = None
        self.servo_positions: List[int] = [90] * 16  # Default to center
        
    async def start(self) -> bool:
        """Initialize PCA9685"""
        if not SMBUS_AVAILABLE:
            print("Error: smbus2 not available")
            return False
            
        try:
            self.bus = smbus2.SMBus(self.i2c_bus)
            
            # Reset
            self.bus.write_byte_data(self.address, self.MODE1, 0x00)
            
            # Set frequency
            prescale = int(25000000.0 / (4096 * self.frequency) - 1)
            old_mode = self.bus.read_byte_data(self.address, self.MODE1)
            self.bus.write_byte_data(self.address, self.MODE1, (old_mode & 0x7F) | 0x10)
            self.bus.write_byte_data(self.address, self.PRESCALE, prescale)
            self.bus.write_byte_data(self.address, self.MODE1, old_mode)
            await asyncio.sleep(0.005)
            self.bus.write_byte_data(self.address, self.MODE1, old_mode | 0xA1)
            
            print("Servo agent started")
            return True
            
        except Exception as e:
            print(f"Servo init failed: {e}")
            return False
            
    async def stop(self):
        """Cleanup"""
        if self.bus:
            self.bus.close()
            
    def set_servo(self, channel: int, angle: int):
        """
        Set servo angle.
        
        Args:
            channel: Servo channel (0-15)
            angle: Angle in degrees (0-180)
        """
        if not self.bus or channel < 0 or channel > 15:
            return
            
        angle = max(0, min(180, angle))
        self.servo_positions[channel] = angle
        
        # Convert angle to pulse width
        # 0° = ~150, 180° = ~600 (for typical servo)
        pulse = int(150 + (angle / 180) * 450)
        
        # Set PWM
        self.bus.write_byte_data(self.address, self.LED0_ON_L + 4 * channel, 0)
        self.bus.write_byte_data(self.address, self.LED0_ON_L + 4 * channel + 1, 0)
        self.bus.write_byte_data(self.address, self.LED0_ON_L + 4 * channel + 2, pulse & 0xFF)
        self.bus.write_byte_data(self.address, self.LED0_ON_L + 4 * channel + 3, pulse >> 8)
        
    async def move_servo(self, channel: int, angle: int, duration: float = 0.5):
        """
        Smoothly move servo to angle.
        
        Args:
            channel: Servo channel
            angle: Target angle
            duration: Movement duration in seconds
        """
        start_angle = self.servo_positions[channel]
        steps = int(duration * 50)  # 50Hz update
        
        for i in range(steps + 1):
            t = i / steps
            current = int(start_angle + (angle - start_angle) * t)
            self.set_servo(channel, current)
            await asyncio.sleep(0.02)
            
    async def home(self):
        """Move all servos to home position (90°)"""
        for channel in range(16):
            self.set_servo(channel, 90)
        await asyncio.sleep(0.5)


# ==================== Standalone Testing ====================

async def main():
    """Test motor agent"""
    agent = MotorAgent()
    
    if await agent.start():
        print("Testing motors...")
        
        # Forward
        print("Forward")
        await agent.forward(50)
        await asyncio.sleep(1)
        
        # Stop
        await agent.stop_motors()
        await asyncio.sleep(0.5)
        
        # Turn
        print("Turn left")
        await agent.turn_left(50)
        await asyncio.sleep(0.5)
        
        # Stop
        await agent.stop_motors()
        
        print(f"Odometry: {agent.get_odometry()}")
        
        await agent.stop()
    else:
        print("Failed to start motor agent")


if __name__ == "__main__":
    asyncio.run(main())
