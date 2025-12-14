#!/usr/bin/env python3
"""
🌐 Shared Mesh Networking Component for NeuroLinux Deployments

Hardware-agnostic mesh networking usable across:
- Drone (swarm coordination)
- Automotive (V2V, V2I communication)
- Smart City (sensor networks)
- Droid (multi-robot coordination)

Features:
- UDP multicast peer discovery
- Direct peer-to-peer messaging
- Message acknowledgment and retry
- Leader election (Bully algorithm)
- Heartbeat monitoring
- Network topology tracking
- Broadcast and unicast messaging
"""

import asyncio
import logging
import time
import json
import socket
import struct
import uuid
from typing import Optional, Dict, Any, List, Tuple, Callable, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque

logger = logging.getLogger(__name__)


class MessageType(Enum):
    """Mesh network message types"""
    DISCOVERY = "discovery"
    HEARTBEAT = "heartbeat"
    DATA = "data"
    COMMAND = "command"
    ACK = "ack"
    ELECTION = "election"
    VICTORY = "victory"
    SYNC = "sync"


class PeerStatus(Enum):
    """Peer connection status"""
    UNKNOWN = "unknown"
    DISCOVERED = "discovered"
    CONNECTED = "connected"
    LOST = "lost"


@dataclass
class Peer:
    """Network peer information"""
    peer_id: str
    address: str
    port: int
    status: PeerStatus = PeerStatus.UNKNOWN
    last_seen: float = 0.0
    latency_ms: float = 0.0
    capabilities: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    message_count: int = 0
    
    def is_alive(self, timeout: float = 5.0) -> bool:
        return time.time() - self.last_seen < timeout
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "peer_id": self.peer_id,
            "address": self.address,
            "port": self.port,
            "status": self.status.value,
            "last_seen": self.last_seen,
            "latency_ms": self.latency_ms,
            "capabilities": self.capabilities,
            "alive": self.is_alive()
        }


@dataclass
class MeshMessage:
    """Network message"""
    msg_id: str
    msg_type: MessageType
    sender_id: str
    payload: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    ttl: int = 5
    requires_ack: bool = False
    target_id: Optional[str] = None  # None = broadcast
    
    def to_bytes(self) -> bytes:
        data = {
            "msg_id": self.msg_id,
            "msg_type": self.msg_type.value,
            "sender_id": self.sender_id,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
            "requires_ack": self.requires_ack,
            "target_id": self.target_id
        }
        return json.dumps(data).encode('utf-8')
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'MeshMessage':
        d = json.loads(data.decode('utf-8'))
        return cls(
            msg_id=d["msg_id"],
            msg_type=MessageType(d["msg_type"]),
            sender_id=d["sender_id"],
            payload=d["payload"],
            timestamp=d["timestamp"],
            ttl=d["ttl"],
            requires_ack=d.get("requires_ack", False),
            target_id=d.get("target_id")
        )


