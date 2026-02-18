#!/usr/bin/env python3
"""
🌐 NeuroLinux Federation Service
mDNS-based device discovery and P2P communication for NeuroLinux mesh

Features:
- Automatic device discovery via mDNS/Zeroconf
- P2P task distribution
- Heartbeat monitoring
- Capability sharing
"""

import os
import sys
import json
import socket
import asyncio
import logging
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, asdict, field
from pathlib import Path

from fastapi import FastAPI, HTTPException, BackgroundTasks
from pydantic import BaseModel
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("federation")

# Try to import zeroconf for mDNS
try:
    from zeroconf import ServiceBrowser, ServiceListener, Zeroconf, ServiceInfo
    ZEROCONF_AVAILABLE = True
    logger.info("✅ Zeroconf available for mDNS discovery")
except ImportError:
    ZEROCONF_AVAILABLE = False
    logger.warning("⚠️ Zeroconf not available - install with: pip install zeroconf")

# Service configuration
SERVICE_TYPE = "_neurolinux._tcp.local."
SERVICE_NAME = os.environ.get("NEUROLINUX_NODE_NAME", socket.gethostname())
SERVICE_PORT = int(os.environ.get("NEUROLINUX_FEDERATION_PORT", "8002"))

# FastAPI app
app = FastAPI(
    title="NeuroLinux Federation Service",
    description="mDNS device discovery and P2P mesh communication",
    version="1.0.0"
)


@dataclass
class NeuroNode:
    """Represents a discovered NeuroLinux node"""
    node_id: str
    name: str
    address: str
    port: int
    capabilities: List[str] = field(default_factory=list)
    status: str = "online"
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = "unknown"
    ram_mb: int = 0
    cpu_cores: int = 0
    has_gpu: bool = False
    has_camera: bool = False
    has_can: bool = False
    model_loaded: Optional[str] = None


class NodeRegistry:
    """Registry of discovered NeuroLinux nodes"""
    
    def __init__(self):
        self.nodes: Dict[str, NeuroNode] = {}
        self.local_node: Optional[NeuroNode] = None
        self._lock = threading.Lock()
    
    def add_node(self, node: NeuroNode):
        with self._lock:
            self.nodes[node.node_id] = node
            logger.info(f"📡 Node discovered: {node.name} @ {node.address}:{node.port}")
    
    def remove_node(self, node_id: str):
        with self._lock:
            if node_id in self.nodes:
                node = self.nodes.pop(node_id)
                logger.info(f"📴 Node removed: {node.name}")
    
    def update_node(self, node_id: str, **kwargs):
        with self._lock:
            if node_id in self.nodes:
                for key, value in kwargs.items():
                    if hasattr(self.nodes[node_id], key):
                        setattr(self.nodes[node_id], key, value)
                self.nodes[node_id].last_seen = datetime.now().isoformat()
    
    def get_all_nodes(self) -> List[NeuroNode]:
        with self._lock:
            return list(self.nodes.values())
    
    def get_node(self, node_id: str) -> Optional[NeuroNode]:
        with self._lock:
            return self.nodes.get(node_id)
    
    def get_nodes_with_capability(self, capability: str) -> List[NeuroNode]:
        with self._lock:
            return [n for n in self.nodes.values() if capability in n.capabilities]


# Global registry
registry = NodeRegistry()


