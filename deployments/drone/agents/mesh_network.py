#!/usr/bin/env python3
"""
NIS Protocol Mesh Network - Swarm Communication Layer

UDP multicast-based mesh network for drone swarm coordination.
Designed for NIS Protocol v4.1 swarm intelligence features.

Features:
- UDP multicast for discovery and broadcast
- Direct UDP for point-to-point messages
- Automatic peer discovery
- Message encryption (optional)
- Heartbeat and health monitoring
- Message acknowledgment and retry
"""

import asyncio
import socket
import struct
import json
import time
import hashlib
import logging
from typing import Dict, List, Optional, Callable, Any, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum
from collections import deque

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mesh_network")


class MessageType(Enum):
    """Mesh network message types"""
    DISCOVERY = "discovery"      # Announce presence
    HEARTBEAT = "heartbeat"      # Periodic health check
    LEAVE = "leave"              # Leaving swarm
    COMMAND = "command"          # Control command
    TELEMETRY = "telemetry"      # Position/state update
    TASK = "task"                # Task assignment
    ACK = "ack"                  # Acknowledgment
    ELECTION = "election"        # Leader election
    FORMATION = "formation"      # Formation command
    EMERGENCY = "emergency"      # Emergency broadcast


@dataclass
class MeshMessage:
    """Message structure for mesh communication"""
    msg_id: str
    msg_type: MessageType
    sender_id: str
    target_id: Optional[str]  # None = broadcast
    payload: Dict[str, Any]
    timestamp: float = field(default_factory=time.time)
    ttl: int = 3  # Time-to-live for forwarding
    requires_ack: bool = False
    
    def to_bytes(self) -> bytes:
        """Serialize message to bytes"""
        data = {
            "msg_id": self.msg_id,
            "msg_type": self.msg_type.value,
            "sender_id": self.sender_id,
            "target_id": self.target_id,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
            "requires_ack": self.requires_ack
        }
        return json.dumps(data).encode('utf-8')
    
    @classmethod
    def from_bytes(cls, data: bytes) -> 'MeshMessage':
        """Deserialize message from bytes"""
        obj = json.loads(data.decode('utf-8'))
        return cls(
            msg_id=obj["msg_id"],
            msg_type=MessageType(obj["msg_type"]),
            sender_id=obj["sender_id"],
            target_id=obj.get("target_id"),
            payload=obj["payload"],
            timestamp=obj["timestamp"],
            ttl=obj.get("ttl", 3),
            requires_ack=obj.get("requires_ack", False)
        )


@dataclass
class Peer:
    """Information about a mesh peer"""
    peer_id: str
    address: Tuple[str, int]
    last_seen: float = field(default_factory=time.time)
    latency_ms: float = 0.0
    message_count: int = 0
    is_alive: bool = True