class MeshComponent:
    """
    Shared mesh networking component
    
    Usage:
        mesh = MeshComponent(node_id="drone_1")
        await mesh.start()
        
        # Register message handler
        mesh.on_message = my_handler
        
        # Send messages
        await mesh.broadcast({"type": "status", "data": {...}})
        await mesh.send_to("drone_2", {"type": "command", "action": "follow"})
        
        # Get peers
        peers = mesh.get_peers()
    """
    
    # Default multicast settings
    DEFAULT_MULTICAST_GROUP = "239.255.42.99"
    DEFAULT_MULTICAST_PORT = 5555
    DEFAULT_UNICAST_PORT = 5556
    
    def __init__(
        self,
        node_id: Optional[str] = None,
        multicast_group: str = DEFAULT_MULTICAST_GROUP,
        multicast_port: int = DEFAULT_MULTICAST_PORT,
        unicast_port: int = DEFAULT_UNICAST_PORT,
        heartbeat_interval: float = 1.0,
        peer_timeout: float = 5.0,
        capabilities: Optional[List[str]] = None
    ):
        self.node_id = node_id or f"node_{uuid.uuid4().hex[:8]}"
        self.multicast_group = multicast_group
        self.multicast_port = multicast_port
        self.unicast_port = unicast_port
        self.heartbeat_interval = heartbeat_interval
        self.peer_timeout = peer_timeout
        self.capabilities = capabilities or []
        
        # Network state
        self.peers: Dict[str, Peer] = {}
        self.running = False
        self.leader_id: Optional[str] = None
        self.is_leader = False
        
        # Sockets
        self.multicast_socket: Optional[socket.socket] = None
        self.unicast_socket: Optional[socket.socket] = None
        
        # Message tracking
        self.pending_acks: Dict[str, Tuple[MeshMessage, float, int]] = {}  # msg_id -> (msg, sent_time, retries)
        self.received_ids: Set[str] = set()
        self.message_history: deque = deque(maxlen=1000)
        
        # Callbacks
        self.on_message: Optional[Callable[[MeshMessage, Peer], None]] = None
        self.on_peer_joined: Optional[Callable[[Peer], None]] = None
        self.on_peer_left: Optional[Callable[[Peer], None]] = None
        self.on_leader_change: Optional[Callable[[str], None]] = None
        
        # Message handlers by type
        self._handlers: Dict[MessageType, List[Callable]] = {}
        
    async def start(self) -> bool:
        """Start mesh networking"""
        try:
            # Setup multicast socket for discovery
            self.multicast_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            self.multicast_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            
            try:
                self.multicast_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            except AttributeError:
                pass
            
            self.multicast_socket.bind(('', self.multicast_port))
            
            # Join multicast group
            mreq = struct.pack("4sl", socket.inet_aton(self.multicast_group), socket.INADDR_ANY)
            self.multicast_socket.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
            self.multicast_socket.setblocking(False)
            
            # Setup unicast socket for direct messages
            self.unicast_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.unicast_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.unicast_socket.bind(('', self.unicast_port))
            self.unicast_socket.setblocking(False)
            
            self.running = True
            
            # Start background tasks
            asyncio.create_task(self._receive_multicast())
            asyncio.create_task(self._receive_unicast())
            asyncio.create_task(self._heartbeat_loop())
            asyncio.create_task(self._peer_monitor())
            asyncio.create_task(self._ack_monitor())
            
            logger.info(f"Mesh started: {self.node_id} on {self.multicast_group}:{self.multicast_port}")
            
            # Announce presence
            await self._send_discovery()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to start mesh: {e}")
            return False
    
    async def stop(self):
        """Stop mesh networking"""
        self.running = False
        
        if self.multicast_socket:
            self.multicast_socket.close()
        if self.unicast_socket:
            self.unicast_socket.close()
        
        logger.info("Mesh stopped")
    
    async def _receive_multicast(self):
        """Receive multicast messages"""
        while self.running:
            try:
                loop = asyncio.get_event_loop()
                data, addr = await loop.sock_recvfrom(self.multicast_socket, 65535)
                await self._handle_message(data, addr)
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self.running:
                    logger.error(f"Multicast receive error: {e}")
                await asyncio.sleep(0.1)
    
    async def _receive_unicast(self):
        """Receive unicast messages"""
        while self.running:
            try:
                loop = asyncio.get_event_loop()
                data, addr = await loop.sock_recvfrom(self.unicast_socket, 65535)
                await self._handle_message(data, addr)
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self.running:
                    logger.error(f"Unicast receive error: {e}")
                await asyncio.sleep(0.1)
    
    async def _handle_message(self, data: bytes, addr: Tuple[str, int]):
        """Handle incoming message"""
        try:
            msg = MeshMessage.from_bytes(data)
            
            # Ignore own messages
            if msg.sender_id == self.node_id:
                return
            
            # Ignore duplicates
            if msg.msg_id in self.received_ids:
                return
            self.received_ids.add(msg.msg_id)
            
            # Trim received IDs set
            if len(self.received_ids) > 10000:
                self.received_ids = set(list(self.received_ids)[-5000:])
            
            # Update peer info
            peer = self._update_peer(msg.sender_id, addr[0], addr[1])
            
            # Handle by message type
            if msg.msg_type == MessageType.DISCOVERY:
                await self._handle_discovery(msg, peer)
            elif msg.msg_type == MessageType.HEARTBEAT:
                await self._handle_heartbeat(msg, peer)
            elif msg.msg_type == MessageType.ACK:
                await self._handle_ack(msg)
            elif msg.msg_type == MessageType.ELECTION:
                await self._handle_election(msg, peer)
            elif msg.msg_type == MessageType.VICTORY:
                await self._handle_victory(msg, peer)
            else:
                # Data or command message
                if msg.requires_ack:
                    await self._send_ack(msg, peer)
                
                # Call registered handlers
                if msg.msg_type in self._handlers:
                    for handler in self._handlers[msg.msg_type]:
                        try:
                            handler(msg, peer)
                        except Exception as e:
                            logger.error(f"Handler error: {e}")
                
                # Call general callback
                if self.on_message:
                    self.on_message(msg, peer)
            
            # Store in history
            self.message_history.append({
                "msg_id": msg.msg_id,
                "type": msg.msg_type.value,
                "sender": msg.sender_id,
                "time": time.time()
            })
            
        except Exception as e:
            logger.error(f"Message handling error: {e}")
    
    def _update_peer(self, peer_id: str, address: str, port: int) -> Peer:
        """Update or create peer"""
        if peer_id not in self.peers:
            peer = Peer(
                peer_id=peer_id,
                address=address,
                port=port,
                status=PeerStatus.DISCOVERED,
                last_seen=time.time()
            )
            self.peers[peer_id] = peer
            
            if self.on_peer_joined:
                self.on_peer_joined(peer)
            
            logger.info(f"New peer discovered: {peer_id} at {address}:{port}")
        else:
            peer = self.peers[peer_id]
            peer.address = address
            peer.last_seen = time.time()
            peer.status = PeerStatus.CONNECTED
        
        return peer
    
    async def _send_discovery(self):
        """Send discovery announcement"""
        msg = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.DISCOVERY,
            sender_id=self.node_id,
            payload={
                "capabilities": self.capabilities,
                "unicast_port": self.unicast_port
            }
        )
        await self._multicast(msg)
    
    async def _handle_discovery(self, msg: MeshMessage, peer: Peer):
        """Handle discovery message"""
        peer.capabilities = msg.payload.get("capabilities", [])
        peer.metadata["unicast_port"] = msg.payload.get("unicast_port", self.unicast_port)
        
        # Respond with our discovery
        await self._send_discovery()
    
    async def _heartbeat_loop(self):
        """Send periodic heartbeats"""
        while self.running:
            msg = MeshMessage(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.HEARTBEAT,
                sender_id=self.node_id,
                payload={
                    "timestamp": time.time(),
                    "peer_count": len(self.peers),
                    "is_leader": self.is_leader
                }
            )
            await self._multicast(msg)
            await asyncio.sleep(self.heartbeat_interval)
    
    async def _handle_heartbeat(self, msg: MeshMessage, peer: Peer):
        """Handle heartbeat message"""
        # Calculate latency
        if "timestamp" in msg.payload:
            latency = (time.time() - msg.payload["timestamp"]) * 1000
            peer.latency_ms = latency
    
    async def _peer_monitor(self):
        """Monitor peer health"""
        while self.running:
            now = time.time()
            lost_peers = []
            
            for peer_id, peer in self.peers.items():
                if not peer.is_alive(self.peer_timeout):
                    if peer.status != PeerStatus.LOST:
                        peer.status = PeerStatus.LOST
                        lost_peers.append(peer)
            
            for peer in lost_peers:
                logger.warning(f"Peer lost: {peer.peer_id}")
                if self.on_peer_left:
                    self.on_peer_left(peer)
                
                # If leader was lost, start election
                if peer.peer_id == self.leader_id:
                    await self.start_election()
            
            await asyncio.sleep(1.0)
    
    async def _ack_monitor(self):
        """Monitor pending acknowledgments and retry"""
        while self.running:
            now = time.time()
            to_retry = []
            to_remove = []
            
            for msg_id, (msg, sent_time, retries) in self.pending_acks.items():
                if now - sent_time > 2.0:  # 2 second timeout
                    if retries < 3:
                        to_retry.append(msg_id)
                    else:
                        to_remove.append(msg_id)
                        logger.warning(f"Message {msg_id} failed after 3 retries")
            
            for msg_id in to_retry:
                msg, _, retries = self.pending_acks[msg_id]
                self.pending_acks[msg_id] = (msg, now, retries + 1)
                if msg.target_id:
                    await self._unicast(msg, msg.target_id)
                else:
                    await self._multicast(msg)
            
            for msg_id in to_remove:
                del self.pending_acks[msg_id]
            
            await asyncio.sleep(0.5)
    
    async def _send_ack(self, original_msg: MeshMessage, peer: Peer):
        """Send acknowledgment"""
        ack = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.ACK,
            sender_id=self.node_id,
            payload={"ack_for": original_msg.msg_id},
            target_id=peer.peer_id
        )
        await self._unicast(ack, peer.peer_id)
    
    async def _handle_ack(self, msg: MeshMessage):
        """Handle acknowledgment"""
        ack_for = msg.payload.get("ack_for")
        if ack_for in self.pending_acks:
            del self.pending_acks[ack_for]
    
    async def _multicast(self, msg: MeshMessage):
        """Send multicast message"""
        if not self.multicast_socket:
            return
        
        try:
            data = msg.to_bytes()
            self.multicast_socket.sendto(data, (self.multicast_group, self.multicast_port))
        except Exception as e:
            logger.error(f"Multicast send error: {e}")
    
    async def _unicast(self, msg: MeshMessage, target_id: str):
        """Send unicast message to specific peer"""
        if target_id not in self.peers:
            logger.warning(f"Unknown peer: {target_id}")
            return
        
        peer = self.peers[target_id]
        port = peer.metadata.get("unicast_port", self.unicast_port)
        
        try:
            data = msg.to_bytes()
            self.unicast_socket.sendto(data, (peer.address, port))
        except Exception as e:
            logger.error(f"Unicast send error: {e}")
    
    # ==================== PUBLIC API ====================
    
    async def broadcast(self, payload: Dict[str, Any], requires_ack: bool = False) -> str:
        """Broadcast message to all peers"""
        msg = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.DATA,
            sender_id=self.node_id,
            payload=payload,
            requires_ack=requires_ack
        )
        
        if requires_ack:
            self.pending_acks[msg.msg_id] = (msg, time.time(), 0)
        
        await self._multicast(msg)
        return msg.msg_id
    
    async def send_to(self, target_id: str, payload: Dict[str, Any], requires_ack: bool = True) -> str:
        """Send message to specific peer"""
        msg = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.DATA,
            sender_id=self.node_id,
            payload=payload,
            requires_ack=requires_ack,
            target_id=target_id
        )
        
        if requires_ack:
            self.pending_acks[msg.msg_id] = (msg, time.time(), 0)
        
        await self._unicast(msg, target_id)
        return msg.msg_id
    
    async def send_command(self, target_id: str, command: str, params: Dict[str, Any] = None) -> str:
        """Send command to specific peer"""
        msg = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.COMMAND,
            sender_id=self.node_id,
            payload={"command": command, "params": params or {}},
            requires_ack=True,
            target_id=target_id
        )
        
        self.pending_acks[msg.msg_id] = (msg, time.time(), 0)
        await self._unicast(msg, target_id)
        return msg.msg_id
    
    def register_handler(self, msg_type: MessageType, handler: Callable):
        """Register message handler"""
        if msg_type not in self._handlers:
            self._handlers[msg_type] = []
        self._handlers[msg_type].append(handler)
    
    def get_peers(self, alive_only: bool = True) -> List[Peer]:
        """Get list of peers"""
        if alive_only:
            return [p for p in self.peers.values() if p.is_alive(self.peer_timeout)]
        return list(self.peers.values())
    
    def get_peer(self, peer_id: str) -> Optional[Peer]:
        """Get specific peer"""
        return self.peers.get(peer_id)
    
    # ==================== LEADER ELECTION ====================
    
    async def start_election(self):
        """Start leader election (Bully algorithm)"""
        logger.info(f"Starting election from {self.node_id}")
        
        # Find peers with higher IDs
        higher_peers = [p for p in self.get_peers() if p.peer_id > self.node_id]
        
        if not higher_peers:
            # We have highest ID, declare victory
            await self._declare_victory()
        else:
            # Send election messages to higher peers
            msg = MeshMessage(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.ELECTION,
                sender_id=self.node_id,
                payload={}
            )
            
            for peer in higher_peers:
                await self._unicast(msg, peer.peer_id)
            
            # Wait for response
            await asyncio.sleep(3.0)
            
            # If no victory message received, declare ourselves
            if self.leader_id is None or not self.peers.get(self.leader_id, Peer("", "", 0)).is_alive():
                await self._declare_victory()
    
    async def _handle_election(self, msg: MeshMessage, peer: Peer):
        """Handle election message"""
        # Respond if we have higher ID
        if self.node_id > msg.sender_id:
            # Send OK response
            response = MeshMessage(
                msg_id=str(uuid.uuid4()),
                msg_type=MessageType.DATA,
                sender_id=self.node_id,
                payload={"election_ok": True},
                target_id=msg.sender_id
            )
            await self._unicast(response, msg.sender_id)
            
            # Start our own election
            await self.start_election()
    
    async def _declare_victory(self):
        """Declare ourselves as leader"""
        self.is_leader = True
        self.leader_id = self.node_id
        
        logger.info(f"Declaring victory: {self.node_id} is now leader")
        
        msg = MeshMessage(
            msg_id=str(uuid.uuid4()),
            msg_type=MessageType.VICTORY,
            sender_id=self.node_id,
            payload={"leader_id": self.node_id}
        )
        await self._multicast(msg)
        
        if self.on_leader_change:
            self.on_leader_change(self.node_id)
    
    async def _handle_victory(self, msg: MeshMessage, peer: Peer):
        """Handle victory message"""
        new_leader = msg.payload.get("leader_id")
        
        if new_leader != self.leader_id:
            self.leader_id = new_leader
            self.is_leader = (new_leader == self.node_id)
            
            logger.info(f"New leader: {new_leader}")
            
            if self.on_leader_change:
                self.on_leader_change(new_leader)
    
    def get_leader(self) -> Optional[str]:
        """Get current leader ID"""
        return self.leader_id
    
    def am_i_leader(self) -> bool:
        """Check if this node is the leader"""
        return self.is_leader
    
    # ==================== STATS ====================
    
    def get_stats(self) -> Dict[str, Any]:
        """Get network statistics"""
        alive_peers = self.get_peers(alive_only=True)
        return {
            "node_id": self.node_id,
            "peer_count": len(alive_peers),
            "total_peers_seen": len(self.peers),
            "is_leader": self.is_leader,
            "leader_id": self.leader_id,
            "pending_acks": len(self.pending_acks),
            "messages_received": len(self.message_history),
            "avg_latency_ms": sum(p.latency_ms for p in alive_peers) / len(alive_peers) if alive_peers else 0
        }


