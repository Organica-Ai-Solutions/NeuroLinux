#!/usr/bin/env python3
"""
NIS Protocol Integration Bridge for NeuroLinux

This module provides integration between NIS Protocol and NeuroLinux components:
- NeuroGrid (distributed mesh network)
- NeuroHub (cloud controller)
- NeuroStore (package registry)

Author: NeuroLinux Team
Version: 0.4.0
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import aiohttp
import zmq
import zmq.asyncio

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("nis_neurolinux_bridge.log"),
    ],
)
logger = logging.getLogger("nis_bridge")


class NISNeuroLinuxBridge:
    """Bridge between NIS Protocol and NeuroLinux components."""

    def __init__(self, config_path: str):
        """Initialize the bridge with configuration."""
        self.config = self._load_config(config_path)
        self.context = zmq.asyncio.Context()
        self.running = False
        self.neurogrid_client = None
        self.neurohub_client = None
        self.nis_protocol_client = None
        
        # Set log level from config
        log_level = self.config.get("system", {}).get("log_level", "info").upper()
        logger.setLevel(getattr(logging, log_level))
        
        logger.info(f"NIS NeuroLinux Bridge initialized with config from {config_path}")

    def _load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from YAML file with environment variable interpolation."""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        with open(config_path, "r") as f:
            # Load YAML with environment variable interpolation
            config_str = f.read()
            for key, value in os.environ.items():
                placeholder = f"${{{key}}}"
                if placeholder in config_str:
                    config_str = config_str.replace(placeholder, value)
            
            config = yaml.safe_load(config_str)
            return config

    async def initialize(self) -> None:
        """Initialize connections to all components."""
        logger.info("Initializing NIS NeuroLinux Bridge...")
        
        # Initialize NeuroGrid client
        neurogrid_config = self.config.get("neurogrid", {}).get("connection", {})
        self.neurogrid_client = await self._init_neurogrid_client(
            neurogrid_config.get("url", "http://localhost:8001"),
            neurogrid_config.get("api_key", "")
        )
        
        # Initialize NeuroHub client
        neurohub_config = self.config.get("neurohub", {}).get("connection", {})
        self.neurohub_client = await self._init_neurohub_client(
            neurohub_config.get("url", "http://localhost:8000"),
            neurohub_config.get("api_key", "")
        )
        
        # Initialize NIS Protocol client
        self.nis_protocol_client = await self._init_nis_protocol_client()
        
        logger.info("NIS NeuroLinux Bridge initialization complete")

    async def _init_neurogrid_client(self, url: str, api_key: str) -> Any:
        """Initialize connection to NeuroGrid."""
        logger.info(f"Connecting to NeuroGrid at {url}")
        try:
            # Create ZMQ REQ socket for NeuroGrid
            socket = self.context.socket(zmq.REQ)
            socket.connect(f"tcp://{url.replace('http://', '')}")
            
            # Test connection
            socket.send_json({
                "action": "ping",
                "api_key": api_key
            })
            response = await socket.recv_json()
            
            if response.get("status") == "ok":
                logger.info("Successfully connected to NeuroGrid")
                return socket
            else:
                logger.warning(f"NeuroGrid connection test failed: {response}")
                return None
        except Exception as e:
            logger.error(f"Failed to connect to NeuroGrid: {e}")
            return None

    async def _init_neurohub_client(self, url: str, api_key: str) -> Any:
        """Initialize connection to NeuroHub."""
        logger.info(f"Connecting to NeuroHub at {url}")
        try:
            session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {api_key}"})
            async with session.get(f"{url}/health") as response:
                if response.status == 200:
                    logger.info("Successfully connected to NeuroHub")
                    return session
                else:
                    logger.warning(f"NeuroHub connection test failed: {await response.text()}")
                    await session.close()
                    return None
        except Exception as e:
            logger.error(f"Failed to connect to NeuroHub: {e}")
            return None

    async def _init_nis_protocol_client(self) -> Any:
        """Initialize NIS Protocol client."""
        logger.info("Initializing NIS Protocol client")
        try:
            # Import NIS Protocol modules
            sys.path.append(os.path.dirname(os.path.abspath(__file__)))
            
            # Try to import from different possible locations
            try:
                from src.core.agent_orchestrator import AgentOrchestrator
                logger.info("Imported AgentOrchestrator from src.core")
            except ImportError:
                try:
                    from nis_protocol.core.platform import NISPlatform
                    logger.info("Imported NISPlatform from nis_protocol.core")
                except ImportError:
                    logger.error("Failed to import NIS Protocol modules")
                    return None
            
            # Initialize NIS Protocol
            try:
                # Try AgentOrchestrator first
                client = AgentOrchestrator(
                    config=self.config.get("nis_protocol", {}),
                    name="neurolinux-bridge"
                )
                logger.info("Initialized AgentOrchestrator")
            except NameError:
                # Fall back to NISPlatform
                client = NISPlatform(
                    config=self.config.get("nis_protocol", {}),
                    name="neurolinux-bridge"
                )
                logger.info("Initialized NISPlatform")
            
            return client
        except Exception as e:
            logger.error(f"Failed to initialize NIS Protocol client: {e}")
            return None

    async def start(self) -> None:
        """Start the bridge."""
        logger.info("Starting NIS NeuroLinux Bridge...")
        self.running = True
        
        # Register with NeuroHub
        await self._register_with_neurohub()
        
        # Start message processing
        await asyncio.gather(
            self._process_neurogrid_messages(),
            self._process_neurohub_messages(),
            self._send_telemetry()
        )

    async def stop(self) -> None:
        """Stop the bridge."""
        logger.info("Stopping NIS NeuroLinux Bridge...")
        self.running = False
        
        # Close connections
        if self.neurohub_client:
            await self.neurohub_client.close()
        
        # Clean up ZMQ context
        self.context.destroy()
        
        logger.info("NIS NeuroLinux Bridge stopped")

    async def _register_with_neurohub(self) -> None:
        """Register this device with NeuroHub."""
        if not self.neurohub_client:
            logger.warning("Cannot register with NeuroHub: client not initialized")
            return
        
        device_config = self.config.get("neurohub", {}).get("device", {})
        device_id = device_config.get("id", f"nis-device-{int(time.time())}")
        device_name = device_config.get("name", "NIS Protocol Device")
        device_type = device_config.get("type", "edge_device")
        
        try:
            async with self.neurohub_client.post(
                f"{self.config['neurohub']['connection']['url']}/api/devices",
                json={
                    "id": device_id,
                    "name": device_name,
                    "device_type": device_type,
                    "status": "online"
                }
            ) as response:
                if response.status in (200, 201):
                    logger.info(f"Successfully registered with NeuroHub as {device_name} ({device_id})")
                else:
                    logger.warning(f"Failed to register with NeuroHub: {await response.text()}")
        except Exception as e:
            logger.error(f"Error registering with NeuroHub: {e}")

    async def _process_neurogrid_messages(self) -> None:
        """Process messages from NeuroGrid."""
        if not self.neurogrid_client:
            logger.warning("Cannot process NeuroGrid messages: client not initialized")
            return
        
        logger.info("Starting NeuroGrid message processor")
        
        while self.running:
            try:
                # Poll for messages with timeout
                if await self.neurogrid_client.poll(timeout=1000):
                    message = await self.neurogrid_client.recv_json()
                    logger.debug(f"Received message from NeuroGrid: {message}")
                    
                    # Process message
                    response = await self._handle_neurogrid_message(message)
                    
                    # Send response
                    await self.neurogrid_client.send_json(response)
                else:
                    await asyncio.sleep(0.1)
            except Exception as e:
                logger.error(f"Error processing NeuroGrid message: {e}")
                await asyncio.sleep(1)

    async def _handle_neurogrid_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle a message from NeuroGrid."""
        action = message.get("action", "")
        
        if action == "ping":
            return {"status": "ok", "message": "pong"}
        
        elif action == "process":
            # Process request using NIS Protocol
            if self.nis_protocol_client:
                try:
                    result = await self.nis_protocol_client.process(message.get("data", {}))
                    return {"status": "ok", "result": result}
                except Exception as e:
                    logger.error(f"Error processing request: {e}")
                    return {"status": "error", "message": str(e)}
            else:
                return {"status": "error", "message": "NIS Protocol client not initialized"}
        
        else:
            return {"status": "error", "message": f"Unknown action: {action}"}

    async def _process_neurohub_messages(self) -> None:
        """Process messages from NeuroHub."""
        if not self.neurohub_client:
            logger.warning("Cannot process NeuroHub messages: client not initialized")
            return
        
        logger.info("Starting NeuroHub message processor")
        
        # Set up WebSocket connection for real-time messages
        neurohub_url = self.config["neurohub"]["connection"]["url"]
        neurohub_api_key = self.config["neurohub"]["connection"]["api_key"]
        ws_url = f"{neurohub_url}/ws/devices/{self.config['neurohub']['device']['id']}".replace("http://", "ws://")
        
        while self.running:
            try:
                async with self.neurohub_client.ws_connect(
                    ws_url,
                    headers={"Authorization": f"Bearer {neurohub_api_key}"}
                ) as ws:
                    logger.info("Connected to NeuroHub WebSocket")
                    
                    async for msg in ws:
                        if msg.type == aiohttp.WSMsgType.TEXT:
                            data = json.loads(msg.data)
                            logger.debug(f"Received WebSocket message: {data}")
                            
                            # Process message
                            response = await self._handle_neurohub_message(data)
                            
                            # Send response
                            await ws.send_json(response)
                        
                        elif msg.type == aiohttp.WSMsgType.ERROR:
                            logger.error(f"WebSocket error: {ws.exception()}")
                            break
            
            except Exception as e:
                logger.error(f"WebSocket connection error: {e}")
                await asyncio.sleep(5)  # Reconnection delay

    async def _handle_neurohub_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle a message from NeuroHub."""
        action = message.get("action", "")
        
        if action == "command":
            command = message.get("command", "")
            
            if command == "process":
                # Process request using NIS Protocol
                if self.nis_protocol_client:
                    try:
                        result = await self.nis_protocol_client.process(message.get("data", {}))
                        return {"status": "ok", "result": result}
                    except Exception as e:
                        logger.error(f"Error processing command: {e}")
                        return {"status": "error", "message": str(e)}
                else:
                    return {"status": "error", "message": "NIS Protocol client not initialized"}
            
            elif command == "update":
                # Handle update command
                return {"status": "ok", "message": "Update acknowledged"}
            
            elif command == "restart":
                # Handle restart command
                logger.info("Restart command received")
                # In a real implementation, we would restart the service
                return {"status": "ok", "message": "Restart initiated"}
            
            else:
                return {"status": "error", "message": f"Unknown command: {command}"}
        
        else:
            return {"status": "error", "message": f"Unknown action: {action}"}

    async def _send_telemetry(self) -> None:
        """Send telemetry data to NeuroHub."""
        if not self.neurohub_client:
            logger.warning("Cannot send telemetry: NeuroHub client not initialized")
            return
        
        logger.info("Starting telemetry sender")
        
        telemetry_config = self.config.get("neurohub", {}).get("telemetry", {})
        interval = telemetry_config.get("interval_sec", 60)
        
        while self.running:
            try:
                # Collect metrics
                metrics = await self._collect_metrics()
                
                # Send to NeuroHub
                neurohub_url = self.config["neurohub"]["connection"]["url"]
                device_id = self.config["neurohub"]["device"]["id"]
                
                async with self.neurohub_client.post(
                    f"{neurohub_url}/api/telemetry/{device_id}",
                    json=metrics
                ) as response:
                    if response.status == 200:
                        logger.debug("Telemetry sent successfully")
                    else:
                        logger.warning(f"Failed to send telemetry: {await response.text()}")
            
            except Exception as e:
                logger.error(f"Error sending telemetry: {e}")
            
            # Wait for next interval
            await asyncio.sleep(interval)

    async def _collect_metrics(self) -> Dict[str, Any]:
        """Collect system metrics for telemetry."""
        try:
            import psutil
        except ImportError:
            logger.warning("psutil not available, using mock metrics")
            # Return mock metrics if psutil is not available
            return {
                "cpu_usage": 10.0,
                "memory_usage": 20.0,
                "disk_usage": 30.0,
                "network_traffic": 1.5,
                "agent_status": "running",
                "timestamp": time.time()
            }
        
        # Collect real metrics using psutil
        cpu = psutil.cpu_percent()
        memory = psutil.virtual_memory().percent
        disk = psutil.disk_usage('/').percent
        
        # Get network I/O stats
        net_io = psutil.net_io_counters()
        network_traffic = (net_io.bytes_sent + net_io.bytes_recv) / 1024 / 1024  # MB
        
        return {
            "cpu_usage": cpu,
            "memory_usage": memory,
            "disk_usage": disk,
            "network_traffic": network_traffic,
            "agent_status": "running",
            "timestamp": time.time()
        }


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description="NIS Protocol Integration Bridge for NeuroLinux")
    parser.add_argument("--config", "-c", default="config/integration.yaml",
                        help="Path to configuration file")
    parser.add_argument("--log-level", "-l", default="info",
                        choices=["debug", "info", "warning", "error", "critical"],
                        help="Logging level")
    args = parser.parse_args()
    
    # Set log level from command line
    logger.setLevel(getattr(logging, args.log_level.upper()))
    
    # Create and start the bridge
    bridge = NISNeuroLinuxBridge(args.config)
    await bridge.initialize()
    
    try:
        await bridge.start()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    finally:
        await bridge.stop()


if __name__ == "__main__":
    asyncio.run(main())
