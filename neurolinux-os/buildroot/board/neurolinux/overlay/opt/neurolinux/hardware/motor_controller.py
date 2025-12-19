#!/usr/bin/env python3
"""
NeuroLinux Motor Controller - Real Hardware Interface
Supports: PWM motors, CAN bus motors, servo motors
"""

import time
import struct
from typing import Optional, Tuple
from dataclasses import dataclass
from enum import Enum

class MotorType(Enum):
    PWM = "pwm"
    CAN = "can"
    SERVO = "servo"
    STEPPER = "stepper"

@dataclass
class MotorConfig:
    type: MotorType = MotorType.PWM
    left_pin: int = 12
    right_pin: int = 13
    left_dir_pin: int = 5
    right_dir_pin: int = 6
    pwm_freq: int = 1000
    max_speed: int = 255
    can_id: int = 0x100

class MotorController:
    """Real hardware motor controller"""
    
    def __init__(self, config: MotorConfig = None):
        self.config = config or MotorConfig()
        self.left_speed = 0
        self.right_speed = 0
        self.enabled = False
        self._pwm_left = None
        self._pwm_right = None
        self._can_bus = None
        self._init_hardware()
    
    def _init_hardware(self):
        """Initialize hardware based on motor type"""
        if self.config.type == MotorType.PWM:
            self._init_pwm()
        elif self.config.type == MotorType.CAN:
            self._init_can()
    
    def _init_pwm(self):
        """Initialize PWM motor control via GPIO"""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            
            # Setup direction pins
            GPIO.setup(self.config.left_dir_pin, GPIO.OUT)
            GPIO.setup(self.config.right_dir_pin, GPIO.OUT)
            
            # Setup PWM pins
            GPIO.setup(self.config.left_pin, GPIO.OUT)
            GPIO.setup(self.config.right_pin, GPIO.OUT)
            
            self._pwm_left = GPIO.PWM(self.config.left_pin, self.config.pwm_freq)
            self._pwm_right = GPIO.PWM(self.config.right_pin, self.config.pwm_freq)
            
            self._pwm_left.start(0)
            self._pwm_right.start(0)
            self.enabled = True
            print("✅ PWM motor controller initialized")
        except ImportError:
            print("⚠️ RPi.GPIO not available - using simulation mode")
            self.enabled = False
        except Exception as e:
            print(f"⚠️ PWM init failed: {e} - using simulation mode")
            self.enabled = False
    
    def _init_can(self):
        """Initialize CAN bus motor control"""
        try:
            import can
            self._can_bus = can.interface.Bus(channel='can0', bustype='socketcan')
            self.enabled = True
            print("✅ CAN motor controller initialized")
        except ImportError:
            print("⚠️ python-can not available - using simulation mode")
            self.enabled = False
        except Exception as e:
            print(f"⚠️ CAN init failed: {e} - using simulation mode")
            self.enabled = False
    
    def set_motors(self, left: int, right: int) -> dict:
        """Set motor speeds (-255 to 255)"""
        left = max(-255, min(255, left))
        right = max(-255, min(255, right))
        
        self.left_speed = left
        self.right_speed = right
        
        if self.config.type == MotorType.PWM and self._pwm_left:
            self._set_pwm_motors(left, right)
        elif self.config.type == MotorType.CAN and self._can_bus:
            self._set_can_motors(left, right)
        
        return {
            "left": left,
            "right": right,
            "hardware": self.enabled,
            "type": self.config.type.value
        }
    
    def _set_pwm_motors(self, left: int, right: int):
        """Set PWM motor speeds"""
        try:
            import RPi.GPIO as GPIO
            
            # Left motor
            GPIO.output(self.config.left_dir_pin, GPIO.HIGH if left >= 0 else GPIO.LOW)
            self._pwm_left.ChangeDutyCycle(abs(left) / 255 * 100)
            
            # Right motor
            GPIO.output(self.config.right_dir_pin, GPIO.HIGH if right >= 0 else GPIO.LOW)
            self._pwm_right.ChangeDutyCycle(abs(right) / 255 * 100)
        except Exception as e:
            print(f"PWM error: {e}")
    
    def _set_can_motors(self, left: int, right: int):
        """Set CAN bus motor speeds"""
        try:
            import can
            # CAN message format: [left_high, left_low, right_high, right_low]
            data = struct.pack('>hh', left, right)
            msg = can.Message(arbitration_id=self.config.can_id, data=data, is_extended_id=False)
            self._can_bus.send(msg)
        except Exception as e:
            print(f"CAN error: {e}")
    
    def stop(self) -> dict:
        """Stop all motors"""
        return self.set_motors(0, 0)
    
    def cleanup(self):
        """Cleanup hardware resources"""
        self.stop()
        if self._pwm_left:
            self._pwm_left.stop()
        if self._pwm_right:
            self._pwm_right.stop()
        if self._can_bus:
            self._can_bus.shutdown()
        try:
            import RPi.GPIO as GPIO
            GPIO.cleanup()
        except:
            pass