# Deployment-specific mesh configurations

class DroneMesh(MeshComponent):
    """Mesh component configured for drone swarm"""
    
    def __init__(self, drone_id: str, **kwargs):
        super().__init__(
            node_id=drone_id,
            capabilities=["flight", "camera", "gps"],
            **kwargs
        )
        self.formation_position: Optional[Tuple[float, float, float]] = None
        
    async def broadcast_position(self, lat: float, lon: float, alt: float, heading: float):
        """Broadcast current position to swarm"""
        await self.broadcast({
            "type": "position",
            "lat": lat,
            "lon": lon,
            "alt": alt,
            "heading": heading,
            "timestamp": time.time()
        })
    
    async def request_formation(self, formation_type: str, center: Tuple[float, float, float]):
        """Request formation from leader"""
        if not self.is_leader:
            return
        
        await self.broadcast({
            "type": "formation_command",
            "formation": formation_type,
            "center": center
        }, requires_ack=True)


class AutomotiveMesh(MeshComponent):
    """Mesh component configured for V2V/V2I"""
    
    def __init__(self, vehicle_id: str, **kwargs):
        super().__init__(
            node_id=vehicle_id,
            capabilities=["v2v", "gps", "sensors"],
            **kwargs
        )
        
    async def broadcast_status(self, lat: float, lon: float, speed: float, heading: float):
        """Broadcast vehicle status (Basic Safety Message)"""
        await self.broadcast({
            "type": "bsm",
            "lat": lat,
            "lon": lon,
            "speed": speed,
            "heading": heading,
            "timestamp": time.time()
        })
    
    async def send_hazard_warning(self, hazard_type: str, lat: float, lon: float):
        """Broadcast hazard warning"""
        await self.broadcast({
            "type": "hazard",
            "hazard_type": hazard_type,
            "lat": lat,
            "lon": lon,
            "timestamp": time.time()
        }, requires_ack=True)


class SmartCityMesh(MeshComponent):
    """Mesh component configured for smart city sensors"""
    
    def __init__(self, sensor_id: str, sensor_type: str, **kwargs):
        super().__init__(
            node_id=sensor_id,
            capabilities=[sensor_type, "telemetry"],
            **kwargs
        )
        self.sensor_type = sensor_type
        
    async def report_data(self, data: Dict[str, Any]):
        """Report sensor data"""
        await self.broadcast({
            "type": "sensor_data",
            "sensor_type": self.sensor_type,
            "data": data,
            "timestamp": time.time()
        })
    
    async def report_alert(self, alert_type: str, severity: str, details: Dict[str, Any]):
        """Report alert"""
        await self.broadcast({
            "type": "alert",
            "alert_type": alert_type,
            "severity": severity,
            "details": details,
            "timestamp": time.time()
        }, requires_ack=True)