class NeuroServiceListener(ServiceListener):
    """Zeroconf service listener for NeuroLinux nodes"""
    
    def __init__(self, registry: NodeRegistry):
        self.registry = registry
    
    def add_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            self._process_service_info(info, name)
    
    def update_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        info = zc.get_service_info(type_, name)
        if info:
            self._process_service_info(info, name)
    
    def remove_service(self, zc: Zeroconf, type_: str, name: str) -> None:
        node_id = name.replace(f".{SERVICE_TYPE}", "")
        self.registry.remove_node(node_id)
    
    def _process_service_info(self, info: ServiceInfo, name: str):
        try:
            addresses = info.parsed_addresses()
            if not addresses:
                return
            
            # Parse properties from TXT record
            props = {}
            if info.properties:
                for key, value in info.properties.items():
                    if isinstance(key, bytes):
                        key = key.decode('utf-8')
                    if isinstance(value, bytes):
                        value = value.decode('utf-8')
                    props[key] = value
            
            node = NeuroNode(
                node_id=name.replace(f".{SERVICE_TYPE}", ""),
                name=props.get("name", name),
                address=addresses[0],
                port=info.port,
                capabilities=props.get("capabilities", "").split(",") if props.get("capabilities") else [],
                version=props.get("version", "unknown"),
                ram_mb=int(props.get("ram_mb", 0)),
                cpu_cores=int(props.get("cpu_cores", 0)),
                has_gpu=props.get("has_gpu", "false").lower() == "true",
                has_camera=props.get("has_camera", "false").lower() == "true",
                has_can=props.get("has_can", "false").lower() == "true",
                model_loaded=props.get("model_loaded")
            )
            
            self.registry.add_node(node)
            
        except Exception as e:
            logger.error(f"Error processing service info: {e}")


