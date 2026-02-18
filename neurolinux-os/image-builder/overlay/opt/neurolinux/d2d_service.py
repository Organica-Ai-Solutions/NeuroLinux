#!/usr/bin/env python3
"""
NeuroLinux Device-to-Device (D2D) Communication Service

Direct peer-to-peer communication between NeuroLinux devices without requiring
a central hub. Enables swarm coordination, distributed inference, and resilient
edge computing.

Architecture:
- UDP Multicast for discovery and broadcast (low latency, unreliable)
- TCP Direct for reliable commands and data transfer
- mDNS integration with existing federation service
- WebSocket for bidirectional streaming (optional)

Port Assignments:
- 5555: UDP Multicast (discovery, broadcast)
- 5600-5699: UDP Direct (point-to-point, low latency)
- 5700: TCP Direct (reliable commands)
- 5800: WebSocket (streaming, optional)

Author: NeuroLinux Team
License: Apache 2.0
"""

import asyncio
import socket
import struct
import json
import time
import uuid
import hashlib
import logging
import os
from typing import Dict, List, Optional, Callable, Any, Tuple, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque
from datetime import datetime

# FastAPI for HTTP API
try:
    from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
    from fastapi.middleware.cors import CORSMiddleware
    import uvicorn
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("d2d_service")


# ============ MESSAGE TYPES ============

class D2DMessageType(Enum):
    """Device-to-device message types"""
    # Discovery & Health
    DISCOVERY = "discovery"          # Announce presence
    HEARTBEAT = "heartbeat"          # Periodic health check
    LEAVE = "leave"                  # Leaving network
    
    # Commands
    COMMAND = "command"              # Generic command
    REQUEST = "request"              # Request data/action
    RESPONSE = "response"            # Response to request
    ACK = "ack"                      # Acknowledgment
    
    # Data Sharing
    TELEMETRY = "telemetry"          # Sensor/state data
    INFERENCE = "inference"          # AI inference result
    MODEL_SYNC = "model_sync"        # Model weight sync
    OBSERVATION = "observation"      # Learning observation
    
    # Coordination
    TASK = "task"                    # Task assignment
    TASK_RESULT = "task_result"      # Task completion
    ELECTION = "election"            # Leader election
    CONSENSUS = "consensus"          # Distributed consensus
    
    # Emergency
    EMERGENCY = "emergency"          # Emergency broadcast
    ALERT = "alert"                  # Alert notification


@dataclass
class D2DMessage:
    """Message structure for D2D communication"""
    msg_id: str
    msg_type: D2DMessageType
    sender_id: str
    sender_ip: str
    target_id: Optional[str]  # None = broadcast
    payload: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    ttl: int = 3  # Hops for forwarding
    requires_ack: bool = False
    priority: int = 5  # 1=highest, 10=lowest
    
    def to_bytes(self) -> bytes:
        """Serialize to bytes"""
        data = {
            "msg_id": self.msg_id,
            "msg_type": self.msg_type.value,
            "sender_id": self.sender_id,
            "sender_ip": self.sender_ip,
            "target_id": self.target_id,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
            "requires_ack": self.requires_ack,
            "priority": self.priority
        }
        return json.dumps(data).encode('utf-8')
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'D2DMessage':
        """Deserialize from bytes"""
        obj = json.loads(data.decode('utf-8'))
        return cls(
            msg_id=obj["msg_id"],
            msg_type=D2DMessageType(obj["msg_type"]),
            sender_id=obj["sender_id"],
            sender_ip=obj.get("sender_ip", "unknown"),
            target_id=obj.get("target_id"),
            payload=obj["payload"],
            timestamp=obj.get("timestamp", time.time()),
            ttl=obj.get("ttl", 3),
            requires_ack=obj.get("requires_ack", False),
            priority=obj.get("priority", 5)
        )


@dataclass
class Peer:
    """Information about a connected peer device"""
    device_id: str
    device_name: str
    ip_address: str
    udp_port: int
    tcp_port: int
    platform: str  # raspberrypi5, jetson-orin-nano, x86-64
    capabilities: List[str]  # vision, audio, can_bus, gpu, etc.
    last_seen: float = field(default_factory=time.time)
    latency_ms: float = 0.0
    message_count: int = 0
    is_alive: bool = True
    trust_score: float = 1.0


