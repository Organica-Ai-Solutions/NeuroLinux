#!/usr/bin/env python3
"""
NeuroLinux CAN Manager

Unified CAN interface manager that supports multiple CAN adapters:
- Arduino + MCP2515 CAN Shield (USB serial, SLCAN)
- Longan Labs Serial CAN v1.2 (UART serial, SLCAN)
- SocketCAN (native Linux CAN, for MCP2515 SPI or other)

Only one interface runs at a time. Configuration stored in /etc/neurolinux/can.conf
"""

import asyncio
import logging
import os
import json
from pathlib import Path
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, asdict
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

# Configuration file path
CAN_CONFIG_PATH = Path("/etc/neurolinux/can.conf")
CAN_CONFIG_PATH_DEV = Path.home() / ".config/neurolinux/can.conf"


class CANInterfaceType(str, Enum):
    """Supported CAN interface types"""
    NONE = "none"
    ARDUINO = "arduino"      # Arduino + MCP2515 CAN Shield via USB
    LONGAN = "longan"        # Longan Labs Serial CAN v1.2 via UART
    SOCKETCAN = "socketcan"  # Native Linux SocketCAN (can0, vcan0, etc.)
    SLCAN = "slcan"          # Generic SLCAN via slcand


@dataclass
class CANConfig:
    """CAN interface configuration"""
    interface_type: str = "none"
    
    # Arduino settings
    arduino_port: str = "/dev/ttyACM0"
    arduino_baudrate: int = 115200
    arduino_auto_detect: bool = True
    
    # Longan settings
    longan_port: str = "/dev/serial0"
    longan_baudrate: int = 115200
    
    # SocketCAN settings
    socketcan_interface: str = "can0"
    
    # Common CAN settings
    can_bitrate: int = 500000  # 500 kbps
    
    def save(self, path: Path = None):
        """Save configuration to file"""
        path = path or self._get_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, 'w') as f:
            json.dump(asdict(self), f, indent=2)
        logger.info(f"Saved CAN config to {path}")
        
    @classmethod
    def load(cls, path: Path = None) -> 'CANConfig':
        """Load configuration from file"""
        path = path or cls._get_config_path()
        if path.exists():
            with open(path, 'r') as f:
                data = json.load(f)
            return cls(**data)
        return cls()
    
    @staticmethod
    def _get_config_path() -> Path:
        """Get config path (system or user)"""
        if CAN_CONFIG_PATH.parent.exists() or os.geteuid() == 0:
            return CAN_CONFIG_PATH
        return CAN_CONFIG_PATH_DEV


# Import interface implementations
from .arduino_can_bridge import ArduinoCANBridge, ArduinoCANConfig, CANMessage, NISMessageID
from .longan_can_bridge import LonganCANBridge, LonganCANConfig


class CANInterface(ABC):
    """Abstract base class for CAN interfaces"""
    
    @abstractmethod
    async def connect(self) -> bool:
        pass
    
    @abstractmethod
    async def disconnect(self):
        pass
    
    @abstractmethod
    async def send(self, msg: CANMessage) -> bool:
        pass
    
    @abstractmethod
    def register_handler(self, msg_id: int, handler: Callable):
        pass
    
    @abstractmethod
    def get_status(self) -> Dict[str, Any]:
        pass
    
    @property
    @abstractmethod
    def is_connected(self) -> bool:
        pass


class CANManager:
    """
    NeuroLinux CAN Manager
    
    Manages CAN interface selection and provides unified API.
    Only one interface is active at a time.
    """
    
    def __init__(self, config: CANConfig = None):
        self.config = config or CANConfig.load()
        self._interface: Optional[CANInterface] = None
        self._interface_type: CANInterfaceType = CANInterfaceType.NONE
        
    async def start(self) -> bool:
        """Start the configured CAN interface"""
        interface_type = CANInterfaceType(self.config.interface_type)
        
        if interface_type == CANInterfaceType.NONE:
            logger.info("No CAN interface configured")
            return True
            
        elif interface_type == CANInterfaceType.ARDUINO:
            return await self._start_arduino()
            
        elif interface_type == CANInterfaceType.LONGAN:
            return await self._start_longan()
            
        elif interface_type == CANInterfaceType.SOCKETCAN:
            return await self._start_socketcan()
            
        else:
            logger.error(f"Unknown interface type: {interface_type}")
            return False
            
    async def stop(self):
        """Stop the current CAN interface"""
        if self._interface:
            await self._interface.disconnect()
            self._interface = None
            self._interface_type = CANInterfaceType.NONE
            
    async def switch_interface(self, interface_type: CANInterfaceType) -> bool:
        """Switch to a different CAN interface"""
        await self.stop()
        self.config.interface_type = interface_type.value
        self.config.save()
        return await self.start()
        
    async def _start_arduino(self) -> bool:
        """Start Arduino CAN interface"""
        config = ArduinoCANConfig(
            port=self.config.arduino_port,
            baudrate=self.config.arduino_baudrate,
            can_bitrate=self.config.can_bitrate,
            auto_detect=self.config.arduino_auto_detect
        )
        bridge = ArduinoCANBridge(config)
        
        if await bridge.connect():
            self._interface = bridge
            self._interface_type = CANInterfaceType.ARDUINO
            logger.info("Arduino CAN interface started")
            return True
        return False
        
    async def _start_longan(self) -> bool:
        """Start Longan CAN interface"""
        config = LonganCANConfig(
            port=self.config.longan_port,
            baudrate=self.config.longan_baudrate,
            can_bitrate=self.config.can_bitrate
        )
        bridge = LonganCANBridge(config)
        
        if await bridge.connect():
            self._interface = bridge
            self._interface_type = CANInterfaceType.LONGAN
            logger.info("Longan CAN interface started")
            return True
        return False
        
    async def _start_socketcan(self) -> bool:
        """Start SocketCAN interface"""
        # SocketCAN uses slcand or native kernel driver
        # For now, we'll use the existing setup-serial-can.sh approach
        logger.warning("SocketCAN not yet implemented in Python - use slcand")
        return False
        
    async def send(self, msg: CANMessage) -> bool:
        """Send a CAN message"""
        if self._interface:
            return await self._interface.send(msg)
        return False
        
    async def send_nis(self, msg_id: NISMessageID, **kwargs) -> bool:
        """Send a NIS Protocol message"""
        if self._interface and hasattr(self._interface, 'send_nis'):
            return await self._interface.send_nis(msg_id, **kwargs)
        return False
        
    def register_handler(self, msg_id: int, handler: Callable):
        """Register a message handler"""
        if self._interface:
            self._interface.register_handler(msg_id, handler)
            
    def get_status(self) -> Dict[str, Any]:
        """Get manager and interface status"""
        status = {
            "configured_interface": self.config.interface_type,
            "active_interface": self._interface_type.value,
            "connected": False,
        }
        
        if self._interface:
            status.update(self._interface.get_status())
            status["connected"] = self._interface.is_connected
            
        return status
        
    @property
    def is_connected(self) -> bool:
        return self._interface is not None and self._interface.is_connected
        
    @staticmethod
    def detect_available_interfaces() -> Dict[str, bool]:
        """Detect which CAN interfaces are available"""
        import serial.tools.list_ports
        
        available = {
            "arduino": False,
            "longan": False,
            "socketcan": False,
        }
        
        # Check for Arduino
        for port in serial.tools.list_ports.comports():
            if port.vid == 0x2341:  # Arduino VID
                available["arduino"] = True
            if 'ttyACM' in port.device:
                available["arduino"] = True
                
        # Check for Longan (UART)
        if Path("/dev/serial0").exists() or Path("/dev/ttyAMA0").exists():
            available["longan"] = True
            
        # Check for SocketCAN
        if Path("/sys/class/net/can0").exists():
            available["socketcan"] = True
        if Path("/sys/class/net/vcan0").exists():
            available["socketcan"] = True
            
        return available


