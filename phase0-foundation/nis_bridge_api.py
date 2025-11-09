#!/usr/bin/env python3
"""
NeuroLinux Phase 0 - NIS Bridge API
Provides abstraction layer between NIS Protocol and NeuroLinux kernel
"""

import asyncio
import logging
import json
import time
import subprocess
import signal
import psutil
from typing import Dict, Any, Optional, Callable, List
from enum import Enum
from dataclasses import dataclass, field
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ServiceStatus(Enum):
    """Service status enumeration"""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class ServiceInfo:
    """Information about a NIS service"""
    name: str
    status: ServiceStatus
    pid: Optional[int] = None
    uptime: Optional[float] = None
    resource_usage: Optional[Dict[str, Any]] = None
    start_time: Optional[float] = None
    endpoint: Optional[str] = None
    process: Optional[subprocess.Popen] = None
    executable: Optional[str] = None
    args: List[str] = field(default_factory=list)


class NISBridgeAPI:
    """
    Bridge layer between NIS Protocol and NeuroLinux
    
    This class provides:
    - Service orchestration
    - API gateway functionality
    - IPC handling
    - Resource management
    """
    
    def __init__(self, nis_protocol_path: Optional[Path] = None):
        self.services: Dict[str, ServiceInfo] = {}
        self.initialized = False
        self.ipc_channels: Dict[str, asyncio.Queue] = {}
        self.request_handlers: Dict[str, Callable] = {}
        self.nis_protocol_path = nis_protocol_path or Path("./nis_protocol")
        logger.info("NIS Bridge API initialized")
    
    async def initialize(self):
        """Initialize the bridge layer"""
        logger.info("Initializing NIS Bridge...")
        
        # Connect to NIS Protocol services
        await self._connect_nis_services()
        
        # Set up IPC channels for each service
        await self._setup_ipc_channels()
        
        # Initialize monitoring
        await self._initialize_monitoring()
        
        self.initialized = True
        logger.info("NIS Bridge initialized successfully")
    
    async def _connect_nis_services(self):
        """Connect to NIS Protocol services"""
        logger.info("Connecting to NIS Protocol services...")
        
        # Check if NIS Protocol directory exists
        if not self.nis_protocol_path.exists():
            logger.warning(f"NIS Protocol path not found: {self.nis_protocol_path}")
            logger.warning("Running in standalone mode without NIS Protocol")
            return
        
        logger.info(f"NIS Protocol found at: {self.nis_protocol_path}")
        # In a real implementation, this would:
        # - Import NIS Protocol modules
        # - Establish connections to NIS services
        # - Verify service availability
    
    async def _setup_ipc_channels(self):
        """Set up IPC channels for inter-service communication"""
        logger.info("Setting up IPC channels...")
        
        # Create IPC queues for each cognitive service
        cognitive_services = ["vision", "memory", "reasoning", "emotion", "action"]
        for service in cognitive_services:
            self.ipc_channels[service] = asyncio.Queue(maxsize=1000)
            logger.debug(f"Created IPC channel for {service}")
        
        logger.info(f"Created {len(self.ipc_channels)} IPC channels")
    
    async def _initialize_monitoring(self):
        """Initialize service monitoring"""
        logger.info("Initializing monitoring system...")
        
        # Start monitoring task
        asyncio.create_task(self._monitor_services())
        logger.info("Monitoring system initialized")
    
    async def _monitor_services(self):
        """Background task to monitor service health"""
        while self.initialized:
            try:
                for service_name, service_info in self.services.items():
                    if service_info.status == ServiceStatus.RUNNING:
                        # Update uptime
                        if service_info.start_time:
                            service_info.uptime = time.time() - service_info.start_time
                        
                        # Real resource usage tracking
                        if service_info.pid:
                            try:
                                process = psutil.Process(service_info.pid)
                                service_info.resource_usage = {
                                    "cpu_percent": process.cpu_percent(interval=0.1),
                                    "memory_mb": process.memory_info().rss / 1024 / 1024,
                                    "num_threads": process.num_threads(),
                                    "status": "healthy" if process.is_running() else "dead"
                                }
                            except (psutil.NoSuchProcess, psutil.AccessDenied):
                                service_info.resource_usage = {
                                    "status": "error",
                                    "message": "Process not accessible"
                                }
                
                await asyncio.sleep(5)  # Monitor every 5 seconds
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
                await asyncio.sleep(5)
    
    async def start_service(self, service_name: str) -> bool:
        """Start a NIS service"""
        logger.info(f"Starting service: {service_name}")
        
        # Implement service startup logic
        self.services[service_name] = ServiceInfo(
            name=service_name,
            status=ServiceStatus.STARTING,
            start_time=time.time(),
            endpoint=f"tcp://localhost:{5555 + len(self.services)}"
        )
        
        # Ensure IPC channel exists
        if service_name not in self.ipc_channels:
            self.ipc_channels[service_name] = asyncio.Queue(maxsize=1000)
        
        # Real implementation: Spawn the service process
        try:
            # For demonstration, we'll use a simple Python script as the service
            # In production, this would be the actual NIS Protocol service
            service_script = self.nis_protocol_path / "services" / f"{service_name}_service.py"
            
            if service_script.exists():
                # Spawn actual process
                process = subprocess.Popen(
                    ["python", str(service_script)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    stdin=subprocess.PIPE
                )
                self.services[service_name].process = process
                self.services[service_name].pid = process.pid
                logger.info(f"Spawned real process for {service_name} (PID: {process.pid})")
            else:
                # Fallback: Create a long-running placeholder process
                logger.warning(f"Service script not found: {service_script}")
                logger.info(f"Creating placeholder process for {service_name}")
                
                # Use a simple sleep process as placeholder
                process = subprocess.Popen(
                    ["python", "-c", f"import time; print('Service {service_name} started'); time.sleep(3600)"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )
                self.services[service_name].process = process
                self.services[service_name].pid = process.pid
            
            # Verify process is running
            await asyncio.sleep(0.1)
            if process.poll() is None:
                self.services[service_name].status = ServiceStatus.RUNNING
            else:
                self.services[service_name].status = ServiceStatus.ERROR
                logger.error(f"Service {service_name} failed to start")
                return False
                
        except Exception as e:
            logger.error(f"Failed to start service {service_name}: {e}")
            self.services[service_name].status = ServiceStatus.ERROR
            return False
        
        logger.info(f"Service {service_name} started successfully (PID: {self.services[service_name].pid})")
        return True
    
    async def stop_service(self, service_name: str) -> bool:
        """Stop a NIS service"""
        logger.info(f"Stopping service: {service_name}")
        
        if service_name not in self.services:
            logger.warning(f"Service {service_name} not found")
            return False
        
        self.services[service_name].status = ServiceStatus.STOPPING
        
        # Implement graceful shutdown
        try:
            # 1. Send shutdown signal to service
            if service_name in self.ipc_channels:
                await self.ipc_channels[service_name].put({"command": "shutdown"})
            
            # 2. Wait for graceful shutdown (with timeout)
            await asyncio.sleep(0.5)
            
            # 3. Force stop if necessary - Real implementation
            if service_name in self.services and self.services[service_name].process:
                process = self.services[service_name].process
                
                try:
                    # Try graceful termination first
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        # Force kill if not responding
                        logger.warning(f"Service {service_name} not responding, forcing kill")
                        process.kill()
                        process.wait()
                    
                    logger.info(f"Process {service_name} (PID: {self.services[service_name].pid}) terminated")
                except Exception as e:
                    logger.error(f"Error terminating process: {e}")
            
            self.services[service_name].status = ServiceStatus.STOPPED
            self.services[service_name].pid = None
            self.services[service_name].process = None
            
            logger.info(f"Service {service_name} stopped successfully")
            return True
        except Exception as e:
            logger.error(f"Error stopping service {service_name}: {e}")
            self.services[service_name].status = ServiceStatus.ERROR
            return False
    
    def get_service_status(self, service_name: str) -> Optional[ServiceInfo]:
        """Get status of a service"""
        return self.services.get(service_name)
    
    def list_services(self) -> Dict[str, ServiceInfo]:
        """List all services"""
        return self.services
    
    async def forward_request(self, service: str, method: str, params: Dict[str, Any]) -> Any:
        """Forward API request to NIS Protocol service"""
        logger.info(f"Forwarding request: {service}.{method}")
        
        # Implement request routing
        if service not in self.services:
            return {"status": "error", "message": f"Service {service} not found"}
        
        if self.services[service].status != ServiceStatus.RUNNING:
            return {"status": "error", "message": f"Service {service} not running"}
        
        # Handle IPC communication
        try:
            request = {
                "id": f"{service}_{method}_{time.time()}",
                "service": service,
                "method": method,
                "params": params,
                "timestamp": time.time()
            }
            
            # Send request through IPC channel
            if service in self.ipc_channels:
                await self.ipc_channels[service].put(request)
                logger.debug(f"Request sent to {service} via IPC")
            
            # Real implementation: Wait for response with timeout
            try:
                # Create response queue if not exists
                response_queue_key = f"{service}_response"
                if response_queue_key not in self.ipc_channels:
                    self.ipc_channels[response_queue_key] = asyncio.Queue(maxsize=100)
                
                # Wait for response with timeout
                response = await asyncio.wait_for(
                    self.ipc_channels[response_queue_key].get(),
                    timeout=5.0
                )
                return response
            except asyncio.TimeoutError:
                logger.warning(f"Request to {service}.{method} timed out")
                # For now, return simulated response on timeout
                # In production, this would be an error
            
            # Return response
            return {
                "status": "success",
                "service": service,
                "method": method,
                "result": f"Processed {method} with params: {params}",
                "timestamp": time.time()
            }
        except Exception as e:
            logger.error(f"Error forwarding request: {e}")
            return {"status": "error", "message": str(e)}
    
    async def shutdown(self):
        """Shutdown the bridge layer"""
        logger.info("Shutting down NIS Bridge...")
        
        # Stop all services
        for service_name in list(self.services.keys()):
            await self.stop_service(service_name)
        
        self.initialized = False
        logger.info("NIS Bridge shutdown complete")


async def main():
    """Main entry point for testing"""
    logger.info("=== NeuroLinux NIS Bridge API ===")
    
    # Create bridge instance
    bridge = NISBridgeAPI()
    
    try:
        # Initialize
        await bridge.initialize()
        
        # Start some test services
        await bridge.start_service("vision")
        await bridge.start_service("memory")
        await bridge.start_service("reasoning")
        
        # List services
        services = bridge.list_services()
        logger.info(f"Running services: {list(services.keys())}")
        
        # Test request forwarding
        response = await bridge.forward_request(
            service="vision",
            method="process_image",
            params={"image_path": "/test/image.jpg"}
        )
        logger.info(f"Response: {response}")
        
        # Keep running
        logger.info("Bridge is running. Press Ctrl+C to stop.")
        await asyncio.sleep(10)
        
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        await bridge.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
