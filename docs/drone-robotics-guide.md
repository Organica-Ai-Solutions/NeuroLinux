# NeuroLinux Drone & Robotics Deployment Guide

## Overview

This guide covers deploying NeuroLinux on drones, robots, and autonomous vehicles.

---

## Supported Platforms

### Drones

| Flight Controller | Integration | Status |
|-------------------|-------------|--------|
| PX4 | MAVLink | Planned |
| ArduPilot | MAVLink | Planned |
| Betaflight | MSP | Research |
| Custom | Direct GPIO | Available |

### Robots

| Platform | Interface | Status |
|----------|-----------|--------|
| Universal Robots | RTDE | Planned |
| ROS 2 | DDS | Development |
| Custom Servos | PWM/I2C | Available |
| Stepper Motors | GPIO | Available |

### Vehicles

| Type | Interface | Status |
|------|-----------|--------|
| RC Cars | PWM | Available |
| AGVs | CAN Bus | Planned |
| Marine | NMEA 2000 | Research |

---

## Quick Start: Drone Deployment

### Hardware Requirements

- Raspberry Pi 5 (or Jetson for GPU)
- Flight controller (PX4/ArduPilot)
- GPS module
- Telemetry radio
- Camera (optional)

### Wiring Diagram

```
┌─────────────────────────────────────────────────────────┐
│                    Drone Frame                           │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────┐        ┌──────────────┐               │
│  │  Raspberry   │  UART  │    Flight    │               │
│  │    Pi 5      │◄──────►│  Controller  │               │
│  │  NeuroLinux  │        │  (PX4/APM)   │               │
│  └──────┬───────┘        └──────┬───────┘               │
│         │                       │                        │
│    ┌────┴────┐             ┌────┴────┐                  │
│    │ Camera  │             │  ESCs   │                  │
│    │  (CSI)  │             │ Motors  │                  │
│    └─────────┘             └─────────┘                  │
│                                                          │
│  ┌──────────────┐        ┌──────────────┐               │
│  │    GPS       │        │  Telemetry   │               │
│  │   Module     │        │    Radio     │               │
│  └──────────────┘        └──────────────┘               │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

### Software Setup

1. Flash NeuroLinux to SD card
2. Configure MAVLink connection
3. Deploy NIS agents
4. Test in simulation first

```bash
# On the drone (NeuroLinux)
neuroctl agent deploy drone-pilot
neuroctl agent deploy vision-nav
neuroctl agent deploy obstacle-avoid

# Start the flight stack
neuroctl service start mavlink-bridge
neuroctl service start flight-controller
```

---

## NIS Protocol Agents for Drones

### Core Agents

#### 1. Flight Controller Agent

```python
# /opt/neurolinux/agents/flight_controller.py
from nis_protocol import Agent, AgentType

class FlightControllerAgent(Agent):
    """
    Interfaces with PX4/ArduPilot via MAVLink
    """
    
    agent_type = AgentType.EMBODIMENT
    
    async def takeoff(self, altitude: float):
        """Command takeoff to specified altitude"""
        await self.mavlink.command_long(
            MAV_CMD_NAV_TAKEOFF,
            altitude=altitude
        )
    
    async def goto(self, lat: float, lon: float, alt: float):
        """Navigate to GPS coordinates"""
        await self.mavlink.set_position_target(lat, lon, alt)
    
    async def land(self):
        """Command landing"""
        await self.mavlink.command_long(MAV_CMD_NAV_LAND)
    
    async def emergency_stop(self):
        """Kill motors immediately"""
        await self.mavlink.command_long(MAV_CMD_DO_FLIGHTTERMINATION)
```

#### 2. Vision Navigation Agent

```python
# /opt/neurolinux/agents/vision_nav.py
from nis_protocol import Agent, AgentType
import cv2

class VisionNavAgent(Agent):
    """
    Computer vision for navigation and obstacle detection
    """
    
    agent_type = AgentType.EMBODIMENT
    
    async def process_frame(self, frame):
        """Process camera frame for navigation"""
        # Detect obstacles
        obstacles = await self.detect_obstacles(frame)
        
        # Detect landing zones
        landing_zones = await self.detect_landing_zones(frame)
        
        # Update navigation
        if obstacles:
            await self.publish('obstacles', obstacles)
        
        return {
            'obstacles': obstacles,
            'landing_zones': landing_zones
        }
    
    async def detect_obstacles(self, frame):
        """YOLO-based obstacle detection"""
        return self.yolo_model.detect(frame)