class FederationService:
    """Main federation service for mDNS discovery and P2P communication"""
    
    def __init__(self):
        self.zeroconf: Optional[Zeroconf] = None
        self.browser: Optional[ServiceBrowser] = None
        self.service_info: Optional[ServiceInfo] = None
        self.running = False
    
    def get_local_capabilities(self) -> Dict[str, Any]:
        """Detect local node capabilities"""
        capabilities = []
        props = {
            "name": SERVICE_NAME,
            "version": "0.5.0",
            "ram_mb": "0",
            "cpu_cores": "0",
            "has_gpu": "false",
            "has_camera": "false",
            "has_can": "false"
        }
        
        # Check RAM
        try:
            with open("/proc/meminfo") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        ram_kb = int(line.split()[1])
                        props["ram_mb"] = str(ram_kb // 1024)
                        break
        except:
            pass
        
        # Check CPU cores
        try:
            import multiprocessing
            props["cpu_cores"] = str(multiprocessing.cpu_count())
        except:
            pass
        
        # Check for GPU
        if Path("/dev/dri").exists() or Path("/dev/nvidia0").exists():
            props["has_gpu"] = "true"
            capabilities.append("gpu")
        
        # Check for camera
        if Path("/dev/video0").exists():
            props["has_camera"] = "true"
            capabilities.append("camera")
        
        # Check for CAN bus
        try:
            import subprocess
            result = subprocess.run(["ip", "link", "show", "can0"], capture_output=True)
            if result.returncode == 0:
                props["has_can"] = "true"
                capabilities.append("can")
        except:
            pass
        
        # Check for LLM
        try:
            from bitnet_service import check_llama_cpp
            available, _, model_path, _ = check_llama_cpp()
            if available:
                capabilities.append("llm")
                props["model_loaded"] = Path(model_path).name if model_path else ""
        except:
            pass
        
        # Always have these capabilities
        capabilities.extend(["compute", "storage"])
        props["capabilities"] = ",".join(capabilities)
        
        return props
    
    def start(self):
        """Start the federation service"""
        if not ZEROCONF_AVAILABLE:
            logger.error("Cannot start federation - zeroconf not available")
            return False
        
        try:
            self.zeroconf = Zeroconf()
            
            # Get local IP
            local_ip = self._get_local_ip()
            
            # Get capabilities
            props = self.get_local_capabilities()
            
            # Register our service
            self.service_info = ServiceInfo(
                SERVICE_TYPE,
                f"{SERVICE_NAME}.{SERVICE_TYPE}",
                addresses=[socket.inet_aton(local_ip)],
                port=SERVICE_PORT,
                properties=props,
                server=f"{SERVICE_NAME}.local."
            )
            
            self.zeroconf.register_service(self.service_info)
            logger.info(f"📢 Registered service: {SERVICE_NAME} @ {local_ip}:{SERVICE_PORT}")
            
            # Start browsing for other nodes
            listener = NeuroServiceListener(registry)
            self.browser = ServiceBrowser(self.zeroconf, SERVICE_TYPE, listener)
            logger.info(f"🔍 Browsing for other NeuroLinux nodes...")
            
            self.running = True
            
            # Set local node info
            registry.local_node = NeuroNode(
                node_id=SERVICE_NAME,
                name=SERVICE_NAME,
                address=local_ip,
                port=SERVICE_PORT,
                capabilities=props.get("capabilities", "").split(","),
                version=props.get("version", "unknown"),
                ram_mb=int(props.get("ram_mb", 0)),
                cpu_cores=int(props.get("cpu_cores", 0)),
                has_gpu=props.get("has_gpu", "false").lower() == "true",
                has_camera=props.get("has_camera", "false").lower() == "true",
                has_can=props.get("has_can", "false").lower() == "true",
                model_loaded=props.get("model_loaded")
            )
            
            return True
            
        except Exception as e:
            import traceback
            logger.error(f"Failed to start federation: {e}")
            logger.error(traceback.format_exc())
            return False
    
    def stop(self):
        """Stop the federation service"""
        if self.zeroconf:
            if self.service_info:
                self.zeroconf.unregister_service(self.service_info)
            self.zeroconf.close()
        self.running = False
        logger.info("Federation service stopped")
    
    def _get_local_ip(self) -> str:
        """Get local IP address"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return "127.0.0.1"


# Global federation service
federation = FederationService()


# ============ API MODELS ============

class NodeInfo(BaseModel):
    node_id: str
    name: str
    address: str
    port: int
    capabilities: List[str]
    status: str
    last_seen: str
    version: str
    ram_mb: int
    cpu_cores: int
    has_gpu: bool
    has_camera: bool
    has_can: bool
    model_loaded: Optional[str]


class TaskRequest(BaseModel):
    task_type: str  # "llm", "vision", "compute"
    payload: Dict[str, Any]
    target_node: Optional[str] = None  # None = auto-select


class TaskResponse(BaseModel):
    task_id: str
    status: str
    result: Optional[Any] = None
    executed_by: str


class P2PMessage(BaseModel):
    """P2P message for inter-node communication"""
    message_id: str
    sender: str
    message_type: str  # "broadcast", "direct", "request", "response"
    topic: str
    payload: Dict[str, Any]
    timestamp: str
    ttl: int = 3  # Time-to-live for broadcast forwarding


class BroadcastRequest(BaseModel):
    """Request to broadcast a message to all nodes"""
    topic: str
    payload: Dict[str, Any]
    ttl: int = 3


# ============ API ENDPOINTS ============

@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "service": "federation",
        "running": federation.running,
        "zeroconf_available": ZEROCONF_AVAILABLE
    }


@app.get("/status")
async def get_status():
    """Get federation service status"""
    return {
        "running": federation.running,
        "local_node": asdict(registry.local_node) if registry.local_node else None,
        "discovered_nodes": len(registry.nodes),
        "zeroconf_available": ZEROCONF_AVAILABLE
    }


@app.post("/start")
async def start_federation():
    """Start the federation service"""
    if federation.running:
        return {"status": "already_running"}
    
    success = federation.start()
    return {"status": "started" if success else "failed"}


@app.post("/stop")
async def stop_federation():
    """Stop the federation service"""
    federation.stop()
    return {"status": "stopped"}


@app.get("/nodes", response_model=List[NodeInfo])
async def list_nodes():
    """List all discovered nodes"""
    nodes = registry.get_all_nodes()
    return [NodeInfo(**asdict(n)) for n in nodes]


@app.get("/nodes/{node_id}", response_model=NodeInfo)
async def get_node(node_id: str):
    """Get a specific node"""
    node = registry.get_node(node_id)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    return NodeInfo(**asdict(node))


@app.get("/nodes/capability/{capability}", response_model=List[NodeInfo])
async def get_nodes_by_capability(capability: str):
    """Get nodes with a specific capability"""
    nodes = registry.get_nodes_with_capability(capability)
    return [NodeInfo(**asdict(n)) for n in nodes]


@app.post("/task", response_model=TaskResponse)
async def submit_task(task: TaskRequest):
    """Submit a task for distributed execution"""
    import uuid
    import httpx
    
    task_id = str(uuid.uuid4())[:8]
    
    # Find a suitable node
    if task.target_node:
        target = registry.get_node(task.target_node)
    else:
        # Auto-select based on capability
        nodes = registry.get_nodes_with_capability(task.task_type)
        target = nodes[0] if nodes else None
    
    if not target:
        # Execute locally
        result = await execute_task_locally(task)
        return TaskResponse(
            task_id=task_id,
            status="completed",
            result=result,
            executed_by=SERVICE_NAME
        )
    
    # Forward to target node
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"http://{target.address}:{target.port}/task/execute",
                json={"task_type": task.task_type, "payload": task.payload},
                timeout=60.0
            )
            result = response.json()
            return TaskResponse(
                task_id=task_id,
                status="completed",
                result=result,
                executed_by=target.name
            )
    except Exception as e:
        logger.error(f"Failed to forward task to {target.name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/task/execute")
async def execute_task(task: TaskRequest):
    """Execute a task locally (called by other nodes)"""
    return await execute_task_locally(task)


# ============ P2P ENDPOINTS ============

@app.post("/p2p/receive")
async def receive_p2p_message(msg: P2PMessage):
    """Receive a P2P message from another node"""
    return await handle_p2p_message(msg)


@app.post("/p2p/send/{target_node}")
async def send_p2p_direct(target_node: str, topic: str, payload: Dict[str, Any]):
    """Send a direct message to a specific node"""
    return await send_direct_message(target_node, topic, payload)


@app.post("/p2p/broadcast")
async def broadcast_p2p(request: BroadcastRequest):
    """Broadcast a message to all nodes in the mesh"""
    return await broadcast_message(request.topic, request.payload, request.ttl)


@app.get("/p2p/peers")
async def get_peers():
    """Get list of peer nodes for P2P communication"""
    nodes = registry.get_all_nodes()
    return {
        "local_node": SERVICE_NAME,
        "peer_count": len(nodes),
        "peers": [
            {
                "node_id": n.node_id,
                "name": n.name,
                "address": n.address,
                "port": n.port,
                "capabilities": n.capabilities,
                "status": n.status
            }
            for n in nodes
        ]
    }


@app.post("/p2p/ping/{target_node}")
async def ping_node(target_node: str):
    """Ping a specific node to check connectivity"""
    import httpx
    import time
    
    node = registry.get_node(target_node)
    if not node:
        raise HTTPException(status_code=404, detail="Node not found")
    
    start = time.time()
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"http://{node.address}:{node.port}/health")
            latency_ms = (time.time() - start) * 1000
            
            return {
                "status": "success",
                "target": target_node,
                "latency_ms": round(latency_ms, 2),
                "response": response.json()
            }
    except Exception as e:
        return {
            "status": "error",
            "target": target_node,
            "message": str(e)
        }


@app.get("/mesh/topology")
async def get_mesh_topology():
    """Get the current mesh network topology"""
    nodes = registry.get_all_nodes()
    local = registry.local_node
    
    return {
        "local_node": asdict(local) if local else None,
        "discovered_nodes": len(nodes),
        "nodes": [asdict(n) for n in nodes],
        "mesh_type": "p2p",
        "discovery_method": "mdns"
    }


async def execute_task_locally(task: TaskRequest) -> Any:
    """Execute a task on this node"""
    if task.task_type == "llm":
        try:
            from bitnet_service import generate_response
            prompt = task.payload.get("prompt", "")
            max_tokens = task.payload.get("max_tokens", 100)
            return {"response": generate_response(prompt, max_tokens)}
        except Exception as e:
            return {"error": str(e)}
    
    elif task.task_type == "ping":
        return {"pong": True, "node": SERVICE_NAME}
    
    elif task.task_type == "system_info":
        return get_system_info()
    
    elif task.task_type == "health":
        return {"healthy": True, "node": SERVICE_NAME, "uptime": get_uptime()}
    
    else:
        return {"error": f"Unknown task type: {task.task_type}"}


def get_system_info() -> Dict[str, Any]:
    """Get local system information"""
    info = {"node": SERVICE_NAME}
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    info["ram_total_kb"] = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    info["ram_available_kb"] = int(line.split()[1])
        with open("/proc/loadavg") as f:
            parts = f.read().split()
            info["load_1m"] = float(parts[0])
            info["load_5m"] = float(parts[1])
            info["load_15m"] = float(parts[2])
    except:
        pass
    return info


def get_uptime() -> float:
    """Get system uptime in seconds"""
    try:
        with open("/proc/uptime") as f:
            return float(f.read().split()[0])
    except:
        return 0.0


# ============ P2P MESSAGING ============

# Message history for deduplication
_seen_messages: Dict[str, float] = {}
_message_handlers: Dict[str, List[Callable]] = {}


def register_message_handler(topic: str, handler: Callable):
    """Register a handler for a message topic"""
    if topic not in _message_handlers:
        _message_handlers[topic] = []
    _message_handlers[topic].append(handler)


async def handle_p2p_message(msg: P2PMessage):
    """Handle incoming P2P message"""
    # Check if we've seen this message
    if msg.message_id in _seen_messages:
        return {"status": "duplicate", "message_id": msg.message_id}
    
    # Mark as seen (with timestamp for cleanup)
    _seen_messages[msg.message_id] = time.time()
    
    # Clean old messages (older than 5 minutes)
    current_time = time.time()
    expired = [mid for mid, ts in _seen_messages.items() if current_time - ts > 300]
    for mid in expired:
        del _seen_messages[mid]
    
    # Call registered handlers
    handlers = _message_handlers.get(msg.topic, []) + _message_handlers.get("*", [])
    for handler in handlers:
        try:
            await handler(msg) if asyncio.iscoroutinefunction(handler) else handler(msg)
        except Exception as e:
            logger.error(f"Handler error for topic {msg.topic}: {e}")
    
    # Forward broadcast messages if TTL > 0
    if msg.message_type == "broadcast" and msg.ttl > 0:
        await forward_broadcast(msg)
    
    return {"status": "received", "message_id": msg.message_id}


async def forward_broadcast(msg: P2PMessage):
    """Forward a broadcast message to peer nodes"""
    import httpx
    
    # Decrement TTL
    forwarded_msg = msg.copy()
    forwarded_msg.ttl = msg.ttl - 1
    
    nodes = registry.get_all_nodes()
    for node in nodes:
        # Don't send back to sender or to ourselves
        if node.node_id == msg.sender or node.node_id == SERVICE_NAME:
            continue
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    f"http://{node.address}:{node.port}/p2p/receive",
                    json=forwarded_msg.dict()
                )
        except Exception as e:
            logger.debug(f"Failed to forward to {node.name}: {e}")


async def send_direct_message(target_node: str, topic: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Send a direct message to a specific node"""
    import httpx
    import uuid
    
    node = registry.get_node(target_node)
    if not node:
        return {"status": "error", "message": "Node not found"}
    
    msg = P2PMessage(
        message_id=str(uuid.uuid4())[:12],
        sender=SERVICE_NAME,
        message_type="direct",
        topic=topic,
        payload=payload,
        timestamp=datetime.now().isoformat()
    )
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"http://{node.address}:{node.port}/p2p/receive",
                json=msg.dict()
            )
            return {"status": "sent", "response": response.json()}
    except Exception as e:
        return {"status": "error", "message": str(e)}


async def broadcast_message(topic: str, payload: Dict[str, Any], ttl: int = 3) -> Dict[str, Any]:
    """Broadcast a message to all nodes in the mesh"""
    import uuid
    
    msg = P2PMessage(
        message_id=str(uuid.uuid4())[:12],
        sender=SERVICE_NAME,
        message_type="broadcast",
        topic=topic,
        payload=payload,
        timestamp=datetime.now().isoformat(),
        ttl=ttl
    )
    
    # Mark as seen locally
    _seen_messages[msg.message_id] = time.time()
    
    # Forward to all known nodes
    await forward_broadcast(msg)
    
    return {"status": "broadcast", "message_id": msg.message_id, "topic": topic}


@app.on_event("startup")
async def startup():
    """Start federation on service startup"""
    if ZEROCONF_AVAILABLE:
        try:
            success = federation.start()
            logger.info(f"Federation startup: {'success' if success else 'failed'}")
        except Exception as e:
            logger.error(f"Federation startup error: {e}")


@app.on_event("shutdown")
async def shutdown():
    """Stop federation on service shutdown"""
    try:
        federation.stop()
    except Exception as e:
        logger.error(f"Federation shutdown error: {e}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