# ==================== CLI Interface ====================

def print_menu():
    """Print CAN configuration menu"""
    print("\n" + "="*60)
    print("           NeuroLinux CAN Interface Configuration")
    print("="*60)
    
    
async def interactive_setup():
    """Interactive CAN interface setup"""
    print_menu()
    
    # Detect available interfaces
    print("\nDetecting available CAN interfaces...")
    available = CANManager.detect_available_interfaces()
    
    print("\nAvailable interfaces:")
    print(f"  [1] Arduino + CAN Shield (USB)  {'✓ DETECTED' if available['arduino'] else '✗ Not found'}")
    print(f"  [2] Longan Serial CAN (UART)    {'✓ DETECTED' if available['longan'] else '✗ Not found'}")
    print(f"  [3] SocketCAN (can0)            {'✓ DETECTED' if available['socketcan'] else '✗ Not found'}")
    print(f"  [0] None (disable CAN)")
    
    # Load current config
    config = CANConfig.load()
    print(f"\nCurrent configuration: {config.interface_type}")
    
    # Get user choice
    choice = input("\nSelect interface [0-3]: ").strip()
    
    interface_map = {
        '0': CANInterfaceType.NONE,
        '1': CANInterfaceType.ARDUINO,
        '2': CANInterfaceType.LONGAN,
        '3': CANInterfaceType.SOCKETCAN,
    }
    
    if choice not in interface_map:
        print("Invalid choice")
        return
        
    selected = interface_map[choice]
    config.interface_type = selected.value
    
    # Additional configuration based on type
    if selected == CANInterfaceType.ARDUINO:
        port = input(f"Arduino port [{config.arduino_port}]: ").strip()
        if port:
            config.arduino_port = port
            
    elif selected == CANInterfaceType.LONGAN:
        port = input(f"Longan port [{config.longan_port}]: ").strip()
        if port:
            config.longan_port = port
            
    elif selected == CANInterfaceType.SOCKETCAN:
        iface = input(f"SocketCAN interface [{config.socketcan_interface}]: ").strip()
        if iface:
            config.socketcan_interface = iface
    
    # CAN bitrate
    if selected != CANInterfaceType.NONE:
        bitrate = input(f"CAN bitrate [{config.can_bitrate}]: ").strip()
        if bitrate:
            config.can_bitrate = int(bitrate)
    
    # Save config
    config.save()
    print(f"\n✓ Configuration saved: {selected.value}")
    
    # Test connection
    if selected != CANInterfaceType.NONE:
        test = input("\nTest connection now? [y/N]: ").strip().lower()
        if test == 'y':
            manager = CANManager(config)
            print("Connecting...")
            if await manager.start():
                print(f"✓ Connected! Status: {manager.get_status()}")
                await manager.stop()
            else:
                print("✗ Connection failed")


async def main():
    """CLI entry point"""
    import sys
    
    if len(sys.argv) > 1:
        cmd = sys.argv[1]
        
        if cmd == "setup":
            await interactive_setup()
            
        elif cmd == "status":
            manager = CANManager()
            await manager.start()
            print(json.dumps(manager.get_status(), indent=2))
            await manager.stop()
            
        elif cmd == "detect":
            available = CANManager.detect_available_interfaces()
            print(json.dumps(available, indent=2))
            
        else:
            print(f"Unknown command: {cmd}")
            print("Usage: can_manager.py [setup|status|detect]")
    else:
        await interactive_setup()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