```

#### 3. Swarm Coordination Agent

```python
# /opt/neurolinux/agents/swarm_coord.py
from nis_protocol import Agent, AgentType

class SwarmCoordinationAgent(Agent):
    """
    Coordinates multiple drones in a swarm
    """
    
    agent_type = AgentType.COGNITIVE
    
    async def form_formation(self, formation_type: str):
        """Arrange swarm in specified formation"""
        positions = self.calculate_formation(formation_type)
        
        for drone_id, position in positions.items():
            await self.mesh.send(drone_id, {
                'command': 'goto',
                'position': position
            })
    
    async def distribute_task(self, task):
        """Distribute task across swarm members"""
        available_drones = await self.get_available_drones()
        assignments = self.optimize_assignment(task, available_drones)
        
        for drone_id, subtask in assignments.items():
            await self.mesh.send(drone_id, subtask)
```

---

## Quick Start: Robot Deployment

### Hardware Requirements

- Raspberry Pi 5 or Jetson Orin Nano
- Motor controller (L298N, ODrive, etc.)
- Sensors (IMU, encoders, LIDAR)
- Power supply

### Wiring Diagram

```
┌─────────────────────────────────────────────────────────┐
│                    Robot Chassis                         │
├─────────────────────────────────────────────────────────┤
│                                                          │
│  ┌──────────────┐        ┌──────────────┐               │
│  │  Raspberry   │  I2C   │    Motor     │               │
│  │    Pi 5      │◄──────►│  Controller  │               │
│  │  NeuroLinux  │        │   (ODrive)   │               │
│  └──────┬───────┘        └──────┬───────┘               │
│         │                       │                        │
│    ┌────┴────┐             ┌────┴────┐                  │
│    │ Camera  │             │ Motors  │                  │
│    │ LIDAR   │             │ Servos  │                  │
│    │  IMU    │             │         │                  │
│    └─────────┘             └─────────┘                  │
│                                                          │
└─────────────────────────────────────────────────────────┘
```

### Software Setup

```bash
# Deploy robotics agents
neuroctl agent deploy motor-controller
neuroctl agent deploy sensor-fusion
neuroctl agent deploy path-planner
neuroctl agent deploy manipulation

# Start robotics stack
neuroctl service start robot-controller
```

---

## NIS Protocol Agents for Robots

### Motor Control Agent

```python
# /opt/neurolinux/agents/motor_control.py
from nis_protocol import Agent, AgentType
import numpy as np

class MotorControlAgent(Agent):
    """
    Low-level motor control with inverse kinematics
    """
    
    agent_type = AgentType.EMBODIMENT
    
    async def move_joint(self, joint_id: int, angle: float):
        """Move single joint to angle"""
        await self.motor_driver.set_position(joint_id, angle)
    
    async def move_to_pose(self, x: float, y: float, z: float):
        """Move end effector to Cartesian position"""
        joint_angles = self.inverse_kinematics(x, y, z)
        
        for joint_id, angle in enumerate(joint_angles):
            await self.move_joint(joint_id, angle)
    
    def inverse_kinematics(self, x, y, z):
        """Calculate joint angles for target position"""
        # Implement IK solver (e.g., using KDL or custom)
        return self.ik_solver.solve(x, y, z)
```

### Sensor Fusion Agent

```python
# /opt/neurolinux/agents/sensor_fusion.py
from nis_protocol import Agent, AgentType
from filterpy.kalman import ExtendedKalmanFilter

class SensorFusionAgent(Agent):
    """
    Fuses multiple sensor inputs for state estimation
    """
    
    agent_type = AgentType.EMBODIMENT
    
    def __init__(self):
        self.ekf = ExtendedKalmanFilter(dim_x=6, dim_z=3)
        self.setup_filter()
    
    async def update(self, imu_data, encoder_data, lidar_data):
        """Fuse sensor data and update state estimate"""
        
        # Predict step
        self.ekf.predict()
        
        # Update with IMU
        self.ekf.update(imu_data)
        
        # Update with encoders
        self.ekf.update(encoder_data)
        
        # Publish fused state
        state = {
            'position': self.ekf.x[:3],
            'velocity': self.ekf.x[3:6],
            'covariance': self.ekf.P
        }
        
        await self.publish('robot_state', state)
        return state
