#!/usr/bin/env python3
"""
NeuroLinux CAN Service

Systemd service that runs the configured CAN interface.
Reads configuration from /etc/neurolinux/can.conf
"""

import asyncio
import logging
import signal
import sys

from .can_manager import CANManager, CANConfig

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CANService:
    """CAN Bus service for systemd"""
    
    def __init__(self):
        self.manager = CANManager()
        self._running = False
        
    async def start(self):
        """Start the CAN service"""
        logger.info("Starting NeuroLinux CAN Service")
        logger.info(f"Configuration: {self.manager.config.interface_type}")
        
        if self.manager.config.interface_type == "none":
            logger.info("No CAN interface configured - exiting")
            return
            
        if await self.manager.start():
            self._running = True
            logger.info(f"CAN service started: {self.manager.get_status()}")
            
            # Keep running until stopped
            while self._running:
                await asyncio.sleep(1)
        else:
            logger.error("Failed to start CAN interface")
            sys.exit(1)
            
    async def stop(self):
        """Stop the CAN service"""
        logger.info("Stopping NeuroLinux CAN Service")
        self._running = False
        await self.manager.stop()
        

async def main():
    """Main entry point"""
    service = CANService()
    
    # Handle signals
    loop = asyncio.get_event_loop()
    
    def signal_handler():
        asyncio.create_task(service.stop())
        
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, signal_handler)
    
    await service.start()


if __name__ == "__main__":
    asyncio.run(main())