class MeshNetwork:
    """
    UDP multicast mesh network for swarm communication.
    
    Uses multicast for discovery and broadcast,
    direct UDP for point-to-point messages.
    """
    
    # Multicast configuration
    MULTICAST_GROUP = "239.255.42.99"
    MULTICAST_PORT = 5555
    DIRECT_PORT_BASE = 5600
    
    # Timing
    DISCOVERY_INTERVAL = 2.0
    HEARTBEAT_INTERVAL = 1.0
    PEER_TIMEOUT = 5.0
    ACK_TIMEOUT = 2.0
    MAX_RETRIES = 3
    
    def __init__(
        self,
        node_id: str,
        multicast_group: str = None,
        multicast_port: int = None,
        direct_port: int = None
    ):
        self.node_id = node_id
        self.multicast_group = multicast_group or self.MULTICAST_GROUP
        self.multicast_port = multicast_port or self.MULTICAST_PORT
        self.direct_port = direct_port or (self.DIRECT_PORT_BASE + hash(node_id) % 100)
        
        # Peer tracking
        self.peers: Dict[str, Peer] = {}
        
        # Message handling
        self.handlers: Dict[MessageType, List[Callable]] = {t: [] for t in MessageType}
        self.pending_acks: Dict[str, MeshMessage] = {}
        self.seen_messages: deque = deque(maxlen=1000)
        
        # Sockets
        self._mcast_sock: Optional[socket.socket] = None
        self._direct_sock: Optional[socket.socket] = None
        
        # State
        self._running = False
        self._msg_counter = 0
        
    async def start(self):
        """Start mesh network"""
        self._running = True
        
        # Setup multicast socket
        self._mcast_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        self._mcast_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._mcast_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        self._mcast_sock.bind(('', self.multicast_port))
        
        # Join multicast group
        mreq = struct.pack("4sl", socket.inet_aton(self.multicast_group), socket.INADDR_ANY)
        self._mcast_sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
        self._mcast_sock.setblocking(False)
        
        # Setup direct UDP socket
        self._direct_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._direct_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._direct_sock.bind(('', self.direct_port))
        self._direct_sock.setblocking(False)
        
        # Start background tasks
        asyncio.create_task(self._receive_multicast())
        asyncio.create_task(self._receive_direct())
        asyncio.create_task(self._discovery_loop())
        asyncio.create_task(self._heartbeat_loop())
        asyncio.create_task(self._peer_monitor())
        asyncio.create_task(self._retry_pending())
        
        logger.info(f"Mesh network started: {self.node_id} (mcast:{self.multicast_port}, direct:{self.direct_port})")
        
    async def stop(self):
        """Stop mesh network"""
        self._running = False
        
        # Announce departure
        await self.broadcast(MessageType.LEAVE, {"reason": "shutdown"})
        await asyncio.sleep(0.1)
        
        if self._mcast_sock:
            self._mcast_sock.close()
        if self._direct_sock:
            self._direct_sock.close()
            
        logger.info(f"Mesh network stopped: {self.node_id}")
        
    def _generate_msg_id(self) -> str:
        """Generate unique message ID"""
        self._msg_counter += 1
        return f"{self.node_id}:{self._msg_counter}:{time.time()}"
        
    async def broadcast(
        self,
        msg_type: MessageType,
        payload: Dict[str, Any],
        requires_ack: bool = False
    ) -> str:
        """Broadcast message to all peers via multicast"""
        msg = MeshMessage(
            msg_id=self._generate_msg_id(),
            msg_type=msg_type,
            sender_id=self.node_id,
            target_id=None,
            payload=payload,
            requires_ack=requires_ack
        )
        
        data = msg.to_bytes()
        self._mcast_sock.sendto(data, (self.multicast_group, self.multicast_port))
        
        if requires_ack:
            self.pending_acks[msg.msg_id] = msg
            
        return msg.msg_id
        
    async def send_to(
        self,
        target_id: str,
        msg_type: MessageType,
        payload: Dict[str, Any],
        requires_ack: bool = True
    ) -> Optional[str]:
        """Send message to specific peer"""
        if target_id not in self.peers:
            logger.warning(f"Unknown peer: {target_id}")
            return None
            
        peer = self.peers[target_id]
        
        msg = MeshMessage(
            msg_id=self._generate_msg_id(),
            msg_type=msg_type,
            sender_id=self.node_id,
            target_id=target_id,
            payload=payload,
            requires_ack=requires_ack
        )
        
        data = msg.to_bytes()
        self._direct_sock.sendto(data, peer.address)
        
        if requires_ack:
            self.pending_acks[msg.msg_id] = msg
            
        return msg.msg_id
        
    async def _receive_multicast(self):
        """Receive multicast messages"""
        loop = asyncio.get_event_loop()
        
        while self._running:
            try:
                data, addr = await loop.sock_recvfrom(self._mcast_sock, 65535)
                await self._handle_message(data, addr)
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self._running:
                    logger.error(f"Multicast receive error: {e}")
                    await asyncio.sleep(0.1)
                    
    async def _receive_direct(self):
        """Receive direct UDP messages"""
        loop = asyncio.get_event_loop()
        
        while self._running:
            try:
                data, addr = await loop.sock_recvfrom(self._direct_sock, 65535)
                await self._handle_message(data, addr)
            except BlockingIOError:
                await asyncio.sleep(0.01)
            except Exception as e:
                if self._running:
                    logger.error(f"Direct receive error: {e}")
                    await asyncio.sleep(0.1)
                    
    async def _handle_message(self, data: bytes, addr: Tuple[str, int]):
        """Process received message"""
        try:
            msg = MeshMessage.from_bytes(data)
            
            # Ignore own messages
            if msg.sender_id == self.node_id:
                return
                
            # Ignore duplicates
            if msg.msg_id in self.seen_messages:
                return
            self.seen_messages.append(msg.msg_id)
            
            # Update peer info
            if msg.sender_id not in self.peers:
                self.peers[msg.sender_id] = Peer(
                    peer_id=msg.sender_id,
                    address=addr
                )
                logger.info(f"New peer discovered: {msg.sender_id} at {addr}")
            else:
                self.peers[msg.sender_id].last_seen = time.time()
                self.peers[msg.sender_id].address = addr
                self.peers[msg.sender_id].message_count += 1
                
            # Handle ACK
            if msg.msg_type == MessageType.ACK:
                ack_for = msg.payload.get("ack_for")
                if ack_for in self.pending_acks:
                    del self.pending_acks[ack_for]
                return
                
            # Send ACK if required
            if msg.requires_ack:
                await self._send_ack(msg)
                
            # Call handlers
            for handler in self.handlers.get(msg.msg_type, []):
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(msg)
                    else:
                        handler(msg)
                except Exception as e:
                    logger.error(f"Handler error: {e}")
                    
        except Exception as e:
            logger.error(f"Message handling error: {e}")
            
    async def _send_ack(self, original_msg: MeshMessage):
        """Send acknowledgment for message"""
        if original_msg.sender_id in self.peers:
            peer = self.peers[original_msg.sender_id]
            ack = MeshMessage(
                msg_id=self._generate_msg_id(),
                msg_type=MessageType.ACK,
                sender_id=self.node_id,
                target_id=original_msg.sender_id,
                payload={"ack_for": original_msg.msg_id}
            )
            self._direct_sock.sendto(ack.to_bytes(), peer.address)
            
    async def _discovery_loop(self):
        """Periodic discovery broadcast"""
        while self._running:
            await self.broadcast(MessageType.DISCOVERY, {
                "direct_port": self.direct_port,
                "capabilities": ["swarm", "vision", "flight"]
            })
            await asyncio.sleep(self.DISCOVERY_INTERVAL)
            
    async def _heartbeat_loop(self):
        """Periodic heartbeat broadcast"""
        while self._running:
            await self.broadcast(MessageType.HEARTBEAT, {
                "timestamp": time.time(),
                "peer_count": len(self.peers)
            })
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
                logger.warning(f"Peer timeout: {peer_id}")
                del self.peers[peer_id]
                
                # Notify handlers of peer loss
                for handler in self.handlers.get(MessageType.LEAVE, []):
                    try:
                        fake_msg = MeshMessage(
                            msg_id="timeout",
                            msg_type=MessageType.LEAVE,
                            sender_id=peer_id,
                            target_id=None,
                            payload={"reason": "timeout"}
                        )
                        if asyncio.iscoroutinefunction(handler):
                            await handler(fake_msg)
                        else:
                            handler(fake_msg)
                    except Exception as e:
                        logger.error(f"Leave handler error: {e}")
                        
            await asyncio.sleep(1.0)
            
    async def _retry_pending(self):
        """Retry unacknowledged messages"""
        while self._running:
            now = time.time()
            to_retry = []
            to_remove = []
            
            for msg_id, msg in self.pending_acks.items():
                age = now - msg.timestamp
                if age > self.ACK_TIMEOUT:
                    if msg.ttl > 0:
                        msg.ttl -= 1
                        msg.timestamp = now
                        to_retry.append(msg)
                    else:
                        to_remove.append(msg_id)
                        logger.warning(f"Message delivery failed: {msg_id}")
                        
            for msg in to_retry:
                if msg.target_id and msg.target_id in self.peers:
                    peer = self.peers[msg.target_id]
                    self._direct_sock.sendto(msg.to_bytes(), peer.address)
                    
            for msg_id in to_remove:
                del self.pending_acks[msg_id]
                
            await asyncio.sleep(0.5)
            
    def on(self, msg_type: MessageType, handler: Callable):
        """Register message handler"""
        self.handlers[msg_type].append(handler)
        
    def get_peers(self) -> List[str]:
        """Get list of active peer IDs"""
        return list(self.peers.keys())
        
    def get_peer_count(self) -> int:
        """Get number of active peers"""
        return len(self.peers)


# ==================== Testing ====================

async def test_mesh():
    """Test mesh network"""
    import random
    
    node_id = f"drone_{random.randint(100, 999)}"
    mesh = MeshNetwork(node_id)
    
    # Register handlers
    def on_discovery(msg):
        print(f"Discovery from {msg.sender_id}: {msg.payload}")
        
    def on_heartbeat(msg):
        print(f"Heartbeat from {msg.sender_id}")
        
    mesh.on(MessageType.DISCOVERY, on_discovery)
    mesh.on(MessageType.HEARTBEAT, on_heartbeat)
    
    await mesh.start()
    
    print(f"Running as {node_id}. Press Ctrl+C to stop.")
    
    try:
        while True:
            print(f"Peers: {mesh.get_peers()}")
            await asyncio.sleep(5)
    except KeyboardInterrupt:
        pass
        
    await mesh.stop()


if __name__ == "__main__":
    asyncio.run(test_mesh())
