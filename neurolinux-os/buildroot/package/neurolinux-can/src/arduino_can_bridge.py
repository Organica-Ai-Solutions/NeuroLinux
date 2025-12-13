#!/usr/bin/env python3
"""
NeuroLinux Arduino CAN Bridge

Bridges Arduino + MCP2515 CAN Shield to NeuroLinux via USB serial.
The Arduino runs firmware that speaks SLCAN protocol over USB.

This module provides:
- SLCAN protocol implementation for Arduino
- Integration with existing NIS Protocol CAN message IDs
- Automatic device detection and reconnection
"""

import asyncio
import logging
import serial
import serial.tools.list_ports
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass
from enum import IntEnum
import struct
import time

logger = logging.getLogger(__name__)


class NISMessageID(IntEnum):
    """NIS Protocol CAN Message IDs (from can_flight_agent.py)"""
    # System messages
    EMERGENCY_STOP = 0x000
    HEARTBEAT = 0x001
    ARM_COMMAND = 0x002
    
    # Sensor messages
    IMU_ACCEL = 0x100
    IMU_GYRO = 0x101
    IMU_RAW = 0x102
    GPS_POSITION = 0x110
    GPS_VELOCITY = 0x111
    BAROMETER = 0x120
    MAGNETOMETER = 0x121
    
    # Control messages
    MOTOR_COMMAND = 0x200
    ATTITUDE_COMMAND = 0x210
    POSITION_COMMAND = 0x220
    VELOCITY_COMMAND = 0x230
    
    # Status messages
    ESC_STATUS = 0x300
    BATTERY_STATUS = 0x310
    SAFETY_STATUS = 0x320
    
    # AI messages
    AI_INFERENCE = 0x400
    CONSCIOUSNESS_STATE = 0x410
    AGENT_COMMAND = 0x420


@dataclass
class CANMessage:
    """CAN message structure"""
    arbitration_id: int
    data: bytes
    is_extended: bool = False
    is_remote: bool = False
    timestamp: float = 0.0
    
    def __post_init__(self):
        if self.timestamp == 0.0:
            self.timestamp = time.time()


@dataclass 
class ArduinoCANConfig:
    """Arduino CAN Bridge configuration"""
    port: str = "/dev/ttyACM0"
    baudrate: int = 115200
    can_bitrate: int = 500000  # 500 kbps CAN bus speed
    auto_detect: bool = True
    reconnect_delay: float = 2.0
    arduino_vid: int = 0x2341  # Arduino vendor ID
    arduino_pid: int = 0x0043  # Arduino Uno product ID