```

---

## Swarm Operations

### Mesh Network Configuration

```yaml
# /etc/neurolinux/neurogrid.yaml
mesh:
  protocol: libp2p
  discovery: mdns
  encryption: noise
  
swarm:
  max_nodes: 100
  heartbeat_interval: 100ms
  consensus: raft
  
communication:
  channels:
    - name: telemetry
      qos: best_effort
      rate: 10hz
    - name: commands
      qos: reliable
      rate: 100hz
    - name: emergency
      qos: reliable
      priority: highest
```

### Formation Flying

```python
# Formation patterns
FORMATIONS = {
    'line': lambda n, spacing: [(i * spacing, 0, 0) for i in range(n)],
    'v_shape': lambda n, spacing: [
        (abs(i - n//2) * spacing, (i - n//2) * spacing, 0) 
        for i in range(n)
    ],
    'circle': lambda n, radius: [
        (radius * np.cos(2*np.pi*i/n), radius * np.sin(2*np.pi*i/n), 0)
        for i in range(n)
    ],
    'grid': lambda n, spacing: [
        ((i % int(np.sqrt(n))) * spacing, (i // int(np.sqrt(n))) * spacing, 0)
        for i in range(n)
    ],
}
```

---

## Safety Systems

### Emergency Stop

```python
# All agents must implement emergency stop
class SafetyMixin:
    async def emergency_stop(self):
        """Immediately halt all operations"""
        # Stop all motors
        await self.motor_driver.stop_all()
        
        # Notify other agents
        await self.publish('emergency', {'type': 'stop'})
        
        # Log event
        self.logger.critical("EMERGENCY STOP ACTIVATED")
```

### Geofencing

```python
# Geofence configuration
GEOFENCE = {
    'enabled': True,
    'type': 'polygon',  # or 'cylinder'
    'coordinates': [
        (lat1, lon1),
        (lat2, lon2),
        (lat3, lon3),
        (lat4, lon4),
    ],
    'max_altitude': 120,  # meters
    'action': 'return_to_home',  # or 'land', 'hover'
}
```

### Collision Avoidance

```python
class CollisionAvoidanceAgent(Agent):
    """Real-time collision avoidance"""
    
    async def check_collision(self, trajectory):
        """Check trajectory for potential collisions"""
        for point in trajectory:
            obstacles = await self.get_nearby_obstacles(point)
            if self.will_collide(point, obstacles):
                return self.plan_avoidance(point, obstacles)
        return trajectory
```

---

## Testing & Simulation

### SITL (Software In The Loop)

```bash
# Start PX4 SITL
cd /opt/px4/PX4-Autopilot
make px4_sitl gazebo

# Connect NeuroLinux
neuroctl connect sitl://localhost:14540
```

### Hardware In The Loop

```bash
# Connect to real hardware in test mode
neuroctl connect serial:///dev/ttyUSB0 --test-mode

# Run test suite
neuroctl test run drone-preflight
neuroctl test run motor-calibration
neuroctl test run sensor-check
```

---

## Deployment Checklist

### Pre-Flight

- [ ] Battery charged and secured
- [ ] Propellers inspected and tight
- [ ] GPS lock acquired
- [ ] Telemetry link established
- [ ] Geofence configured
- [ ] Emergency procedures reviewed

### Software

- [ ] NeuroLinux image verified
- [ ] Agents deployed and healthy
- [ ] MAVLink connection stable
- [ ] Failsafe parameters set
- [ ] Logging enabled

### Environment

- [ ] Weather conditions acceptable
- [ ] Airspace cleared (if required)
- [ ] Observers in position
- [ ] Emergency landing zones identified

---

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| No MAVLink connection | Wrong port/baud | Check `/dev/ttyUSB*`, use 57600 baud |
| GPS no fix | Antenna blocked | Move to open area, check antenna |
| Motor not responding | PWM misconfigured | Calibrate ESCs, check wiring |
| Agent crash | Memory limit | Increase agent memory allocation |
| High latency | Network congestion | Reduce telemetry rate |

---

## Next Steps

1. [Space Roadmap](space-roadmap.md) - Future space-grade features
2. [Hardware Targets](hardware-targets.md) - Supported platforms
3. [NIS Protocol Docs](https://github.com/Organica-Ai-Solutions/NIS_Protocol) - Agent development
