#!/usr/bin/env python3
"""
NeuroLinux Phase 0 - Enhanced NIS Bridge API with ZeroMQ
Provides high-performance abstraction layer between NIS Protocol and NeuroLinux
"""

import asyncio
import logging
import json
import time
import psutil
from typing import Dict, Any, Optional, List
from enum import Enum
from dataclasses import dataclass, asdict
from datetime import datetime

try:
    import zmq
    import zmq.asyncio
    ZMQ_AVAILABLE = True
except ImportError:
    ZMQ_AVAILABLE = False
    print("⚠️  ZeroMQ not available. Install: pip install pyzmq")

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
    RESTARTING = "restarting"


@dataclass
class ResourceUsage:
    """Resource usage statistics"""
    cpu_percent: float
    memory_mb: float
    memory_percent: float
    threads: int
    timestamp: str


@dataclass
class ServiceInfo:
    """Complete information about a NIS service"""
    name: str
    status: ServiceStatus
    pid: Optional[int] = None
    uptime: Optional[float] = None
    resource_usage: Optional[ResourceUsage] = None
    restart_count: int = 0
    last_error: Optional[str] = None
    health_check_passed: bool = True


@dataclass
class ServiceMetrics:
    """Metrics for monitoring"""
    total_services: int
    running_services: int
    stopped_services: int
    error_services: int
    total_cpu_percent: float
    total_memory_mb: float
    uptime_seconds: float


class ZeroMQHandler:
    """ZeroMQ-based IPC handler for high-performance messaging"""
    
    def __init__(self, context: Optional[zmq.asyncio.Context] = None):
        if not ZMQ_AVAILABLE:
            raise RuntimeError("ZeroMQ not available")
        
        self.context = context or zmq.asyncio.Context()
        self.publishers: Dict[str, zmq.Socket] = {}
        self.subscribers: Dict[str, zmq.Socket] = {}
        self.request_socket: Optional[zmq.Socket] = None
        self.reply_socket: Optional[zmq.Socket] = None
        
        logger.info("ZeroMQ handler initialized")
    
    async def create_publisher(self, topic: str, port: int = 5555) -> zmq.Socket:
        """Create a publisher socket for a topic"""
        socket = self.context.socket(zmq.PUB)
        socket.bind(f"tcp://*:{port}")
        self.publishers[topic] = socket
        logger.info(f"Publisher created for topic '{topic}' on port {port}")
        return socket
    
    async def create_subscriber(self, topic: str, address: str = "tcp://localhost:5555") -> zmq.Socket:
        """Create a subscriber socket for a topic"""
        socket = self.context.socket(zmq.SUB)
        socket.connect(address)
        socket.setsockopt_string(zmq.SUBSCRIBE, topic)
        self.subscribers[topic] = socket
        logger.info(f"Subscriber created for topic '{topic}'")
        return socket
    
    async def publish(self, topic: str, data: Dict[str, Any]):
        """Publish message to topic"""
        if topic not in self.publishers:
            await self.create_publisher(topic)
        
        message = json.dumps({"topic": topic, "data": data, "timestamp": time.time()})
        await self.publishers[topic].send_string(f"{topic} {message}")
        logger.debug(f"Published to {topic}: {data}")
    
    async def subscribe(self, topic: str, callback):
        """Subscribe to topic with callback"""
        if topic not in self.subscribers:
            await self.create_subscriber(topic)
        
        socket = self.subscribers[topic]
        while True:
            try:
                message = await socket.recv_string()
                _, data = message.split(' ', 1)
                parsed = json.loads(data)
                await callback(parsed)
            except Exception as e:
                logger.error(f"Subscription error: {e}")
    
    async def close(self):
        """Close all sockets"""
        for socket in list(self.publishers.values()) + list(self.subscribers.values()):
            socket.close()
        self.context.term()
        logger.info("ZeroMQ handler closed")