class ArduinoCANBridge:
    """
    Arduino CAN Bridge for NeuroLinux
    
    Communicates with Arduino running SLCAN firmware via USB serial.
    Provides async send/receive for CAN messages.
    """
    
    # SLCAN commands
    SLCAN_OPEN = b'O\r'
    SLCAN_CLOSE = b'C\r'
    SLCAN_VERSION = b'V\r'
    SLCAN_SERIAL = b'N\r'
    
    # SLCAN speed codes (for MCP2515)
    SLCAN_SPEEDS = {
        10000: b'S0\r',
        20000: b'S1\r',
        50000: b'S2\r',
        100000: b'S3\r',
        125000: b'S4\r',
        250000: b'S5\r',
        500000: b'S6\r',
        800000: b'S7\r',
        1000000: b'S8\r',
    }
    
    def __init__(self, config: ArduinoCANConfig = None):
        self.config = config or ArduinoCANConfig()
        self.serial: Optional[serial.Serial] = None
        self._running = False
        self._connected = False
        self._rx_task: Optional[asyncio.Task] = None
        self._handlers: Dict[int, List[Callable]] = {}
        self._rx_buffer = b''
        
    async def connect(self) -> bool:
        """Connect to Arduino CAN bridge"""
        port = self.config.port
        
        # Auto-detect Arduino if enabled
        if self.config.auto_detect:
            detected = self._detect_arduino()
            if detected:
                port = detected
                logger.info(f"Auto-detected Arduino at {port}")
            else:
                logger.warning(f"Arduino not detected, using {port}")
        
        try:
            self.serial = serial.Serial(
                port=port,
                baudrate=self.config.baudrate,
                timeout=1.0,
                write_timeout=1.0
            )
            
            # Wait for Arduino to reset after serial connection
            await asyncio.sleep(2.0)
            
            # Flush buffers
            self.serial.reset_input_buffer()
            self.serial.reset_output_buffer()
            
            # Close any existing CAN connection
            self.serial.write(self.SLCAN_CLOSE)
            await asyncio.sleep(0.1)
            self.serial.reset_input_buffer()
            
            # Set CAN bitrate
            speed_cmd = self.SLCAN_SPEEDS.get(self.config.can_bitrate)
            if speed_cmd:
                self.serial.write(speed_cmd)
                await asyncio.sleep(0.1)
            else:
                logger.warning(f"Unknown CAN bitrate {self.config.can_bitrate}, using default")
            
            # Open CAN channel
            self.serial.write(self.SLCAN_OPEN)
            await asyncio.sleep(0.1)
            
            # Check for response
            response = self.serial.read(10)
            if b'\r' in response or len(response) == 0:
                # SLCAN typically just echoes or returns nothing on success
                self._connected = True
                self._running = True
                
                # Start receive task
                self._rx_task = asyncio.create_task(self._receive_loop())
                
                logger.info(f"Connected to Arduino CAN at {port}")
                return True
            else:
                logger.error(f"Unexpected response from Arduino: {response}")
                self.serial.close()
                return False
                
        except serial.SerialException as e:
            logger.error(f"Failed to connect to Arduino: {e}")
            return False
            
    async def disconnect(self):
        """Disconnect from Arduino CAN bridge"""
        self._running = False
        
        if self._rx_task:
            self._rx_task.cancel()
            try:
                await self._rx_task
            except asyncio.CancelledError:
                pass
        
        if self.serial and self.serial.is_open:
            try:
                self.serial.write(self.SLCAN_CLOSE)
                await asyncio.sleep(0.1)
                self.serial.close()
            except:
                pass
                
        self._connected = False
        logger.info("Disconnected from Arduino CAN")
        
    def _detect_arduino(self) -> Optional[str]:
        """Auto-detect Arduino USB port"""
        ports = serial.tools.list_ports.comports()
        
        for port in ports:
            # Check for Arduino VID/PID
            if port.vid == self.config.arduino_vid and port.pid == self.config.arduino_pid:
                return port.device
            # Also check for common Arduino descriptions
            if port.description and 'arduino' in port.description.lower():
                return port.device
            # Check for ttyACM devices (common on Linux)
            if 'ttyACM' in port.device:
                return port.device
                
        return None
        
    async def send(self, msg: CANMessage) -> bool:
        """Send a CAN message via Arduino"""
        if not self._connected or not self.serial:
            return False
            
        try:
            # Build SLCAN frame
            # Format: tIIILDD... for standard frame
            #         TIIIIIIIILDD... for extended frame
            
            if msg.is_extended:
                # Extended frame: T + 8 hex ID + length + data
                frame = f"T{msg.arbitration_id:08X}{len(msg.data):01X}"
            else:
                # Standard frame: t + 3 hex ID + length + data
                frame = f"t{msg.arbitration_id:03X}{len(msg.data):01X}"
            
            # Add data bytes
            for byte in msg.data:
                frame += f"{byte:02X}"
            
            frame += "\r"
            
            self.serial.write(frame.encode('ascii'))
            return True
            
        except Exception as e:
            logger.error(f"Failed to send CAN message: {e}")
            return False
            
    async def send_nis(self, msg_id: NISMessageID, **kwargs) -> bool:
        """Send a NIS Protocol CAN message"""
        data = self._encode_nis_message(msg_id, kwargs)
        msg = CANMessage(arbitration_id=int(msg_id), data=data)
        return await self.send(msg)
        
    def _encode_nis_message(self, msg_id: NISMessageID, params: Dict[str, Any]) -> bytes:
        """Encode NIS message parameters to CAN data bytes"""
        # Simple encoding based on message type
        if msg_id == NISMessageID.HEARTBEAT:
            return struct.pack('<BBBB', 
                params.get('uptime_sec', 0) & 0xFF,
                params.get('health', 0),
                params.get('mode', 0),
                params.get('vendor_status', 0)
            )
        elif msg_id == NISMessageID.MOTOR_COMMAND:
            return struct.pack('<HHHH',
                int(params.get('motor1', 0) * 1000),
                int(params.get('motor2', 0) * 1000),
                int(params.get('motor3', 0) * 1000),
                int(params.get('motor4', 0) * 1000)
            )
        elif msg_id == NISMessageID.ARM_COMMAND:
            return struct.pack('<BB',
                params.get('armed', 0),
                params.get('flags', 0)
            )
        elif msg_id == NISMessageID.EMERGENCY_STOP:
            return struct.pack('<BB',
                params.get('stop_type', 0),
                params.get('reason', 0)
            )
        else:
            # Generic: pack kwargs as bytes
            return bytes(list(params.values())[:8])
            
    def register_handler(self, msg_id: int, handler: Callable[[CANMessage], None]):
        """Register a handler for a specific CAN message ID"""
        if msg_id not in self._handlers:
            self._handlers[msg_id] = []
        self._handlers[msg_id].append(handler)
        
    def unregister_handler(self, msg_id: int, handler: Callable[[CANMessage], None]):
        """Unregister a handler"""
        if msg_id in self._handlers:
            self._handlers[msg_id].remove(handler)
            
    async def _receive_loop(self):
        """Background task to receive CAN messages"""
        while self._running:
            try:
                if self.serial and self.serial.in_waiting > 0:
                    data = self.serial.read(self.serial.in_waiting)
                    self._rx_buffer += data
                    
                    # Process complete frames
                    while b'\r' in self._rx_buffer:
                        frame, self._rx_buffer = self._rx_buffer.split(b'\r', 1)
                        msg = self._parse_slcan_frame(frame)
                        if msg:
                            self._dispatch_message(msg)
                            
                await asyncio.sleep(0.001)  # 1ms poll interval
                
            except Exception as e:
                logger.error(f"Receive loop error: {e}")
                await asyncio.sleep(0.1)
                
    def _parse_slcan_frame(self, frame: bytes) -> Optional[CANMessage]:
        """Parse SLCAN frame to CANMessage"""
        try:
            frame_str = frame.decode('ascii').strip()
            if not frame_str:
                return None
                
            if frame_str[0] == 't':
                # Standard frame
                arb_id = int(frame_str[1:4], 16)
                dlc = int(frame_str[4], 16)
                data = bytes.fromhex(frame_str[5:5+dlc*2])
                return CANMessage(arbitration_id=arb_id, data=data, is_extended=False)
                
            elif frame_str[0] == 'T':
                # Extended frame
                arb_id = int(frame_str[1:9], 16)
                dlc = int(frame_str[9], 16)
                data = bytes.fromhex(frame_str[10:10+dlc*2])
                return CANMessage(arbitration_id=arb_id, data=data, is_extended=True)
                
            elif frame_str[0] == 'r':
                # Standard remote frame
                arb_id = int(frame_str[1:4], 16)
                return CANMessage(arbitration_id=arb_id, data=b'', is_remote=True)
                
            elif frame_str[0] == 'R':
                # Extended remote frame
                arb_id = int(frame_str[1:9], 16)
                return CANMessage(arbitration_id=arb_id, data=b'', is_extended=True, is_remote=True)
                
        except Exception as e:
            logger.debug(f"Failed to parse SLCAN frame: {frame} - {e}")
            
        return None
        
    def _dispatch_message(self, msg: CANMessage):
        """Dispatch received message to handlers"""
        handlers = self._handlers.get(msg.arbitration_id, [])
        handlers += self._handlers.get(-1, [])  # Wildcard handlers
        
        for handler in handlers:
            try:
                handler(msg)
            except Exception as e:
                logger.error(f"Handler error for msg {msg.arbitration_id}: {e}")
                
    @property
    def is_connected(self) -> bool:
        return self._connected
        
    def get_status(self) -> Dict[str, Any]:
        """Get bridge status"""
        return {
            "connected": self._connected,
            "port": self.config.port,
            "can_bitrate": self.config.can_bitrate,
            "handlers_registered": len(self._handlers),
        }


# ==================== Standalone Testing ====================

async def main():
    """Test Arduino CAN Bridge"""
    logging.basicConfig(level=logging.INFO)
    
    config = ArduinoCANConfig(
        port="/dev/ttyACM0",
        can_bitrate=500000,
        auto_detect=True
    )
    
    bridge = ArduinoCANBridge(config)
    
    # Message handler
    def on_message(msg: CANMessage):
        print(f"RX: ID=0x{msg.arbitration_id:03X} Data={msg.data.hex()}")
    
    # Register wildcard handler
    bridge.register_handler(-1, on_message)
    
    if await bridge.connect():
        print(f"Status: {bridge.get_status()}")
        
        # Send test heartbeat
        await bridge.send_nis(NISMessageID.HEARTBEAT, uptime_sec=1, health=0, mode=0)
        print("Sent heartbeat")
        
        # Wait and receive
        print("Listening for CAN messages (Ctrl+C to stop)...")
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            pass
            
        await bridge.disconnect()
    else:
        print("Failed to connect")


if __name__ == "__main__":
    asyncio.run(main())
