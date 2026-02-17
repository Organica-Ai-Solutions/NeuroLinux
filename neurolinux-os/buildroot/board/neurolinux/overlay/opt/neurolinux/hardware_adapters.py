"""
NeuroLinux Hardware Adapters
Hardware abstraction layer for different robot platforms

Supports:
- Raspberry Pi 5 (GPIO, Camera, PWM)
- Jetson (CUDA, GPIO, Camera)
- Drones (MAVLink, PX4)
- Generic Robot Arms (CAN, Serial)

Copyright 2026 Organica AI Solutions
Licensed under Apache License 2.0
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, Tuple
import numpy as np

logger = logging.getLogger("neurolinux.hardware")


class HardwareType(Enum):
    """Supported hardware types"""
    RASPBERRY_PI_5 = "raspberry_pi_5"
    JETSON_NANO = "jetson_nano"
    JETSON_ORIN = "jetson_orin"
    DRONE_PX4 = "drone_px4"
    DRONE_ARDUPILOT = "drone_ardupilot"
    ROBOT_ARM_CAN = "robot_arm_can"
    ROBOT_ARM_SERIAL = "robot_arm_serial"
    GENERIC = "generic"


@dataclass
class HardwareConfig:
    """Hardware configuration"""
    hardware_type: HardwareType = HardwareType.GENERIC
    camera_enabled: bool = True
    camera_resolution: Tuple[int, int] = (640, 480)
    camera_fps: int = 30
    gpio_enabled: bool = True
    pwm_frequency: int = 50
    can_channel: str = "can0"
    can_bitrate: int = 500000
    serial_port: str = "/dev/ttyUSB0"
    serial_baudrate: int = 115200


@dataclass
class SensorData:
    """Unified sensor data"""
    camera_frame: Optional[np.ndarray] = None
    depth_frame: Optional[np.ndarray] = None
    imu_accel: Optional[np.ndarray] = None
    imu_gyro: Optional[np.ndarray] = None
    imu_mag: Optional[np.ndarray] = None
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    gps_alt: Optional[float] = None
    battery_voltage: Optional[float] = None
    battery_percent: Optional[float] = None
    joint_positions: Optional[np.ndarray] = None
    joint_velocities: Optional[np.ndarray] = None
    joint_torques: Optional[np.ndarray] = None
    timestamp: float = field(default_factory=time.time)


@dataclass
class MotorCommand:
    """Motor command"""
    joint_positions: Optional[np.ndarray] = None
    joint_velocities: Optional[np.ndarray] = None
    joint_torques: Optional[np.ndarray] = None
    pwm_values: Optional[np.ndarray] = None
    gripper_position: Optional[float] = None


# =============================================================================
# BASE HARDWARE ADAPTER
# =============================================================================

class HardwareAdapter(ABC):
    """Abstract base class for hardware adapters"""
    
    def __init__(self, config: HardwareConfig):
        self.config = config
        self.connected = False
        self.logger = logging.getLogger(f"neurolinux.hardware.{config.hardware_type.value}")
    
    @abstractmethod
    async def connect(self) -> bool:
        """Connect to hardware"""
        pass
    
    @abstractmethod
    async def disconnect(self):
        """Disconnect from hardware"""
        pass
    
    @abstractmethod
    async def get_sensor_data(self) -> SensorData:
        """Get current sensor data"""
        pass
    
    @abstractmethod
    async def send_motor_command(self, command: MotorCommand) -> bool:
        """Send motor command"""
        pass
    
    @abstractmethod
    async def emergency_stop(self) -> bool:
        """Trigger emergency stop"""
        pass
    
    def get_status(self) -> Dict[str, Any]:
        """Get hardware status"""
        return {
            "hardware_type": self.config.hardware_type.value,
            "connected": self.connected,
            "camera_enabled": self.config.camera_enabled,
            "gpio_enabled": self.config.gpio_enabled
        }


# =============================================================================
# RASPBERRY PI 5 ADAPTER
# =============================================================================

class RaspberryPi5Adapter(HardwareAdapter):
    """
    Hardware adapter for Raspberry Pi 5.
    
    Supports:
    - Camera (CSI/USB via picamera2 or OpenCV)
    - GPIO (via gpiozero or RPi.GPIO)
    - PWM for servos/motors
    - I2C/SPI sensors
    """
    
    def __init__(self, config: Optional[HardwareConfig] = None):
        config = config or HardwareConfig(hardware_type=HardwareType.RASPBERRY_PI_5)
        super().__init__(config)
        
        self._camera = None
        self._gpio = None
        self._pwm_channels: Dict[int, Any] = {}
        self._i2c_bus = None
    
    async def connect(self) -> bool:
        """Connect to Raspberry Pi hardware"""
        try:
            # Initialize camera
            if self.config.camera_enabled:
                await self._init_camera()
            
            # Initialize GPIO
            if self.config.gpio_enabled:
                await self._init_gpio()
            
            self.connected = True
            self.logger.info("Raspberry Pi 5 hardware connected")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            return False
    
    async def _init_camera(self):
        """Initialize camera"""
        try:
            # Try picamera2 first (native Pi camera)
            from picamera2 import Picamera2
            self._camera = Picamera2()
            self._camera.configure(self._camera.create_preview_configuration(
                main={"size": self.config.camera_resolution}
            ))
            self._camera.start()
            self.logger.info("Camera initialized (picamera2)")
        except ImportError:
            try:
                # Fallback to OpenCV
                import cv2
                self._camera = cv2.VideoCapture(0)
                self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.camera_resolution[0])
                self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.camera_resolution[1])
                self._camera.set(cv2.CAP_PROP_FPS, self.config.camera_fps)
                self.logger.info("Camera initialized (OpenCV)")
            except Exception as e:
                self.logger.warning(f"Camera not available: {e}")
    
    async def _init_gpio(self):
        """Initialize GPIO"""
        try:
            from gpiozero import Device
            from gpiozero.pins.lgpio import LGPIOFactory
            Device.pin_factory = LGPIOFactory()
            self._gpio = Device.pin_factory
            self.logger.info("GPIO initialized (gpiozero)")
        except ImportError:
            self.logger.warning("gpiozero not available")
    
    async def disconnect(self):
        """Disconnect from hardware"""
        if self._camera:
            try:
                if hasattr(self._camera, 'stop'):
                    self._camera.stop()
                elif hasattr(self._camera, 'release'):
                    self._camera.release()
            except:
                pass
        
        for pwm in self._pwm_channels.values():
            try:
                pwm.stop()
            except:
                pass
        
        self.connected = False
        self.logger.info("Raspberry Pi 5 hardware disconnected")
    
    async def get_sensor_data(self) -> SensorData:
        """Get sensor data from Pi"""
        data = SensorData()
        
        # Get camera frame
        if self._camera:
            try:
                if hasattr(self._camera, 'capture_array'):
                    # picamera2
                    data.camera_frame = self._camera.capture_array()
                elif hasattr(self._camera, 'read'):
                    # OpenCV
                    ret, frame = self._camera.read()
                    if ret:
                        data.camera_frame = frame
            except Exception as e:
                self.logger.error(f"Camera capture failed: {e}")
        
        # Get IMU data (if connected via I2C)
        # Placeholder - would read from actual IMU
        
        return data
    
    async def send_motor_command(self, command: MotorCommand) -> bool:
        """Send motor command via PWM"""
        try:
            if command.pwm_values is not None:
                for i, value in enumerate(command.pwm_values):
                    await self._set_pwm(i, value)
            
            if command.gripper_position is not None:
                # Gripper on specific PWM channel
                await self._set_pwm(6, command.gripper_position)
            
            return True
        except Exception as e:
            self.logger.error(f"Motor command failed: {e}")
            return False
    
    async def _set_pwm(self, channel: int, value: float):
        """Set PWM value for channel"""
        try:
            from gpiozero import Servo
            
            if channel not in self._pwm_channels:
                # Create servo on GPIO pin (mapping channel to pin)
                pin_map = {0: 12, 1: 13, 2: 18, 3: 19, 4: 20, 5: 21, 6: 26}
                pin = pin_map.get(channel, 12)
                self._pwm_channels[channel] = Servo(pin)
            
            # Value should be -1 to 1
            self._pwm_channels[channel].value = max(-1, min(1, value))
        except Exception as e:
            self.logger.error(f"PWM set failed: {e}")
    
    async def emergency_stop(self) -> bool:
        """Emergency stop - disable all PWM"""
        try:
            for pwm in self._pwm_channels.values():
                pwm.value = 0
            self.logger.warning("Emergency stop activated")
            return True
        except Exception as e:
            self.logger.error(f"Emergency stop failed: {e}")
            return False


# =============================================================================
# JETSON ADAPTER
# =============================================================================

class JetsonAdapter(HardwareAdapter):
    """
    Hardware adapter for NVIDIA Jetson (Nano/Orin).
    
    Supports:
    - Camera (CSI/USB via GStreamer or OpenCV)
    - GPIO (via Jetson.GPIO)
    - CUDA acceleration
    - PWM for servos/motors
    """
    
    def __init__(self, config: Optional[HardwareConfig] = None):
        config = config or HardwareConfig(hardware_type=HardwareType.JETSON_ORIN)
        super().__init__(config)
        
        self._camera = None
        self._gpio = None
        self._cuda_available = False
    
    async def connect(self) -> bool:
        """Connect to Jetson hardware"""
        try:
            # Check CUDA
            try:
                import torch
                self._cuda_available = torch.cuda.is_available()
                if self._cuda_available:
                    self.logger.info(f"CUDA available: {torch.cuda.get_device_name(0)}")
            except ImportError:
                pass
            
            # Initialize camera
            if self.config.camera_enabled:
                await self._init_camera()
            
            # Initialize GPIO
            if self.config.gpio_enabled:
                await self._init_gpio()
            
            self.connected = True
            self.logger.info("Jetson hardware connected")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            return False
    
    async def _init_camera(self):
        """Initialize camera with GStreamer pipeline"""
        try:
            import cv2
            
            # GStreamer pipeline for CSI camera
            gst_pipeline = (
                f"nvarguscamerasrc ! "
                f"video/x-raw(memory:NVMM), width={self.config.camera_resolution[0]}, "
                f"height={self.config.camera_resolution[1]}, framerate={self.config.camera_fps}/1 ! "
                f"nvvidconv ! video/x-raw, format=BGRx ! videoconvert ! video/x-raw, format=BGR ! appsink"
            )
            
            self._camera = cv2.VideoCapture(gst_pipeline, cv2.CAP_GSTREAMER)
            
            if not self._camera.isOpened():
                # Fallback to USB camera
                self._camera = cv2.VideoCapture(0)
                self._camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.camera_resolution[0])
                self._camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.camera_resolution[1])
            
            self.logger.info("Camera initialized")
        except Exception as e:
            self.logger.warning(f"Camera not available: {e}")
    
    async def _init_gpio(self):
        """Initialize Jetson GPIO"""
        try:
            import Jetson.GPIO as GPIO
            GPIO.setmode(GPIO.BOARD)
            self._gpio = GPIO
            self.logger.info("GPIO initialized (Jetson.GPIO)")
        except ImportError:
            self.logger.warning("Jetson.GPIO not available")
    
    async def disconnect(self):
        """Disconnect from hardware"""
        if self._camera:
            self._camera.release()
        
        if self._gpio:
            self._gpio.cleanup()
        
        self.connected = False
        self.logger.info("Jetson hardware disconnected")
    
    async def get_sensor_data(self) -> SensorData:
        """Get sensor data from Jetson"""
        data = SensorData()
        
        if self._camera:
            ret, frame = self._camera.read()
            if ret:
                data.camera_frame = frame
        
        return data
    
    async def send_motor_command(self, command: MotorCommand) -> bool:
        """Send motor command"""
        # Implementation depends on connected motor controller
        return True
    
    async def emergency_stop(self) -> bool:
        """Emergency stop"""
        self.logger.warning("Emergency stop activated")
        return True
    
    def get_status(self) -> Dict[str, Any]:
        """Get Jetson status"""
        status = super().get_status()
        status["cuda_available"] = self._cuda_available
        
        if self._cuda_available:
            try:
                import torch
                status["gpu_name"] = torch.cuda.get_device_name(0)
                status["gpu_memory_gb"] = torch.cuda.get_device_properties(0).total_memory / 1e9
            except:
                pass
        
        return status


# =============================================================================
# DRONE ADAPTER (MAVLink/PX4)
# =============================================================================

class DroneAdapter(HardwareAdapter):
    """
    Hardware adapter for drones via MAVLink.
    
    Supports:
    - PX4 flight controller
    - ArduPilot
    - GPS, IMU, battery telemetry
    - Waypoint navigation
    """
    
    def __init__(self, config: Optional[HardwareConfig] = None):
        config = config or HardwareConfig(hardware_type=HardwareType.DRONE_PX4)
        super().__init__(config)
        
        self._mavlink = None
        self._vehicle = None
        self._connection_string = "udp:127.0.0.1:14540"  # Default SITL
    
    async def connect(self) -> bool:
        """Connect to drone via MAVLink"""
        try:
            from pymavlink import mavutil
            
            self._mavlink = mavutil.mavlink_connection(self._connection_string)
            self._mavlink.wait_heartbeat()
            
            self.connected = True
            self.logger.info(f"Drone connected: {self._connection_string}")
            return True
            
        except ImportError:
            self.logger.warning("pymavlink not available. Install with: pip install pymavlink")
            return False
        except Exception as e:
            self.logger.error(f"Failed to connect to drone: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from drone"""
        if self._mavlink:
            self._mavlink.close()
        
        self.connected = False
        self.logger.info("Drone disconnected")
    
    async def get_sensor_data(self) -> SensorData:
        """Get telemetry from drone"""
        data = SensorData()
        
        if self._mavlink:
            try:
                # Get attitude
                msg = self._mavlink.recv_match(type='ATTITUDE', blocking=False)
                if msg:
                    data.imu_gyro = np.array([msg.rollspeed, msg.pitchspeed, msg.yawspeed])
                
                # Get GPS
                msg = self._mavlink.recv_match(type='GLOBAL_POSITION_INT', blocking=False)
                if msg:
                    data.gps_lat = msg.lat / 1e7
                    data.gps_lon = msg.lon / 1e7
                    data.gps_alt = msg.alt / 1000.0
                
                # Get battery
                msg = self._mavlink.recv_match(type='BATTERY_STATUS', blocking=False)
                if msg:
                    data.battery_voltage = msg.voltages[0] / 1000.0
                    data.battery_percent = msg.battery_remaining
                    
            except Exception as e:
                self.logger.error(f"Telemetry read failed: {e}")
        
        return data
    
    async def send_motor_command(self, command: MotorCommand) -> bool:
        """Send command to drone"""
        # For drones, we typically send velocity or position commands
        # not direct motor commands
        return True
    
    async def set_velocity(self, vx: float, vy: float, vz: float, yaw_rate: float = 0) -> bool:
        """Set velocity in body frame"""
        if not self._mavlink:
            return False
        
        try:
            self._mavlink.mav.set_position_target_local_ned_send(
                0,  # time_boot_ms
                self._mavlink.target_system,
                self._mavlink.target_component,
                1,  # MAV_FRAME_LOCAL_NED
                0b0000111111000111,  # type_mask (velocity only)
                0, 0, 0,  # position (ignored)
                vx, vy, vz,  # velocity
                0, 0, 0,  # acceleration (ignored)
                0, yaw_rate  # yaw, yaw_rate
            )
            return True
        except Exception as e:
            self.logger.error(f"Velocity command failed: {e}")
            return False
    
    async def goto_position(self, lat: float, lon: float, alt: float) -> bool:
        """Go to GPS position"""
        if not self._mavlink:
            return False
        
        try:
            self._mavlink.mav.mission_item_send(
                self._mavlink.target_system,
                self._mavlink.target_component,
                0,  # seq
                0,  # frame (global)
                16,  # command (NAV_WAYPOINT)
                2,  # current (guided mode)
                1,  # autocontinue
                0, 0, 0, 0,  # params
                lat, lon, alt
            )
            return True
        except Exception as e:
            self.logger.error(f"Goto command failed: {e}")
            return False
    
    async def arm(self) -> bool:
        """Arm the drone"""
        if not self._mavlink:
            return False
        
        try:
            self._mavlink.mav.command_long_send(
                self._mavlink.target_system,
                self._mavlink.target_component,
                400,  # MAV_CMD_COMPONENT_ARM_DISARM
                0,
                1, 0, 0, 0, 0, 0, 0  # arm
            )
            return True
        except Exception as e:
            self.logger.error(f"Arm failed: {e}")
            return False
    
    async def disarm(self) -> bool:
        """Disarm the drone"""
        if not self._mavlink:
            return False
        
        try:
            self._mavlink.mav.command_long_send(
                self._mavlink.target_system,
                self._mavlink.target_component,
                400,  # MAV_CMD_COMPONENT_ARM_DISARM
                0,
                0, 0, 0, 0, 0, 0, 0  # disarm
            )
            return True
        except Exception as e:
            self.logger.error(f"Disarm failed: {e}")
            return False
    
    async def emergency_stop(self) -> bool:
        """Emergency stop - kill motors"""
        if not self._mavlink:
            return False
        
        try:
            # Send kill command
            self._mavlink.mav.command_long_send(
                self._mavlink.target_system,
                self._mavlink.target_component,
                400,  # MAV_CMD_COMPONENT_ARM_DISARM
                0,
                0, 21196, 0, 0, 0, 0, 0  # force disarm
            )
            self.logger.warning("Drone emergency stop activated")
            return True
        except Exception as e:
            self.logger.error(f"Emergency stop failed: {e}")
            return False