# ============ D2D SERVICE ============

class D2DService:
    """
    Device-to-Device Communication Service
    
    Enables direct communication between NeuroLinux devices:
    - UDP multicast for discovery and broadcast
    - UDP direct for low-latency point-to-point
    - TCP for reliable command delivery
    """
    
    # Network configuration
    MULTICAST_GROUP = "239.255.42.99"
    MULTICAST_PORT = 5555
    UDP_PORT_BASE = 5600
    TCP_PORT = 5700
    
    # Timing
    DISCOVERY_INTERVAL = 5.0
    HEARTBEAT_INTERVAL = 2.0
    PEER_TIMEOUT = 15.0
    ACK_TIMEOUT = 3.0
    MAX_RETRIES = 3
    
    def __init__(
        self,
        device_id: str = None,
        device_name: str = None,
        platform: str = "raspberrypi5",
        capabilities: List[str] = None
    ):
        self.device_id = device_id or f"neurolinux-{uuid.uuid4().hex[:8]}"
        self.device_name = device_name or socket.gethostname()
        self.platform = platform
        self.capabilities = capabilities or ["basic"]
        
        # Get local IP
        self.local_ip = self._get_local_ip()
        self.udp_port = self.UDP_PORT_BASE + hash(self.device_id) % 100
        self.tcp_port = self.TCP_PORT
        
        # Peer tracking
        self.peers: Dict[str, Peer] = {}
        
        # Message handling
        self.handlers: Dict[D2DMessageType, List[Callable]] = {t: [] for t in D2DMessageType}
        self.pending_acks: Dict[str, D2DMessage] = {}
        self.seen_messages: deque = deque(maxlen=1000)
        self.message_queue: asyncio.Queue = None
        
        # Sockets
        self._mcast_sock: Optional[socket.socket] = None
        self._udp_sock: Optional[socket.socket] = None
        self._tcp_server: Optional[asyncio.Server] = None
        
        # State
        self._running = False
        self._msg_counter = 0
        
        # Statistics
        self.stats = {
            "messages_sent": 0,
            "messages_received": 0,
            "bytes_sent": 0,
            "bytes_received": 0,
            "peers_discovered": 0,
            "start_time": None
        }
        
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
    
    def _generate_msg_id(self) -> str:
        """Generate unique message ID"""
        self._msg_counter += 1
        return f"{self.device_id}:{self._msg_counter}:{int(time.time()*1000)}"
    
    # ============ LIFECYCLE ============
    
    async def start(self):
        """Start D2D service"""
        self._running = True
        self.message_queue = asyncio.Queue()
        self.stats["start_time"] = time.time()
        
        # Setup multicast socket
        try:
            self._mcast_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self._mcast_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                self._mcast_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except AttributeError:
                pass  # Windows doesn't have SO_REUSEPORT
            self._mcast_sock.bind(('', self.MULTICAST_PORT))
            
            # Join multicast group
            mreq = struct.pack("4sl", socket.inet_aton(self.MULTICAST_GROUP), socket.INADDR_ANY)
            self._mcast_sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            self._mcast_sock.setblocking(False)
            logger.info(f"Multicast socket bound to {self.MULTICAST_GROUP}:{self.MULTICAST_PORT}")
        except Exception as e:
            logger.error(f"Failed to setup multicast: {e}")
        
        # Setup UDP direct socket
        try:
            self._udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self._udp_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._udp_sock.bind(('', self.udp_port))
            self._udp_sock.setblocking(False)
            logger.info(f"UDP socket bound to port {self.udp_port}")
        except Exception as e:
            logger.error(f"Failed to setup UDP: {e}")
        
        # Setup TCP server
        try:
            self._tcp_server = await asyncio.start_server(
                self._handle_tcp_connection,
                '0.0.0.0',
                self.tcp_port
            )
            logger.info(f"TCP server listening on port {self.tcp_port}")
        except Exception as e:
            logger.error(f"Failed to setup TCP: {e}")
        
        # Start background tasks
        asyncio.create_task(self._receive_multicast())
        asyncio.create_task(self._receive_udp())
        asyncio.create_task(self._discovery_loop())
        asyncio.create_task(self._heartbeat_loop())
        asyncio.create_task(self._peer_monitor())
        asyncio.create_task(self._retry_pending())
        asyncio.create_task(self._process_queue())
        
        logger.info(f"D2D Service started: {self.device_id} ({self.local_ip})")
        
    async def stop(self):
        """Stop D2D service"""
        self._running = False
        
        # Announce departure
        await self.broadcast(D2DMessageType.LEAVE, {"reason": "shutdown"})
        await asyncio.sleep(0.1)
        
        if self._mcast_sock:
            self._mcast_sock.close()
        if self._udp_sock:
            self._udp_sock.close()
        if self._tcp_server:
            self._tcp_server.close()
            
        logger.info(f"D2D Service stopped: {self.device_id}")
    
    # ============ SENDING ============
    
    async def broadcast(
        self,
        msg_type: D2DMessageType,
        payload: Dict[str, Any],
        priority: int = 5
    ) -> str:
        """Broadcast message to all peers via multicast"""
        msg = D2DMessage(
            msg_id=self._generate_msg_id(),
            msg_type=msg_type,
            sender_id=self.device_id,
            sender_ip=self.local_ip,
            target_id=None,
            payload=payload,
            priority=priority
        )
        
        data = msg.to_bytes()
        if self._mcast_sock:
            self._mcast_sock.sendto(data, (self.MULTICAST_GROUP, self.MULTICAST_PORT))
            self.stats["messages_sent"] += 1
            self.stats["bytes_sent"] += len(data)
            
        return msg.msg_id
    
    async def send_udp(
        self,
        target_id: str,
        msg_type: D2DMessageType,
        payload: Dict[str, Any],
        requires_ack: bool = False
    ) -> Optional[str]:
        """Send UDP message to specific peer (low latency, unreliable)"""
        if target_id not in self.peers:
            logger.warning(f"Unknown peer: {target_id}")
            return None
            
        peer = self.peers[target_id]
        
        msg = D2DMessage(
            msg_id=self._generate_msg_id(),
            msg_type=msg_type,
            sender_id=self.device_id,
            sender_ip=self.local_ip,
            target_id=target_id,
            payload=payload,
            requires_ack=requires_ack
        )
        
        data = msg.to_bytes()
        if self._udp_sock:
            self._udp_sock.sendto(data, (peer.ip_address, peer.udp_port))
            self.stats["messages_sent"] += 1
            self.stats["bytes_sent"] += len(data)
            
            if requires_ack:
                self.pending_acks[msg.msg_id] = msg
                
        return msg.msg_id
    
    async def send_tcp(
        self,
        target_id: str,
        msg_type: D2DMessageType,
        payload: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Send TCP message to specific peer (reliable, with response)"""
        if target_id not in self.peers:
            logger.warning(f"Unknown peer: {target_id}")
            return None
            
        peer = self.peers[target_id]
        
        msg = D2DMessage(
            msg_id=self._generate_msg_id(),
            msg_type=msg_type,
            sender_id=self.device_id,
            sender_ip=self.local_ip,
            target_id=target_id,
            payload=payload,
            requires_ack=True
        )
        
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(peer.ip_address, peer.tcp_port),
                timeout=5.0
            )
            
            data = msg.to_bytes()
            writer.write(len(data).to_bytes(4, 'big') + data)
            await writer.drain()
            
            # Wait for response
            length_bytes = await asyncio.wait_for(reader.read(4), timeout=10.0)
            if length_bytes:
                length = int.from_bytes(length_bytes, 'big')
                response_data = await reader.read(length)
                response = D2DMessage.from_bytes(response_data)
                
                writer.close()
                await writer.wait_closed()
                
                self.stats["messages_sent"] += 1
                self.stats["bytes_sent"] += len(data)
                
                return response.payload
                
        except Exception as e:
            logger.error(f"TCP send failed to {target_id}: {e}")
            
        return None
    
    # ============ RECEIVING ============
    
    async def _receive_multicast(self):
        """Receive multicast messages"""
        loop = asyncio.get_event_loop()
        
        while self._running:
            try:
                if self._mcast_sock:
                    data, addr = await loop.sock_recvfrom(self._mcast_sock, 65535)
                    await self.message_queue.put((data, addr, "multicast"))
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self._running:
                    await asyncio.sleep(0.1)
    
    async def _receive_udp(self):
        """Receive direct UDP messages"""
        loop = asyncio.get_event_loop()
        
        while self._running:
            try:
                if self._udp_sock:
                    data, addr = await loop.sock_recvfrom(self._udp_sock, 65535)
                    await self.message_queue.put((data, addr, "udp"))
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self._running:
                    await asyncio.sleep(0.1)
    
    async def _handle_tcp_connection(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle incoming TCP connection"""
        addr = writer.get_extra_info('peername')
        try:
            # Read message length
            length_bytes = await asyncio.wait_for(reader.read(4), timeout=30.0)
            if not length_bytes:
                return
                
            length = int.from_bytes(length_bytes, 'big')
            data = await reader.read(length)
            
            msg = D2DMessage.from_bytes(data)
            self.stats["messages_received"] += 1
            self.stats["bytes_received"] += len(data)
            
            # Process message
            response_payload = await self._process_message(msg, addr)
            
            # Send response
            response = D2DMessage(
                msg_id=self._generate_msg_id(),
                msg_type=D2DMessageType.RESPONSE,
                sender_id=self.device_id,
                sender_ip=self.local_ip,
                target_id=msg.sender_id,
                payload=response_payload or {"status": "ok"}
            )
            
            response_data = response.to_bytes()
            writer.write(len(response_data).to_bytes(4, 'big') + response_data)
            await writer.drain()
            
        except Exception as e:
            logger.error(f"TCP handler error: {e}")
        finally:
            writer.close()
            await writer.wait_closed()
    
    async def _process_queue(self):
        """Process message queue"""
        while self._running:
            try:
                data, addr, source = await asyncio.wait_for(
                    self.message_queue.get(),
                    timeout=1.0
                )
                await self._handle_message(data, addr, source)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Queue processing error: {e}")
    
    async def _handle_message(self, data: bytes, addr: Tuple[str, int], source: str):
        """Process received message"""
        try:
            msg = D2DMessage.from_bytes(data)
            
            # Ignore own messages
            if msg.sender_id == self.device_id:
                return
                
            # Ignore duplicates
            if msg.msg_id in self.seen_messages:
                return
            self.seen_messages.append(msg.msg_id)
            
            self.stats["messages_received"] += 1
            self.stats["bytes_received"] += len(data)
            
            # Update peer info
            await self._update_peer(msg, addr)
            
            # Handle ACK
            if msg.msg_type == D2DMessageType.ACK:
                if msg.payload.get("ack_id") in self.pending_acks:
                    del self.pending_acks[msg.payload["ack_id"]]
                return
            
            # Send ACK if required
            if msg.requires_ack and msg.target_id == self.device_id:
                await self.send_udp(
                    msg.sender_id,
                    D2DMessageType.ACK,
                    {"ack_id": msg.msg_id}
                )
            
            # Process message
            await self._process_message(msg, addr)
            
        except Exception as e:
            logger.error(f"Message handling error: {e}")
    
    async def _process_message(self, msg: D2DMessage, addr: Tuple[str, int]) -> Optional[Dict]:
        """Process message and call handlers"""
        # Call registered handlers
        for handler in self.handlers.get(msg.msg_type, []):
            try:
                result = handler(msg)
                if asyncio.iscoroutine(result):
                    result = await result
                if result:
                    return result
            except Exception as e:
                logger.error(f"Handler error for {msg.msg_type}: {e}")
        
        # Default handlers
        if msg.msg_type == D2DMessageType.REQUEST:
            return await self._handle_request(msg)
        elif msg.msg_type == D2DMessageType.COMMAND:
            return await self._handle_command(msg)
            
        return None
    
    async def _handle_request(self, msg: D2DMessage) -> Dict:
        """Handle request message"""
        request_type = msg.payload.get("type", "unknown")
        
        if request_type == "status":
            return {
                "device_id": self.device_id,
                "device_name": self.device_name,
                "platform": self.platform,
                "capabilities": self.capabilities,
                "peers": len(self.peers),
                "uptime": time.time() - self.stats["start_time"]
            }
        elif request_type == "peers":
            return {
                "peers": [asdict(p) for p in self.peers.values()]
            }
        elif request_type == "inference":
            # Forward to local inference service
            return {"status": "inference_not_implemented"}
            
        return {"status": "unknown_request"}
    
    async def _handle_command(self, msg: D2DMessage) -> Dict:
        """Handle command message"""
        command = msg.payload.get("command", "")
        
        if command == "ping":
            return {"pong": time.time()}
        elif command == "restart":
            # Would trigger restart
            return {"status": "restart_scheduled"}
            
        return {"status": "unknown_command"}
    
    # ============ PEER MANAGEMENT ============
    
    async def _update_peer(self, msg: D2DMessage, addr: Tuple[str, int]):
        """Update peer information from message"""
        peer_id = msg.sender_id
        
        if peer_id not in self.peers:
            # New peer discovered
            self.peers[peer_id] = Peer(
                device_id=peer_id,
                device_name=msg.payload.get("device_name", peer_id),
                ip_address=msg.sender_ip or addr[0],
                udp_port=msg.payload.get("udp_port", self.UDP_PORT_BASE),
                tcp_port=msg.payload.get("tcp_port", self.TCP_PORT),
                platform=msg.payload.get("platform", "unknown"),
                capabilities=msg.payload.get("capabilities", [])
            )
            self.stats["peers_discovered"] += 1
            logger.info(f"Discovered peer: {peer_id} ({msg.sender_ip})")
        
        # Update last seen
        peer = self.peers[peer_id]
        peer.last_seen = time.time()
        peer.message_count += 1
        peer.is_alive = True
    
    async def _discovery_loop(self):
        """Periodically announce presence"""
        while self._running:
            await self.broadcast(
                D2DMessageType.DISCOVERY,
                {
                    "device_name": self.device_name,
                    "platform": self.platform,
                    "capabilities": self.capabilities,
                    "udp_port": self.udp_port,
                    "tcp_port": self.tcp_port
                }
            )
            await asyncio.sleep(self.DISCOVERY_INTERVAL)
    
    async def _heartbeat_loop(self):
        """Send periodic heartbeats"""
        while self._running:
            await self.broadcast(
                D2DMessageType.HEARTBEAT,
                {
                    "peers": len(self.peers),
                    "uptime": time.time() - (self.stats["start_time"] or time.time())
                },
                priority=8
            )
            await asyncio.sleep(self.HEARTBEAT_INTERVAL)
    
    async def _peer_monitor(self):
        """Monitor peer health"""
        while self._running:
            now = time.time()
            dead_peers = []
            
            for peer_id, peer in self.peers.items():
                if now - peer.last_seen > self.PEER_TIMEOUT:
                    peer.is_alive = False
                    dead_peers.append(peer_id)
            
            for peer_id in dead_peers:
                logger.info(f"Peer timeout: {peer_id}")
                # Keep peer info but mark as dead
                
            await asyncio.sleep(self.PEER_TIMEOUT / 2)
    
    async def _retry_pending(self):
        """Retry pending ACKs"""
        while self._running:
            now = time.time()
            expired = []
            
            for msg_id, msg in self.pending_acks.items():
                if now - msg.timestamp > self.ACK_TIMEOUT:
                    expired.append(msg_id)
            
            for msg_id in expired:
                del self.pending_acks[msg_id]
                
            await asyncio.sleep(1.0)
    
    # ============ PUBLIC API ============
    
    def on(self, msg_type: D2DMessageType, handler: Callable):
        """Register message handler"""
        self.handlers[msg_type].append(handler)
    
    def get_peers(self) -> List[Dict]:
        """Get list of known peers"""
        return [asdict(p) for p in self.peers.values() if p.is_alive]
    
    def get_peer(self, peer_id: str) -> Optional[Dict]:
        """Get specific peer info"""
        if peer_id in self.peers:
            return asdict(self.peers[peer_id])
        return None
    
    def get_stats(self) -> Dict:
        """Get service statistics"""
        return {
            **self.stats,
            "active_peers": len([p for p in self.peers.values() if p.is_alive]),
            "total_peers": len(self.peers),
            "pending_acks": len(self.pending_acks)
        }


# ============ FASTAPI APP ============

if FASTAPI_AVAILABLE:
    app = FastAPI(
        title="NeuroLinux D2D Service",
        description="Device-to-Device Communication API",
        version="1.0.0"
    )
    
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Global service instance
    d2d_service: Optional[D2DService] = None
    
    @app.on_event("startup")
    async def startup():
        global d2d_service
        device_id = os.environ.get("NEUROLINUX_DEVICE_ID", f"neurolinux-{uuid.uuid4().hex[:8]}")
        d2d_service = D2DService(
            device_id=device_id,
            platform=os.environ.get("NEUROLINUX_PLATFORM", "raspberrypi5"),
            capabilities=os.environ.get("NEUROLINUX_CAPABILITIES", "basic,vision").split(",")
        )
        await d2d_service.start()
    
    @app.on_event("shutdown")
    async def shutdown():
        if d2d_service:
            await d2d_service.stop()
    
    @app.get("/health")
    async def health():
        return {"status": "healthy", "service": "d2d"}
    
    @app.get("/status")
    async def status():
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        return {
            "device_id": d2d_service.device_id,
            "device_name": d2d_service.device_name,
            "local_ip": d2d_service.local_ip,
            "platform": d2d_service.platform,
            "capabilities": d2d_service.capabilities,
            "stats": d2d_service.get_stats()
        }
    
    @app.get("/peers")
    async def get_peers():
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        return {"peers": d2d_service.get_peers()}
    
    @app.get("/peers/{peer_id}")
    async def get_peer(peer_id: str):
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        peer = d2d_service.get_peer(peer_id)
        if not peer:
            raise HTTPException(404, "Peer not found")
        return peer
    
    @app.post("/broadcast")
    async def broadcast(msg_type: str, payload: Dict[str, Any]):
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        try:
            msg_id = await d2d_service.broadcast(
                D2DMessageType(msg_type),
                payload
            )
            return {"msg_id": msg_id}
        except ValueError:
            raise HTTPException(400, f"Invalid message type: {msg_type}")
    
    @app.post("/send/{peer_id}")
    async def send_to_peer(peer_id: str, msg_type: str, payload: Dict[str, Any], reliable: bool = False):
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        try:
            if reliable:
                result = await d2d_service.send_tcp(peer_id, D2DMessageType(msg_type), payload)
                return {"result": result}
            else:
                msg_id = await d2d_service.send_udp(peer_id, D2DMessageType(msg_type), payload)
                return {"msg_id": msg_id}
        except ValueError:
            raise HTTPException(400, f"Invalid message type: {msg_type}")
    
    @app.post("/request/{peer_id}")
    async def request_from_peer(peer_id: str, request_type: str):
        if not d2d_service:
            raise HTTPException(503, "Service not started")
        result = await d2d_service.send_tcp(
            peer_id,
            D2DMessageType.REQUEST,
            {"type": request_type}
        )
        return result or {"error": "No response"}


# ============ MAIN ============

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="NeuroLinux D2D Service")
    parser.add_argument("--port", type=int, default=5800, help="HTTP API port")
    parser.add_argument("--device-id", type=str, help="Device ID")
    args = parser.parse_args()
    
    if args.device_id:
        os.environ["NEUROLINUX_DEVICE_ID"] = args.device_id
    
    if FASTAPI_AVAILABLE:
        uvicorn.run(app, host="0.0.0.0", port=args.port)
    else:
        print("FastAPI not available. Install with: pip install fastapi uvicorn")
        
        # Run standalone
        async def main():
            service = D2DService()
            await service.start()
            
            try:
                while True:
                    await asyncio.sleep(1)
                    print(f"Peers: {len(service.get_peers())}")
            except KeyboardInterrupt:
                await service.stop()
        
        asyncio.run(main())