class ServoController:
    """Servo motor controller for robot arm"""
    
    def __init__(self, pins: dict = None):
        self.pins = pins or {
            "base": 17,
            "shoulder": 27,
            "elbow": 22,
            "wrist": 23,
            "gripper": 24
        }
        self.angles = {joint: 90 for joint in self.pins}
        self._servos = {}
        self._init_servos()
    
    def _init_servos(self):
        """Initialize servo PWM"""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)
            
            for joint, pin in self.pins.items():
                GPIO.setup(pin, GPIO.OUT)
                self._servos[joint] = GPIO.PWM(pin, 50)  # 50Hz for servos
                self._servos[joint].start(self._angle_to_duty(90))
            
            print("✅ Servo controller initialized")
        except ImportError:
            print("⚠️ RPi.GPIO not available - using simulation mode")
        except Exception as e:
            print(f"⚠️ Servo init failed: {e}")
    
    def _angle_to_duty(self, angle: float) -> float:
        """Convert angle (0-180) to duty cycle (2.5-12.5)"""
        return 2.5 + (angle / 180) * 10
    
    def set_angle(self, joint: str, angle: float) -> dict:
        """Set servo angle (0-180 degrees)"""
        if joint not in self.pins:
            return {"error": f"Unknown joint: {joint}"}
        
        angle = max(0, min(180, angle))
        self.angles[joint] = angle
        
        if joint in self._servos:
            try:
                self._servos[joint].ChangeDutyCycle(self._angle_to_duty(angle))
                time.sleep(0.1)
                self._servos[joint].ChangeDutyCycle(0)  # Stop jitter
            except Exception as e:
                print(f"Servo error: {e}")
        
        return {"joint": joint, "angle": angle}
    
    def get_angles(self) -> dict:
        """Get all servo angles"""
        return self.angles.copy()
    
    def home(self) -> dict:
        """Move all servos to home position (90 degrees)"""
        for joint in self.pins:
            self.set_angle(joint, 90)
        return {"status": "homed", "angles": self.angles}
    
    def cleanup(self):
        """Cleanup servo resources"""
        for servo in self._servos.values():
            servo.stop()
        try:
            import RPi.GPIO as GPIO
            GPIO.cleanup()
        except:
            pass


class StepperController:
    """Stepper motor controller"""
    
    def __init__(self, step_pin: int = 20, dir_pin: int = 21, enable_pin: int = 16):
        self.step_pin = step_pin
        self.dir_pin = dir_pin
        self.enable_pin = enable_pin
        self.position = 0
        self._init_stepper()
    
    def _init_stepper(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.step_pin, GPIO.OUT)
            GPIO.setup(self.dir_pin, GPIO.OUT)
            GPIO.setup(self.enable_pin, GPIO.OUT)
            GPIO.output(self.enable_pin, GPIO.LOW)  # Enable
            print("✅ Stepper controller initialized")
        except:
            print("⚠️ Stepper init failed - simulation mode")
    
    def step(self, steps: int, delay: float = 0.001):
        """Move stepper by number of steps"""
        try:
            import RPi.GPIO as GPIO
            GPIO.output(self.dir_pin, GPIO.HIGH if steps > 0 else GPIO.LOW)
            
            for _ in range(abs(steps)):
                GPIO.output(self.step_pin, GPIO.HIGH)
                time.sleep(delay)
                GPIO.output(self.step_pin, GPIO.LOW)
                time.sleep(delay)
            
            self.position += steps
        except:
            self.position += steps  # Simulation
        
        return {"position": self.position, "steps": steps}


# Singleton instances
_motor_controller = None
_servo_controller = None

def get_motor_controller() -> MotorController:
    global _motor_controller
    if _motor_controller is None:
        _motor_controller = MotorController()
    return _motor_controller

def get_servo_controller() -> ServoController:
    global _servo_controller
    if _servo_controller is None:
        _servo_controller = ServoController()
    return _servo_controller
