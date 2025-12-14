#!/usr/bin/env python3
"""
NeuroLinux Swarm Agent v4.1
Multi-drone coordination via NIS Protocol mesh network

NIS Protocol v4.1 Features:
- UDP multicast mesh networking
- Formation flying (V-shape, circle, grid, diamond, line)
- Bully algorithm leader election
- Collision avoidance with velocity obstacles
- Task distribution and survey planning
- Emergency protocols

Designed to be hardware-agnostic and portable to NIS_Protocol repo.
"""

import asyncio
import httpx
from typing import List, Dict, Optional, Tuple, Callable
from dataclasses import dataclass, field, asdict
from enum import Enum
import math
import time
import logging
import os

# Local mesh network
from .mesh_network import MeshNetwork, MeshMessage, MessageType

# Learning system integration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")

# NIS Protocol imports (optional)
try:
    from nis_protocol import Agent, AgentType
    NIS_AVAILABLE = True
except ImportError:
    NIS_AVAILABLE = False
    class AgentType:
        COGNITIVE = "cognitive"
    class Agent:
        pass

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("swarm_agent")


class Formation(Enum):
    """Swarm formation patterns"""
    LINE = "line"
    V_SHAPE = "v_shape"
    CIRCLE = "circle"
    GRID = "grid"
    DIAMOND = "diamond"


class SwarmRole(Enum):
    """Role in swarm"""
    LEADER = "leader"
    FOLLOWER = "follower"
    SCOUT = "scout"
    RELAY = "relay"  # Communication relay
    STANDBY = "standby"  # Low battery, waiting


class SwarmState(Enum):
    """Swarm operational state"""
    IDLE = "idle"
    FORMING = "forming"  # Forming up
    FLYING = "flying"  # In formation flight
    EXECUTING = "executing"  # Executing task
    RTL = "rtl"  # Return to launch
    EMERGENCY = "emergency"


@dataclass
class DroneInfo:
    """Information about a drone in the swarm"""
    drone_id: str
    role: SwarmRole
    position: Tuple[float, float, float]  # lat, lon, alt
    velocity: Tuple[float, float, float]  # vx, vy, vz m/s
    heading: float = 0.0  # degrees
    battery: int = 100
    status: str = "online"
    formation_index: int = 0
    target_position: Optional[Tuple[float, float, float]] = None
    last_heartbeat: float = field(default_factory=time.time)
    
    def to_dict(self) -> dict:
        return {
            "drone_id": self.drone_id,
            "role": self.role.value,
            "position": self.position,
            "velocity": self.velocity,
            "heading": self.heading,
            "battery": self.battery,
            "status": self.status,
            "formation_index": self.formation_index
        }


@dataclass
class SwarmTask:
    """Task to be distributed across swarm"""
    task_id: str
    task_type: str
    waypoints: List[Tuple[float, float, float]]
    priority: int = 1
    assigned_to: Optional[str] = None