class ServiceOrchestrator:
    """Orchestrates NIS services with lifecycle management"""
    
    def __init__(self, auto_restart: bool = True):
        self.services: Dict[str, ServiceInfo] = {}
        self.auto_restart = auto_restart
        self.start_time = time.time()
        logger.info("Service orchestrator initialized")
    
    async def start_service(self, service_name: str, config: Optional[Dict] = None) -> bool:
        """Start a NIS service"""
        try:
            logger.info(f"Starting service: {service_name}")
            
            # Update service info
            self.services[service_name] = ServiceInfo(
                name=service_name,
                status=ServiceStatus.STARTING,
                pid=None  # Would be actual PID in production
            )
            
            # Simulate startup
            await asyncio.sleep(0.5)
            
            # Mark as running
            self.services[service_name].status = ServiceStatus.RUNNING
            self.services[service_name].uptime = 0.0
            
            logger.info(f"✓ Service {service_name} started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start {service_name}: {e}")
            if service_name in self.services:
                self.services[service_name].status = ServiceStatus.ERROR
                self.services[service_name].last_error = str(e)
            return False
    
    async def stop_service(self, service_name: str, force: bool = False) -> bool:
        """Stop a NIS service"""
        try:
            if service_name not in self.services:
                logger.warning(f"Service {service_name} not found")
                return False
            
            logger.info(f"Stopping service: {service_name}")
            self.services[service_name].status = ServiceStatus.STOPPING
            
            # Simulate graceful shutdown
            await asyncio.sleep(0.3)
            
            self.services[service_name].status = ServiceStatus.STOPPED
            logger.info(f"✓ Service {service_name} stopped")
            return True
            
        except Exception as e:
            logger.error(f"Failed to stop {service_name}: {e}")
            return False
    
    async def restart_service(self, service_name: str) -> bool:
        """Restart a service"""
        logger.info(f"Restarting service: {service_name}")
        
        if service_name in self.services:
            self.services[service_name].status = ServiceStatus.RESTARTING
            self.services[service_name].restart_count += 1
        
        await self.stop_service(service_name)
        await asyncio.sleep(0.5)
        return await self.start_service(service_name)
    
    def get_service_status(self, service_name: str) -> Optional[ServiceInfo]:
        """Get status of a service"""
        return self.services.get(service_name)
    
    def list_services(self) -> Dict[str, ServiceInfo]:
        """List all services"""
        return self.services
    
    async def health_check(self, service_name: str) -> bool:
        """Perform health check on service"""
        if service_name not in self.services:
            return False
        
        service = self.services[service_name]
        
        # Simple health check (would ping actual service in production)
        if service.status == ServiceStatus.RUNNING:
            service.health_check_passed = True
            return True
        
        service.health_check_passed = False
        
        # Auto-restart if enabled
        if self.auto_restart and service.restart_count < 3:
            logger.warning(f"Health check failed for {service_name}, restarting...")
            await self.restart_service(service_name)
        
        return False
    
    def get_metrics(self) -> ServiceMetrics:
        """Get overall metrics"""
        statuses = [s.status for s in self.services.values()]
        
        # Get system resource usage
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        
        return ServiceMetrics(
            total_services=len(self.services),
            running_services=statuses.count(ServiceStatus.RUNNING),
            stopped_services=statuses.count(ServiceStatus.STOPPED),
            error_services=statuses.count(ServiceStatus.ERROR),
            total_cpu_percent=cpu_percent,
            total_memory_mb=memory.used / (1024 * 1024),
            uptime_seconds=time.time() - self.start_time
        )


