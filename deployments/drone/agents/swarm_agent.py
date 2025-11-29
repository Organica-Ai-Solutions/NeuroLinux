#!/usr/bin/env python3
"""
NeuroLinux Swarm Agent
Multi-drone coordination via NIS Protocol mesh network
"""

import asyncio
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
import math
import time

# NIS Protocol imports
try:
    from nis_protocol import Agent, AgentType
    from nis_protocol.mesh import MeshNetwork
except ImportError:
    class AgentType:
        COGNITIVE = "cognitive"
    class Agent:
        pass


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


@dataclass
class DroneInfo:
    """Information about a drone in the swarm"""
    drone_id: str
    role: SwarmRole
    position: Tuple[float, float, float]  # lat, lon, alt
    velocity: Tuple[float, float, float]
    battery: int
    status: str
    last_heartbeat: float = field(default_factory=time.time)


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
    NIS Protocol agent for swarm coordination.
    
    Manages multi-drone operations including:
    - Formation flying
    - Task distribution
    - Collision avoidance
    - Leader election
    """
    
    name = "swarm_agent"
    agent_type = AgentType.COGNITIVE
    description = "Multi-drone swarm coordination"
    
    # Formation spacing (meters)
    DEFAULT_SPACING = 10.0
    
    # Heartbeat timeout (seconds)
    HEARTBEAT_TIMEOUT = 5.0
    
    def __init__(self, drone_id: str, mesh_port: int = 5555):
        self.drone_id = drone_id
        self.mesh_port = mesh_port
        
        self.role = SwarmRole.FOLLOWER
        self.swarm: Dict[str, DroneInfo] = {}
        self.tasks: Dict[str, SwarmTask] = {}
        self.formation = Formation.LINE
        self.formation_position = 0
        
        self._running = False
        self._mesh: Optional[MeshNetwork] = None
        
    async def start(self):
        """Start swarm agent and join mesh network"""
        self._running = True
        
        # Register self in swarm
        self.swarm[self.drone_id] = DroneInfo(
            drone_id=self.drone_id,
            role=self.role,
            position=(0, 0, 0),
            velocity=(0, 0, 0),
            battery=100,
            status="online"
        )
        
        # Start background tasks
        asyncio.create_task(self._heartbeat_loop())
        asyncio.create_task(self._check_swarm_health())
        
        print(f"Swarm agent {self.drone_id} started")
        
    async def stop(self):
        """Leave swarm and stop agent"""
        self._running = False
        await self._broadcast({
            "type": "leave",
            "drone_id": self.drone_id
        })
        
    async def _heartbeat_loop(self):
        """Send periodic heartbeats to swarm"""
        while self._running:
            await self._broadcast({
                "type": "heartbeat",
                "drone_id": self.drone_id,
                "role": self.role.value,
                "position": self.swarm[self.drone_id].position,
                "battery": self.swarm[self.drone_id].battery,
                "status": self.swarm[self.drone_id].status
            })
            await asyncio.sleep(1.0)
            
    async def _check_swarm_health(self):
        """Monitor swarm members for timeouts"""
        while self._running:
            now = time.time()
            disconnected = []
            
            for drone_id, info in self.swarm.items():
                if drone_id == self.drone_id:
                    continue
                if now - info.last_heartbeat > self.HEARTBEAT_TIMEOUT:
                    disconnected.append(drone_id)
                    
            for drone_id in disconnected:
                print(f"Drone {drone_id} disconnected")
                del self.swarm[drone_id]
                
                # If leader disconnected, elect new leader
                if self.swarm.get(drone_id, DroneInfo).role == SwarmRole.LEADER:
                    await self._elect_leader()
                    
            await asyncio.sleep(1.0)
            
    async def _broadcast(self, message: dict):
        """Broadcast message to all swarm members"""
        # In real implementation, use mesh network
        # For now, just log
        pass
        
    async def _send_to(self, drone_id: str, message: dict):
        """Send message to specific drone"""
        pass
        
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
        
    # ==================== Leader Election ====================
    
    async def _elect_leader(self):
        """Elect new swarm leader using simple algorithm"""
        # Leader is drone with highest battery and lowest ID
        candidates = [
            d for d in self.swarm.values()
            if d.status == "online" and d.battery > 30
        ]
        
        if not candidates:
            print("No candidates for leader")
            return
            
        # Sort by battery (desc) then ID (asc)
        candidates.sort(key=lambda d: (-d.battery, d.drone_id))
        new_leader = candidates[0]
        
        # Update roles
        for drone_id in self.swarm:
            if drone_id == new_leader.drone_id:
                self.swarm[drone_id].role = SwarmRole.LEADER
            else:
                self.swarm[drone_id].role = SwarmRole.FOLLOWER
                
        if new_leader.drone_id == self.drone_id:
            self.role = SwarmRole.LEADER
            print(f"I am the new leader")
        else:
            self.role = SwarmRole.FOLLOWER
            print(f"New leader: {new_leader.drone_id}")
            
        # Broadcast new leader
        await self._broadcast({
            "type": "leader_elected",
            "leader_id": new_leader.drone_id
        })
        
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
    
    # ==================== Status ====================
    
    def get_swarm_status(self) -> dict:
        """Get current swarm status"""
        return {
            "drone_id": self.drone_id,
            "role": self.role.value,
            "formation": self.formation.value,
            "swarm_size": len(self.swarm),
            "online": len([d for d in self.swarm.values() if d.status == "online"]),
            "drones": {
                drone_id: {
                    "role": info.role.value,
                    "position": info.position,
                    "battery": info.battery,
                    "status": info.status
                }
                for drone_id, info in self.swarm.items()
            }
        }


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