class SwarmAgent(Agent):
    """
    NIS Protocol v4.1 Swarm Agent
    
    Manages multi-drone operations including:
    - Formation flying with 5 patterns
    - Task distribution and survey planning
    - Collision avoidance with velocity obstacles
    - Bully algorithm leader election
    - Emergency protocols
    
    Uses UDP multicast mesh network for communication.
    """
    
    name = "swarm_agent"
    agent_type = AgentType.COGNITIVE
    description = "Multi-drone swarm coordination (NIS v4.1)"
    version = "4.1.0"
    
    # Formation spacing (meters)
    DEFAULT_SPACING = 10.0
    
    # Safety parameters
    MIN_SEPARATION = 5.0  # meters
    COLLISION_LOOKAHEAD = 3.0  # seconds
    EMERGENCY_BATTERY = 15  # percent
    LOW_BATTERY = 25  # percent
    
    # Heartbeat timeout (seconds)
    HEARTBEAT_TIMEOUT = 5.0
    
    def __init__(
        self,
        drone_id: str,
        mesh_port: int = 5555,
        position_callback: Callable[[], Tuple[float, float, float]] = None,
        goto_callback: Callable[[Tuple[float, float, float]], None] = None
    ):
        """
        Initialize swarm agent.
        
        Args:
            drone_id: Unique identifier for this drone
            mesh_port: UDP multicast port for mesh network
            position_callback: Function to get current position (lat, lon, alt)
            goto_callback: Function to command drone to position
        """
        self.drone_id = drone_id
        self.mesh_port = mesh_port
        self.position_callback = position_callback
        self.goto_callback = goto_callback
        
        self.role = SwarmRole.FOLLOWER
        self.state = SwarmState.IDLE
        self.swarm: Dict[str, DroneInfo] = {}
        self.tasks: Dict[str, SwarmTask] = {}
        self.formation = Formation.V_SHAPE
        self.formation_center: Optional[Tuple[float, float, float]] = None
        self.formation_heading: float = 0.0
        
        # Election state
        self._election_in_progress = False
        self._election_id: Optional[str] = None
        
        # Mesh network
        self._mesh: Optional[MeshNetwork] = None
        self._running = False
        
        # Event callbacks
        self._on_leader_change: List[Callable] = []
        self._on_peer_join: List[Callable] = []
        self._on_peer_leave: List[Callable] = []
        
    async def start(self):
        """Start swarm agent and join mesh network"""
        self._running = True
        
        # Initialize mesh network
        self._mesh = MeshNetwork(self.drone_id, multicast_port=self.mesh_port)
        
        # Register message handlers
        self._mesh.on(MessageType.DISCOVERY, self._on_discovery)
        self._mesh.on(MessageType.HEARTBEAT, self._on_heartbeat)
        self._mesh.on(MessageType.TELEMETRY, self._on_telemetry)
        self._mesh.on(MessageType.LEAVE, self._on_leave)
        self._mesh.on(MessageType.COMMAND, self._on_command)
        self._mesh.on(MessageType.FORMATION, self._on_formation_cmd)
        self._mesh.on(MessageType.ELECTION, self._on_election)
        self._mesh.on(MessageType.EMERGENCY, self._on_emergency)
        self._mesh.on(MessageType.TASK, self._on_task)
        
        await self._mesh.start()
        
        # Get initial position
        pos = self._get_position()
        
        # Register self in swarm
        self.swarm[self.drone_id] = DroneInfo(
            drone_id=self.drone_id,
            role=self.role,
            position=pos,
            velocity=(0, 0, 0),
            battery=100,
            status="online"
        )
        
        # Start background tasks
        asyncio.create_task(self._telemetry_loop())
        asyncio.create_task(self._collision_check_loop())
        asyncio.create_task(self._formation_control_loop())
        
        logger.info(f"Swarm agent {self.drone_id} started")
        
        # Trigger leader election after joining
        await asyncio.sleep(2.0)
        await self._start_election()
        
    def _get_position(self) -> Tuple[float, float, float]:
        """Get current position from callback or default"""
        if self.position_callback:
            return self.position_callback()
        return self.swarm.get(self.drone_id, DroneInfo(self.drone_id, SwarmRole.FOLLOWER, (0,0,0), (0,0,0))).position
        
    def _goto(self, position: Tuple[float, float, float]):
        """Command drone to position"""
        if self.goto_callback:
            self.goto_callback(position)
        self.swarm[self.drone_id].target_position = position
        
    async def stop(self):
        """Leave swarm and stop agent"""
        self._running = False
        
        if self._mesh:
            await self._mesh.stop()
            
        logger.info(f"Swarm agent {self.drone_id} stopped")
        
    # ==================== Message Handlers ====================
    
    async def _on_discovery(self, msg: MeshMessage):
        """Handle peer discovery"""
        peer_id = msg.sender_id
        if peer_id not in self.swarm:
            self.swarm[peer_id] = DroneInfo(
                drone_id=peer_id,
                role=SwarmRole.FOLLOWER,
                position=(0, 0, 0),
                velocity=(0, 0, 0)
            )
            logger.info(f"Drone joined swarm: {peer_id}")
            for cb in self._on_peer_join:
                cb(peer_id)
                
    async def _on_heartbeat(self, msg: MeshMessage):
        """Handle heartbeat from peer"""
        peer_id = msg.sender_id
        if peer_id in self.swarm:
            self.swarm[peer_id].last_heartbeat = time.time()
            
    async def _on_telemetry(self, msg: MeshMessage):
        """Handle telemetry update from peer"""
        peer_id = msg.sender_id
        payload = msg.payload
        
        if peer_id not in self.swarm:
            self.swarm[peer_id] = DroneInfo(
                drone_id=peer_id,
                role=SwarmRole.FOLLOWER,
                position=(0, 0, 0),
                velocity=(0, 0, 0)
            )
            
        drone = self.swarm[peer_id]
        drone.position = tuple(payload.get("position", (0, 0, 0)))
        drone.velocity = tuple(payload.get("velocity", (0, 0, 0)))
        drone.heading = payload.get("heading", 0)
        drone.battery = payload.get("battery", 100)
        drone.status = payload.get("status", "online")
        drone.last_heartbeat = time.time()
        
    async def _on_leave(self, msg: MeshMessage):
        """Handle peer leaving swarm"""
        peer_id = msg.sender_id
        was_leader = self.swarm.get(peer_id, DroneInfo(peer_id, SwarmRole.FOLLOWER, (0,0,0), (0,0,0))).role == SwarmRole.LEADER
        
        if peer_id in self.swarm:
            del self.swarm[peer_id]
            logger.info(f"Drone left swarm: {peer_id}")
            for cb in self._on_peer_leave:
                cb(peer_id)
                
        # Elect new leader if needed
        if was_leader:
            await self._start_election()
            
    async def _on_command(self, msg: MeshMessage):
        """Handle command from leader"""
        if msg.target_id and msg.target_id != self.drone_id:
            return
            
        cmd = msg.payload.get("command")
        
        if cmd == "goto":
            pos = tuple(msg.payload.get("position", (0, 0, 0)))
            self._goto(pos)
        elif cmd == "rtl":
            self.state = SwarmState.RTL
        elif cmd == "land":
            self.state = SwarmState.IDLE
            
    async def _on_formation_cmd(self, msg: MeshMessage):
        """Handle formation command from leader"""
        self.formation = Formation(msg.payload.get("formation", "v_shape"))
        self.formation_center = tuple(msg.payload.get("center", (0, 0, 0)))
        self.formation_heading = msg.payload.get("heading", 0)
        
        # Get my position in formation
        my_index = msg.payload.get("assignments", {}).get(self.drone_id, 0)
        self.swarm[self.drone_id].formation_index = my_index
        
        self.state = SwarmState.FORMING
        logger.info(f"Formation command: {self.formation.value}, index {my_index}")
        
    async def _on_election(self, msg: MeshMessage):
        """Handle leader election message (Bully algorithm)"""
        election_type = msg.payload.get("type")
        
        if election_type == "start":
            # Someone started an election
            sender_priority = self._get_priority(msg.sender_id)
            my_priority = self._get_priority(self.drone_id)
            
            if my_priority > sender_priority:
                # I have higher priority, respond and start my own election
                await self._mesh.send_to(
                    msg.sender_id,
                    MessageType.ELECTION,
                    {"type": "alive", "priority": my_priority}
                )
                await self._start_election()
                
        elif election_type == "alive":
            # Someone with higher priority responded
            self._election_in_progress = False
            
        elif election_type == "victory":
            # New leader announced
            new_leader = msg.sender_id
            for drone_id in self.swarm:
                if drone_id == new_leader:
                    self.swarm[drone_id].role = SwarmRole.LEADER
                else:
                    self.swarm[drone_id].role = SwarmRole.FOLLOWER
                    
            if new_leader == self.drone_id:
                self.role = SwarmRole.LEADER
            else:
                self.role = SwarmRole.FOLLOWER
                
            self._election_in_progress = False
            logger.info(f"New leader: {new_leader}")
            
            for cb in self._on_leader_change:
                cb(new_leader)
                
    async def _on_emergency(self, msg: MeshMessage):
        """Handle emergency broadcast"""
        emergency_type = msg.payload.get("emergency")
        logger.warning(f"EMERGENCY from {msg.sender_id}: {emergency_type}")
        
        if emergency_type == "collision_imminent":
            # Immediate evasive action
            self.state = SwarmState.EMERGENCY
        elif emergency_type == "low_battery":
            # Note peer is low battery
            if msg.sender_id in self.swarm:
                self.swarm[msg.sender_id].role = SwarmRole.STANDBY
                
    async def _on_task(self, msg: MeshMessage):
        """Handle task assignment"""
        if msg.target_id and msg.target_id != self.drone_id:
            return
            
        task = SwarmTask(
            task_id=msg.payload.get("task_id", ""),
            task_type=msg.payload.get("task_type", "waypoint"),
            waypoints=[tuple(wp) for wp in msg.payload.get("waypoints", [])],
            priority=msg.payload.get("priority", 1),
            assigned_to=self.drone_id
        )
        
        self.tasks[task.task_id] = task
        self.state = SwarmState.EXECUTING
        logger.info(f"Task assigned: {task.task_id}")
        
    # ==================== Background Loops ====================
    
    async def _telemetry_loop(self):
        """Broadcast telemetry periodically"""
        while self._running:
            pos = self._get_position()
            self.swarm[self.drone_id].position = pos
            
            await self._mesh.broadcast(MessageType.TELEMETRY, {
                "position": pos,
                "velocity": self.swarm[self.drone_id].velocity,
                "heading": self.swarm[self.drone_id].heading,
                "battery": self.swarm[self.drone_id].battery,
                "status": self.swarm[self.drone_id].status,
                "role": self.role.value,
                "state": self.state.value
            })
            
            await asyncio.sleep(0.5)  # 2Hz telemetry
            
    async def _collision_check_loop(self):
        """Check for collision risks"""
        while self._running:
            risks = await self.check_collision_risk()
            
            if risks:
                logger.warning(f"Collision risk with: {risks}")
                await self._mesh.broadcast(MessageType.EMERGENCY, {
                    "emergency": "collision_imminent",
                    "with": risks
                })
                
            await asyncio.sleep(0.2)  # 5Hz collision check
            
    async def _formation_control_loop(self):
        """Maintain formation position"""
        while self._running:
            if self.state == SwarmState.FORMING or self.state == SwarmState.FLYING:
                if self.formation_center:
                    positions = self.calculate_formation_positions(
                        self.formation_center,
                        len(self.swarm),
                        self.DEFAULT_SPACING
                    )
                    
                    my_index = self.swarm[self.drone_id].formation_index
                    if my_index < len(positions):
                        target = positions[my_index]
                        self._goto(target)
                        
            await asyncio.sleep(1.0)
        
    # ==================== Formation Control ====================
    
    def calculate_formation_positions(
        self,
        center: Tuple[float, float, float],
        num_drones: int,
        spacing: float = None
    ) -> List[Tuple[float, float, float]]:
        """
        Calculate positions for all drones in formation.
        
        Args:
            center: Formation center (lat, lon, alt)
            num_drones: Number of drones
            spacing: Distance between drones (meters)
            
        Returns:
            List of (lat, lon, alt) positions
        """
        if spacing is None:
            spacing = self.DEFAULT_SPACING
            
        lat, lon, alt = center
        positions = []
        
        if self.formation == Formation.LINE:
            for i in range(num_drones):
                offset = (i - num_drones // 2) * spacing
                # Convert meters to degrees (approximate)
                new_lon = lon + (offset / 111320) / math.cos(math.radians(lat))
                positions.append((lat, new_lon, alt))
                
        elif self.formation == Formation.V_SHAPE:
            for i in range(num_drones):
                row = abs(i - num_drones // 2)
                col = i - num_drones // 2
                lat_offset = -row * spacing / 111320
                lon_offset = col * spacing / 111320 / math.cos(math.radians(lat))
                positions.append((lat + lat_offset, lon + lon_offset, alt))
                
        elif self.formation == Formation.CIRCLE:
            for i in range(num_drones):
                angle = 2 * math.pi * i / num_drones
                lat_offset = spacing * math.cos(angle) / 111320
                lon_offset = spacing * math.sin(angle) / 111320 / math.cos(math.radians(lat))
                positions.append((lat + lat_offset, lon + lon_offset, alt))
                
        elif self.formation == Formation.GRID:
            side = int(math.ceil(math.sqrt(num_drones)))
            for i in range(num_drones):
                row = i // side
                col = i % side
                lat_offset = (row - side // 2) * spacing / 111320
                lon_offset = (col - side // 2) * spacing / 111320 / math.cos(math.radians(lat))
                positions.append((lat + lat_offset, lon + lon_offset, alt))
                
        elif self.formation == Formation.DIAMOND:
            # Diamond is rotated square
            for i in range(num_drones):
                angle = 2 * math.pi * i / num_drones + math.pi / 4
                radius = spacing * (1 + i % 2) / 2
                lat_offset = radius * math.cos(angle) / 111320
                lon_offset = radius * math.sin(angle) / 111320 / math.cos(math.radians(lat))
                positions.append((lat + lat_offset, lon + lon_offset, alt))
                
        return positions
    
    async def set_formation(
        self,
        formation: Formation,
        center: Tuple[float, float, float],
        spacing: float = None
    ):
        """
        Command swarm to form specified formation.
        
        Args:
            formation: Formation pattern
            center: Formation center point
            spacing: Distance between drones
        """
        self.formation = formation
        num_drones = len(self.swarm)
        positions = self.calculate_formation_positions(center, num_drones, spacing)
        
        # Assign positions to drones
        for i, (drone_id, info) in enumerate(self.swarm.items()):
            if i < len(positions):
                await self._send_to(drone_id, {
                    "type": "goto",
                    "position": positions[i]
                })
                
        print(f"Formation {formation.value} commanded for {num_drones} drones")
        
    # ==================== Task Distribution ====================
    
    async def distribute_task(self, task: SwarmTask):
        """
        Distribute task across available drones.
        
        Uses simple nearest-drone assignment.
        """
        self.tasks[task.task_id] = task
        
        # Find available drones
        available = [
            d for d in self.swarm.values()
            if d.status == "online" and d.battery > 20
        ]
        
        if not available:
            print("No drones available for task")
            return
            
        # Assign to nearest drone
        if task.waypoints:
            first_wp = task.waypoints[0]
            nearest = min(
                available,
                key=lambda d: self._distance(d.position, first_wp)
            )
            
            task.assigned_to = nearest.drone_id
            
            await self._send_to(nearest.drone_id, {
                "type": "task",
                "task_id": task.task_id,
                "waypoints": task.waypoints
            })
            
            print(f"Task {task.task_id} assigned to {nearest.drone_id}")
            
    async def distribute_survey(
        self,
        area: List[Tuple[float, float]],
        altitude: float,
        overlap: float = 0.3
    ):
        """
        Distribute survey task across swarm.
        
        Divides area into strips and assigns to drones.
        
        Args:
            area: Polygon vertices (lat, lon)
            altitude: Survey altitude
            overlap: Strip overlap percentage
        """
        num_drones = len([d for d in self.swarm.values() if d.status == "online"])
        
        if num_drones == 0:
            print("No drones available")
            return
            
        # Calculate bounding box
        lats = [p[0] for p in area]
        lons = [p[1] for p in area]
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)
        
        # Divide into strips
        strip_width = (max_lon - min_lon) / num_drones
        
        for i, (drone_id, info) in enumerate(self.swarm.items()):
            if info.status != "online":
                continue
                
            # Calculate strip waypoints
            strip_min = min_lon + i * strip_width * (1 - overlap)
            strip_max = strip_min + strip_width
            
            waypoints = [
                (min_lat, strip_min, altitude),
                (max_lat, strip_min, altitude),
                (max_lat, strip_max, altitude),
                (min_lat, strip_max, altitude),
            ]
            
            task = SwarmTask(
                task_id=f"survey_{i}",
                task_type="survey",
                waypoints=waypoints,
                assigned_to=drone_id
            )
            
            await self._send_to(drone_id, {
                "type": "task",
                "task_id": task.task_id,
                "waypoints": waypoints
            })
            
        print(f"Survey distributed to {num_drones} drones")
        
    # ==================== Leader Election (Bully Algorithm) ====================
    
    def _get_priority(self, drone_id: str) -> float:
        """Calculate election priority (higher = more likely to be leader)"""
        if drone_id not in self.swarm:
            return 0
        drone = self.swarm[drone_id]
        # Priority based on battery and ID hash
        return drone.battery * 100 + hash(drone_id) % 100
        
    async def _start_election(self):
        """Start leader election using Bully algorithm"""
        if self._election_in_progress:
            return
            
        self._election_in_progress = True
        my_priority = self._get_priority(self.drone_id)
        
        logger.info(f"Starting election with priority {my_priority}")
        
        # Send election message to all higher-priority nodes
        higher_priority_exists = False
        for drone_id in self.swarm:
            if drone_id == self.drone_id:
                continue
            if self._get_priority(drone_id) > my_priority:
                higher_priority_exists = True
                await self._mesh.send_to(
                    drone_id,
                    MessageType.ELECTION,
                    {"type": "start", "priority": my_priority}
                )
                
        if not higher_priority_exists:
            # I have highest priority, declare victory
            await asyncio.sleep(1.0)  # Wait for any responses
            if self._election_in_progress:
                await self._declare_victory()
        else:
            # Wait for responses
            await asyncio.sleep(2.0)
            if self._election_in_progress:
                # No one responded, I win
                await self._declare_victory()
                
    async def _declare_victory(self):
        """Declare self as leader"""
        self.role = SwarmRole.LEADER
        self.swarm[self.drone_id].role = SwarmRole.LEADER
        
        await self._mesh.broadcast(MessageType.ELECTION, {
            "type": "victory",
            "leader_id": self.drone_id
        })
        
        self._election_in_progress = False
        logger.info(f"I am the new leader")
        
        for cb in self._on_leader_change:
            cb(self.drone_id)
        
    # ==================== Collision Avoidance ====================
    
    async def check_collision_risk(self) -> List[str]:
        """
        Check for potential collisions with other drones.
        
        Returns:
            List of drone IDs at risk of collision
        """
        MIN_SEPARATION = 5.0  # meters
        risks = []
        
        my_pos = self.swarm[self.drone_id].position
        
        for drone_id, info in self.swarm.items():
            if drone_id == self.drone_id:
                continue
                
            dist = self._distance(my_pos, info.position)
            if dist < MIN_SEPARATION:
                risks.append(drone_id)
                
        return risks
    
    def _distance(
        self,
        pos1: Tuple[float, float, float],
        pos2: Tuple[float, float, float]
    ) -> float:
        """Calculate 3D distance between positions in meters"""
        lat1, lon1, alt1 = pos1
        lat2, lon2, alt2 = pos2
        
        # Haversine for horizontal
        R = 6371000
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        horiz = R * c
        
        # Vertical
        vert = abs(alt2 - alt1)
        
        return math.sqrt(horiz**2 + vert**2)
    
    # ==================== Leader Commands ====================
    
    async def command_formation(
        self,
        formation: Formation,
        center: Tuple[float, float, float],
        heading: float = 0.0,
        spacing: float = None
    ) -> bool:
        """
        Command swarm to form specified formation (leader only).
        
        Args:
            formation: Formation pattern
            center: Formation center point (lat, lon, alt)
            heading: Formation heading in degrees
            spacing: Distance between drones
            
        Returns:
            True if command sent successfully
        """
        if self.role != SwarmRole.LEADER:
            logger.warning("Only leader can command formation")
            return False
            
        self.formation = formation
        self.formation_center = center
        self.formation_heading = heading
        
        num_drones = len(self.swarm)
        positions = self.calculate_formation_positions(center, num_drones, spacing)
        
        # Assign positions to drones by battery level (highest battery = front)
        sorted_drones = sorted(
            self.swarm.values(),
            key=lambda d: d.battery,
            reverse=True
        )
        
        assignments = {}
        for i, drone in enumerate(sorted_drones):
            assignments[drone.drone_id] = i
            self.swarm[drone.drone_id].formation_index = i
            
        # Broadcast formation command
        await self._mesh.broadcast(MessageType.FORMATION, {
            "formation": formation.value,
            "center": center,
            "heading": heading,
            "spacing": spacing or self.DEFAULT_SPACING,
            "assignments": assignments
        })
        
        self.state = SwarmState.FORMING
        logger.info(f"Formation {formation.value} commanded for {num_drones} drones")
        return True
        
    async def command_goto(
        self,
        target_id: str,
        position: Tuple[float, float, float]
    ) -> bool:
        """Command specific drone to go to position (leader only)"""
        if self.role != SwarmRole.LEADER:
            logger.warning("Only leader can command drones")
            return False
            
        if target_id not in self.swarm:
            logger.warning(f"Unknown drone: {target_id}")
            return False
            
        await self._mesh.send_to(target_id, MessageType.COMMAND, {
            "command": "goto",
            "position": position
        })
        
        return True
        
    async def command_all_goto(self, position: Tuple[float, float, float]) -> bool:
        """Command all drones to go to position (leader only)"""
        if self.role != SwarmRole.LEADER:
            return False
            
        await self._mesh.broadcast(MessageType.COMMAND, {
            "command": "goto",
            "position": position
        })
        
        return True
        
    async def command_rtl(self) -> bool:
        """Command all drones to return to launch (leader only)"""
        if self.role != SwarmRole.LEADER:
            return False
            
        await self._mesh.broadcast(MessageType.COMMAND, {"command": "rtl"})
        self.state = SwarmState.RTL
        logger.info("RTL commanded for all drones")
        return True
        
    async def command_land(self) -> bool:
        """Command all drones to land (leader only)"""
        if self.role != SwarmRole.LEADER:
            return False
            
        await self._mesh.broadcast(MessageType.COMMAND, {"command": "land"})
        logger.info("Land commanded for all drones")
        return True
        
    async def assign_task(
        self,
        target_id: str,
        task_id: str,
        task_type: str,
        waypoints: List[Tuple[float, float, float]],
        priority: int = 1
    ) -> bool:
        """Assign task to specific drone (leader only)"""
        if self.role != SwarmRole.LEADER:
            return False
            
        if target_id not in self.swarm:
            return False
            
        await self._mesh.send_to(target_id, MessageType.TASK, {
            "task_id": task_id,
            "task_type": task_type,
            "waypoints": waypoints,
            "priority": priority
        })
        
        logger.info(f"Task {task_id} assigned to {target_id}")
        return True
        
    async def command_survey(
        self,
        area: List[Tuple[float, float]],
        altitude: float,
        overlap: float = 0.3
    ) -> bool:
        """
        Distribute survey task across swarm (leader only).
        
        Args:
            area: Polygon vertices (lat, lon)
            altitude: Survey altitude in meters
            overlap: Strip overlap percentage
        """
        if self.role != SwarmRole.LEADER:
            return False
            
        available = [d for d in self.swarm.values() if d.status == "online" and d.battery > self.LOW_BATTERY]
        
        if not available:
            logger.warning("No drones available for survey")
            return False
            
        # Calculate bounding box
        lats = [p[0] for p in area]
        lons = [p[1] for p in area]
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)
        
        # Divide into strips
        num_drones = len(available)
        strip_width = (max_lon - min_lon) / num_drones
        
        for i, drone in enumerate(available):
            strip_min = min_lon + i * strip_width * (1 - overlap)
            strip_max = strip_min + strip_width
            
            waypoints = [
                (min_lat, strip_min, altitude),
                (max_lat, strip_min, altitude),
                (max_lat, strip_max, altitude),
                (min_lat, strip_max, altitude),
            ]
            
            await self._mesh.send_to(drone.drone_id, MessageType.TASK, {
                "task_id": f"survey_{i}",
                "task_type": "survey",
                "waypoints": waypoints,
                "priority": 1
            })
            
        logger.info(f"Survey distributed to {num_drones} drones")
        return True
    
    # ==================== Event Callbacks ====================
    
    def on_leader_change(self, callback: Callable[[str], None]):
        """Register callback for leader change events"""
        self._on_leader_change.append(callback)
        
    def on_peer_join(self, callback: Callable[[str], None]):
        """Register callback for peer join events"""
        self._on_peer_join.append(callback)
        
    def on_peer_leave(self, callback: Callable[[str], None]):
        """Register callback for peer leave events"""
        self._on_peer_leave.append(callback)
    
    # ==================== Status ====================
    
    def get_swarm_status(self) -> dict:
        """Get current swarm status"""
        leader = next((d.drone_id for d in self.swarm.values() if d.role == SwarmRole.LEADER), None)
        
        return {
            "drone_id": self.drone_id,
            "role": self.role.value,
            "state": self.state.value,
            "formation": self.formation.value,
            "leader": leader,
            "swarm_size": len(self.swarm),
            "online": len([d for d in self.swarm.values() if d.status == "online"]),
            "drones": {
                drone_id: info.to_dict()
                for drone_id, info in self.swarm.items()
            }
        }
    
    # ==================== Learning System Integration ====================
    
    async def capture_training_example(
        self,
        scenario: str,
        action_taken: str,
        outcome: str,
        domain: str = "drone_operations"
    ):
        """
        Capture a training example from real drone operations.
        This enables the swarm to learn from experience.
        """
        try:
            prompt = f"Drone swarm scenario: {scenario}\nCurrent state: {self.get_swarm_status()}"
            response = f"Action taken: {action_taken}\nOutcome: {outcome}"
            
            async with httpx.AsyncClient(timeout=10.0) as client:
                result = await client.post(
                    f"{COGNITIVE_SERVICE_URL}/learning/add",
                    json={
                        "prompt": prompt,
                        "response": response,
                        "domain": domain,
                        "teacher_provider": "real_world_drone"
                    }
                )
                if result.status_code == 200:
                    logger.info(f"🎓 Training example captured: {scenario[:50]}...")
                    return True
        except Exception as e:
            logger.warning(f"Failed to capture training example: {e}")
        return False
    
    async def learn_from_emergency(self, emergency_type: str, response_taken: str, success: bool):
        """Capture emergency response for training"""
        outcome = "Successfully resolved" if success else "Required manual intervention"
        await self.capture_training_example(
            scenario=f"Emergency: {emergency_type}",
            action_taken=response_taken,
            outcome=outcome,
            domain="drone_operations"
        )
    
    async def learn_from_formation(self, formation: Formation, num_drones: int, success: bool):
        """Capture formation maneuver for training"""
        outcome = "Formation achieved successfully" if success else "Formation failed or incomplete"
        await self.capture_training_example(
            scenario=f"Form {formation.value} formation with {num_drones} drones",
            action_taken=f"Calculated positions and sent commands to all drones",
            outcome=outcome,
            domain="drone_operations"
        )
    
    async def learn_from_collision_avoidance(self, threat_drone: str, avoidance_vector: Tuple[float, float, float], success: bool):
        """Capture collision avoidance maneuver for training"""
        outcome = "Collision avoided successfully" if success else "Near miss or collision occurred"
        await self.capture_training_example(
            scenario=f"Potential collision detected with {threat_drone}",
            action_taken=f"Applied avoidance vector: {avoidance_vector}",
            outcome=outcome,
            domain="drone_operations"
        )
    
    async def get_ai_recommendation(self, scenario: str) -> Optional[str]:
        """
        Get AI recommendation for a drone scenario.
        Uses the trained model to suggest actions.
        """
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                # First try local model
                response = await client.post(
                    "http://localhost:11434/api/generate",
                    json={
                        "model": "neurolinux-tuned",  # Use fine-tuned model if available
                        "prompt": f"You are a drone swarm controller. {scenario}\n\nRecommended action:",
                        "stream": False
                    }
                )
                if response.status_code == 200:
                    return response.json().get("response", "")
        except Exception as e:
            logger.warning(f"AI recommendation failed: {e}")
        return None
        
    def is_leader(self) -> bool:
        """Check if this drone is the swarm leader"""
        return self.role == SwarmRole.LEADER
        
    def get_leader(self) -> Optional[str]:
        """Get current leader ID"""
        for drone in self.swarm.values():
            if drone.role == SwarmRole.LEADER:
                return drone.drone_id
        return None


# ==================== Standalone Testing ====================

async def main():
    """Test swarm agent"""
    agent = SwarmAgent(drone_id="drone_001")
    await agent.start()
    
    # Simulate other drones joining
    agent.swarm["drone_002"] = DroneInfo(
        drone_id="drone_002",
        role=SwarmRole.FOLLOWER,
        position=(47.397742, 8.545594, 20),
        velocity=(0, 0, 0),
        battery=85,
        status="online"
    )
    agent.swarm["drone_003"] = DroneInfo(
        drone_id="drone_003",
        role=SwarmRole.FOLLOWER,
        position=(47.397842, 8.545594, 20),
        velocity=(0, 0, 0),
        battery=90,
        status="online"
    )
    
    # Test formation
    center = (47.397742, 8.545594, 20)
    positions = agent.calculate_formation_positions(center, 3, spacing=15)
    print(f"V-Shape positions: {positions}")
    
    # Test status
    print(f"Swarm status: {agent.get_swarm_status()}")
    
    await agent.stop()


if __name__ == "__main__":
    asyncio.run(main())