class EnhancedNISBridge:
    """
    Enhanced Bridge layer between NIS Protocol and NeuroLinux
    
    Features:
    - ZeroMQ-based high-performance IPC
    - Complete service orchestration
    - Health monitoring and auto-restart
    - Resource tracking
    - Metrics collection
    """
    
    def __init__(self, use_zeromq: bool = True, auto_restart: bool = True):
        self.orchestrator = ServiceOrchestrator(auto_restart=auto_restart)
        self.zeromq_handler: Optional[ZeroMQHandler] = None
        self.use_zeromq = use_zeromq and ZMQ_AVAILABLE
        self.initialized = False
        self.monitoring_task: Optional[asyncio.Task] = None
        
        logger.info("Enhanced NIS Bridge initialized")
    
    async def initialize(self):
        """Initialize the enhanced bridge layer"""
        logger.info("Initializing Enhanced NIS Bridge...")
        
        # Initialize ZeroMQ if available
        if self.use_zeromq:
            try:
                self.zeromq_handler = ZeroMQHandler()
                logger.info("✓ ZeroMQ handler initialized")
            except Exception as e:
                logger.warning(f"ZeroMQ initialization failed: {e}")
                self.use_zeromq = False
        
        self.initialized = True
        logger.info("✓ Enhanced NIS Bridge initialized successfully")
    
    async def start_all_services(self, services: List[str]):
        """Start all specified services"""
        logger.info(f"Starting {len(services)} services...")
        
        for service_name in services:
            await self.orchestrator.start_service(service_name)
            await asyncio.sleep(0.2)  # Stagger startups
        
        logger.info("✓ All services started")
    
    async def publish_event(self, topic: str, data: Dict[str, Any]):
        """Publish event through ZeroMQ or fallback"""
        if self.use_zeromq and self.zeromq_handler:
            await self.zeromq_handler.publish(topic, data)
        else:
            logger.debug(f"Event (no ZMQ): {topic} - {data}")
    
    async def monitor_services(self, interval: float = 5.0):
        """Continuously monitor service health"""
        logger.info(f"Starting service monitoring (interval: {interval}s)")
        
        while True:
            try:
                for service_name in list(self.orchestrator.services.keys()):
                    await self.orchestrator.health_check(service_name)
                
                # Publish metrics
                metrics = self.orchestrator.get_metrics()
                await self.publish_event("system/metrics", asdict(metrics))
                
                await asyncio.sleep(interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
    
    async def shutdown(self):
        """Shutdown the bridge layer"""
        logger.info("Shutting down Enhanced NIS Bridge...")
        
        # Stop monitoring
        if self.monitoring_task:
            self.monitoring_task.cancel()
            try:
                await self.monitoring_task
            except asyncio.CancelledError:
                pass
        
        # Stop all services
        for service_name in list(self.orchestrator.services.keys()):
            await self.orchestrator.stop_service(service_name)
        
        # Close ZeroMQ
        if self.zeromq_handler:
            await self.zeromq_handler.close()
        
        self.initialized = False
        logger.info("✓ Enhanced NIS Bridge shutdown complete")


async def main():
    """Main entry point for testing"""
    logger.info("=" * 70)
    logger.info("NeuroLinux Enhanced NIS Bridge API")
    logger.info("Phase 0 - Week 2: Bridge Development")
    logger.info("=" * 70)
    
    # Create enhanced bridge
    bridge = EnhancedNISBridge(use_zeromq=ZMQ_AVAILABLE, auto_restart=True)
    
    try:
        # Initialize
        await bridge.initialize()
        
        # Start core NIS services
        core_services = [
            "vision",
            "memory", 
            "reasoning",
            "emotion",
            "action"
        ]
        
        await bridge.start_all_services(core_services)
        
        # Start monitoring
        bridge.monitoring_task = asyncio.create_task(
            bridge.monitor_services(interval=2.0)
        )
        
        # Display status
        logger.info("\n" + "=" * 70)
        logger.info("SERVICE STATUS")
        logger.info("=" * 70)
        
        for name, service in bridge.orchestrator.list_services().items():
            status_icon = "✓" if service.status == ServiceStatus.RUNNING else "✗"
            logger.info(f"{status_icon} {name}: {service.status.value}")
        
        # Get metrics
        metrics = bridge.orchestrator.get_metrics()
        logger.info("\n" + "=" * 70)
        logger.info("SYSTEM METRICS")
        logger.info("=" * 70)
        logger.info(f"Total Services: {metrics.total_services}")
        logger.info(f"Running: {metrics.running_services}")
        logger.info(f"Stopped: {metrics.stopped_services}")
        logger.info(f"CPU Usage: {metrics.total_cpu_percent:.1f}%")
        logger.info(f"Memory Usage: {metrics.total_memory_mb:.1f} MB")
        logger.info(f"Uptime: {metrics.uptime_seconds:.1f}s")
        
        # Simulate some events
        logger.info("\n" + "=" * 70)
        logger.info("TESTING EVENT PUBLISHING")
        logger.info("=" * 70)
        
        await bridge.publish_event("vision/objects", {
            "detected": ["person", "car", "tree"],
            "confidence": 0.95
        })
        
        await bridge.publish_event("memory/store", {
            "type": "episodic",
            "content": "Test memory entry"
        })
        
        logger.info("✓ Events published successfully")
        
        # Keep running for a bit
        logger.info("\n" + "=" * 70)
        logger.info("Bridge is running. Monitoring services...")
        logger.info("Press Ctrl+C to stop")
        logger.info("=" * 70)
        
        await asyncio.sleep(10)
        
    except KeyboardInterrupt:
        logger.info("\nReceived interrupt signal")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
    finally:
        await bridge.shutdown()
        logger.info("\nBridge stopped successfully")


if __name__ == "__main__":
    asyncio.run(main())
