"""
NeuroLinux CAN Bus Support

Unified CAN interface supporting multiple adapters:
- Arduino + MCP2515 CAN Shield (USB)
- Longan Labs Serial CAN v1.2 (UART)
- SocketCAN (native Linux)

Usage:
    from neurolinux.can import CANManager, CANConfig, CANInterfaceType
    
    # Interactive setup
    python -m neurolinux.can.can_manager setup
    
    # Programmatic usage
    manager = CANManager()
    await manager.start()
    await manager.send_nis(NISMessageID.HEARTBEAT, uptime_sec=1)
    await manager.stop()
"""

from .arduino_can_bridge import (
    ArduinoCANBridge,
    ArduinoCANConfig,
    CANMessage,
    NISMessageID,
)

from .longan_can_bridge import (
    LonganCANBridge,
    LonganCANConfig,
)

from .can_manager import (
    CANManager,
    CANConfig,
    CANInterfaceType,
)

__all__ = [
    # Manager
    'CANManager',
    'CANConfig', 
    'CANInterfaceType',
    # Arduino
    'ArduinoCANBridge',
    'ArduinoCANConfig',
    # Longan
    'LonganCANBridge',
    'LonganCANConfig',
    # Common
    'CANMessage',
    'NISMessageID',
]

__version__ = '1.0.0'
