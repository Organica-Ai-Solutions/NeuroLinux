#!/usr/bin/env python3
"""
NeuroLinux Longan Serial CAN Bridge

Bridges Longan Labs Serial CAN Bus v1.2 to NeuroLinux via UART.
The Longan module speaks SLCAN protocol natively.

This module provides:
- SLCAN protocol implementation for Longan Serial CAN
- Integration with existing NIS Protocol CAN message IDs
- UART configuration for Raspberry Pi GPIO

Hardware Connection (Pi 5 GPIO):
  Longan VCC  -> Pi Pin 2 or 4 (5V)
  Longan GND  -> Pi Pin 6 (GND)
  Longan TX   -> Pi Pin 10 (GPIO15 / RX)
  Longan RX   -> Pi Pin 8  (GPIO14 / TX)
"""

import asyncio
import logging
import serial
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass
import time

# Import shared types from arduino bridge
from .arduino_can_bridge import CANMessage, NISMessageID

logger = logging.getLogger(__name__)


@dataclass
class LonganCANConfig:
    """Longan Serial CAN configuration"""
    port: str = "/dev/serial0"  # Pi UART
    baudrate: int = 115200      # Longan default
    can_bitrate: int = 500000   # 500 kbps CAN bus speed
    reconnect_delay: float = 2.0


class LonganCANBridge:
    """
    Longan Labs Serial CAN Bridge for NeuroLinux
    
    Communicates with Longan Serial CAN v1.2 module via UART.
    Uses SLCAN protocol (same as Arduino bridge).
    
    Key differences from Arduino:
    - Connected via Pi UART (GPIO14/15) not USB
    - No auto-detection (fixed port)
    - Module has built-in CAN transceiver
    """
    
    # SLCAN commands (same as Arduino)
    SLCAN_OPEN = b'O\r'
    SLCAN_CLOSE = b'C\r'
    SLCAN_VERSION = b'V\r'
    SLCAN_SERIAL = b'N\r'
    
    # SLCAN speed codes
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
    
    def __init__(self, config: LonganCANConfig = None):
        self.config = config or LonganCANConfig()
        self.serial: Optional[serial.Serial] = None
        self._running = False
        self._connected = False
        self._rx_task: Optional[asyncio.Task] = None
        self._handlers: Dict[int, List[Callable]] = {}
        self._rx_buffer = b''
        
    async def connect(self) -> bool:
        """Connect to Longan CAN module"""
        try:
            # Check if UART is available
            import os
            if not os.path.exists(self.config.port):
                # Try alternate UART paths
                alt_ports = ["/dev/ttyAMA0", "/dev/ttyS0", "/dev/serial0"]
                for alt in alt_ports:
                    if os.path.exists(alt):
                        logger.info(f"Using alternate UART: {alt}")
                        self.config.port = alt
                        break
                else:
                    logger.error(f"UART port not found: {self.config.port}")
                    return False
            
            self.serial = serial.Serial(
                port=self.config.port,
                baudrate=self.config.baudrate,
                timeout=1.0,
                write_timeout=1.0
            )
            
            # Longan doesn't reset like Arduino, just flush
            await asyncio.sleep(0.5)
            self.serial.reset_input_buffer()
            self.serial.reset_output_buffer()
            
            # Close any existing CAN connection
            self.serial.write(self.SLCAN_CLOSE)
            await asyncio.sleep(0.1)
            self.serial.reset_input_buffer()
            
            # Get version to verify communication
            self.serial.write(self.SLCAN_VERSION)
            await asyncio.sleep(0.2)
            response = self.serial.read(20)
            
            if not response:
                logger.warning("No response from Longan module - may still work")
            else:
                logger.info(f"Longan version: {response.decode('ascii', errors='ignore').strip()}")
            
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
            
            self._connected = True
            self._running = True
            
            # Start receive task
            self._rx_task = asyncio.create_task(self._receive_loop())
            
            logger.info(f"Connected to Longan CAN at {self.config.port}")
            return True
            
        except serial.SerialException as e:
            logger.error(f"Failed to connect to Longan: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to Longan: {e}")
            return False
            
    async def disconnect(self):
        """Disconnect from Longan CAN module"""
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
        logger.info("Disconnected from Longan CAN")
        
    async def send(self, msg: CANMessage) -> bool:
        """Send a CAN message via Longan"""
        if not self._connected or not self.serial:
            return False
            
        try:
            # Build SLCAN frame (same format as Arduino)
            if msg.is_extended:
                frame = f"T{msg.arbitration_id:08X}{len(msg.data):01X}"
            else:
                frame = f"t{msg.arbitration_id:03X}{len(msg.data):01X}"
            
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
        # Reuse encoding from arduino bridge
        from .arduino_can_bridge import ArduinoCANBridge
        data = ArduinoCANBridge._encode_nis_message(None, msg_id, kwargs)
        msg = CANMessage(arbitration_id=int(msg_id), data=data)
        return await self.send(msg)
        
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
                arb_id = int(frame_str[1:4], 16)
                dlc = int(frame_str[4], 16)
                data = bytes.fromhex(frame_str[5:5+dlc*2])
                return CANMessage(arbitration_id=arb_id, data=data, is_extended=False)
                
            elif frame_str[0] == 'T':
                arb_id = int(frame_str[1:9], 16)
                dlc = int(frame_str[9], 16)
                data = bytes.fromhex(frame_str[10:10+dlc*2])
                return CANMessage(arbitration_id=arb_id, data=data, is_extended=True)
                
            elif frame_str[0] == 'r':
                arb_id = int(frame_str[1:4], 16)
                return CANMessage(arbitration_id=arb_id, data=b'', is_remote=True)
                
            elif frame_str[0] == 'R':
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
            "type": "longan",
            "connected": self._connected,
            "port": self.config.port,
            "can_bitrate": self.config.can_bitrate,
            "handlers_registered": len(self._handlers),
        }


# ==================== Standalone Testing ====================

async def main():
    """Test Longan CAN Bridge"""
    logging.basicConfig(level=logging.INFO)
    
    config = LonganCANConfig(
        port="/dev/serial0",
        can_bitrate=500000
    )
    
    bridge = LonganCANBridge(config)
    
    # Message handler
    def on_message(msg: CANMessage):
        print(f"RX: ID=0x{msg.arbitration_id:03X} Data={msg.data.hex()}")
    
    bridge.register_handler(-1, on_message)
    
    if await bridge.connect():
        print(f"Status: {bridge.get_status()}")
        
        # Send test heartbeat
        await bridge.send_nis(NISMessageID.HEARTBEAT, uptime_sec=1, health=0, mode=0)
        print("Sent heartbeat")
        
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