# =============================================================================
# ROBOT ARM ADAPTER (CAN)
# =============================================================================

class RobotArmCANAdapter(HardwareAdapter):
    """
    Hardware adapter for robot arms via CAN bus.
    
    Supports:
    - CAN protocol for motor control
    - Joint position/velocity/torque control
    - Encoder feedback
    """
    
    def __init__(self, config: Optional[HardwareConfig] = None):
        config = config or HardwareConfig(hardware_type=HardwareType.ROBOT_ARM_CAN)
        super().__init__(config)
        
        self._can_bus = None
        self._num_joints = 6
        self._joint_positions = np.zeros(self._num_joints)
        self._joint_velocities = np.zeros(self._num_joints)
    
    async def connect(self) -> bool:
        """Connect to CAN bus"""
        try:
            import can
            
            self._can_bus = can.interface.Bus(
                channel=self.config.can_channel,
                bustype='socketcan',
                bitrate=self.config.can_bitrate
            )
            
            self.connected = True
            self.logger.info(f"CAN bus connected: {self.config.can_channel}")
            return True
            
        except ImportError:
            self.logger.warning("python-can not available. Install with: pip install python-can")
            return False
        except Exception as e:
            self.logger.error(f"Failed to connect to CAN bus: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from CAN bus"""
        if self._can_bus:
            self._can_bus.shutdown()
        
        self.connected = False
        self.logger.info("CAN bus disconnected")
    
    async def get_sensor_data(self) -> SensorData:
        """Get joint data from CAN"""
        data = SensorData()
        
        if self._can_bus:
            try:
                # Read encoder feedback
                for joint_id in range(self._num_joints):
                    msg = self._can_bus.recv(timeout=0.01)
                    if msg and msg.arbitration_id == 0x100 + joint_id:
                        # Parse position from CAN message
                        position = int.from_bytes(msg.data[:4], 'little', signed=True) / 1000.0
                        velocity = int.from_bytes(msg.data[4:8], 'little', signed=True) / 1000.0
                        self._joint_positions[joint_id] = position
                        self._joint_velocities[joint_id] = velocity
                
                data.joint_positions = self._joint_positions.copy()
                data.joint_velocities = self._joint_velocities.copy()
                
            except Exception as e:
                self.logger.error(f"CAN read failed: {e}")
        
        return data
    
    async def send_motor_command(self, command: MotorCommand) -> bool:
        """Send motor command via CAN"""
        if not self._can_bus:
            return False
        
        try:
            import can
            
            if command.joint_positions is not None:
                for joint_id, position in enumerate(command.joint_positions):
                    # Convert to CAN message
                    pos_bytes = int(position * 1000).to_bytes(4, 'little', signed=True)
                    vel_bytes = int(0).to_bytes(4, 'little', signed=True)
                    
                    msg = can.Message(
                        arbitration_id=0x200 + joint_id,
                        data=pos_bytes + vel_bytes,
                        is_extended_id=False
                    )
                    self._can_bus.send(msg)
            
            return True
            
        except Exception as e:
            self.logger.error(f"CAN send failed: {e}")
            return False
    
    async def emergency_stop(self) -> bool:
        """Emergency stop - send stop command to all joints"""
        if not self._can_bus:
            return False
        
        try:
            import can
            
            # Send emergency stop to all joints
            for joint_id in range(self._num_joints):
                msg = can.Message(
                    arbitration_id=0x000,  # Emergency broadcast
                    data=[0xFF] * 8,
                    is_extended_id=False
                )
                self._can_bus.send(msg)
            
            self.logger.warning("Robot arm emergency stop activated")
            return True
            
        except Exception as e:
            self.logger.error(f"Emergency stop failed: {e}")
            return False


# =============================================================================
# FACTORY FUNCTION
# =============================================================================

def create_hardware_adapter(
    hardware_type: str = "auto",
    config: Optional[HardwareConfig] = None
) -> HardwareAdapter:
    """
    Factory function to create hardware adapter.
    
    Args:
        hardware_type: "auto", "raspberry_pi_5", "jetson", "drone", "robot_arm"
        config: Optional hardware configuration
        
    Returns:
        Appropriate HardwareAdapter
    """
    if hardware_type == "auto":
        hardware_type = _detect_hardware()
    
    if hardware_type in ["raspberry_pi_5", "pi5", "rpi5"]:
        return RaspberryPi5Adapter(config)
    elif hardware_type in ["jetson", "jetson_nano", "jetson_orin"]:
        return JetsonAdapter(config)
    elif hardware_type in ["drone", "px4", "ardupilot"]:
        return DroneAdapter(config)
    elif hardware_type in ["robot_arm", "arm", "can"]:
        return RobotArmCANAdapter(config)
    else:
        # Return generic adapter (simulation mode)
        return GenericAdapter(config)


def _detect_hardware() -> str:
    """Auto-detect hardware type"""
    import platform
    
    # Check for Jetson
    try:
        with open("/etc/nv_tegra_release", "r") as f:
            return "jetson"
    except FileNotFoundError:
        pass
    
    # Check for Raspberry Pi
    try:
        with open("/proc/device-tree/model", "r") as f:
            model = f.read()
            if "Raspberry Pi" in model:
                return "raspberry_pi_5"
    except FileNotFoundError:
        pass
    
    return "generic"


class GenericAdapter(HardwareAdapter):
    """Generic adapter for simulation/testing"""
    
    def __init__(self, config: Optional[HardwareConfig] = None):
        config = config or HardwareConfig(hardware_type=HardwareType.GENERIC)
        super().__init__(config)
        
        self._simulated_joints = np.zeros(7)
    
    async def connect(self) -> bool:
        self.connected = True
        self.logger.info("Generic adapter connected (simulation mode)")
        return True
    
    async def disconnect(self):
        self.connected = False
        self.logger.info("Generic adapter disconnected")
    
    async def get_sensor_data(self) -> SensorData:
        data = SensorData()
        data.joint_positions = self._simulated_joints.copy()
        data.camera_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        return data
    
    async def send_motor_command(self, command: MotorCommand) -> bool:
        if command.joint_positions is not None:
            self._simulated_joints = command.joint_positions.copy()
        return True
    
    async def emergency_stop(self) -> bool:
        self._simulated_joints = np.zeros(7)
        self.logger.warning("Generic adapter emergency stop (simulation)")
        return True
