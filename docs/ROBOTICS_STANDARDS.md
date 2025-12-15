# NeuroLinux Robotics Standards

**Version:** 1.0  
**Status:** Doctrine  
**Last Updated:** December 2025

---

## Executive Summary

NeuroLinux provides industry-standard robotics capabilities without the complexity of ROS 2. This document defines the robotics architecture, what we implement natively, and when to bridge to ROS 2.

---

## Architecture Decision: Native vs ROS 2

### Why Not Full ROS 2?

| Factor | ROS 2 | NeuroLinux Native |
|--------|-------|-------------------|
| Footprint | ~2GB+ | ~50MB |
| Boot time | 30-60s | <10s |
| Complexity | High (DDS, colcon) | Low (FastAPI, Python) |
| NIS Integration | Requires bridge | Native |
| Consciousness/Safety | Not supported | Built-in |
| Edge deployment | Challenging | Optimized |

### When to Bridge to ROS 2

- Complex manipulation with MoveIt2
- Autonomous navigation with nav2
- Using existing ROS 2 hardware drivers
- Multi-robot coordination with ROS 2 fleet

---

## Native Robotics Stack

### 1. Kinematics Engine

**Location:** `nis-integration/src/agents/robotics/unified_robotics_agent.py`

```python
# Forward Kinematics (DH Parameters)
result = robotics_agent.compute_forward_kinematics(
    robot_id="arm_01",
    joint_angles=np.array([0.0, -0.5, 1.0, 0.0, 0.5, 0.0]),
    robot_type=RobotType.MANIPULATOR
)

# Inverse Kinematics (Optimization-based)
result = robotics_agent.compute_inverse_kinematics(
    robot_id="arm_01",
    target_pose={
        "position": np.array([0.5, 0.0, 0.3]),
        "orientation": np.array([1.0, 0.0, 0.0, 0.0])  # quaternion
    }
)
```

**Supported Robot Types:**
- `DRONE` - Quadcopter, hexacopter (motor mixing)
- `HUMANOID` - Bipedal robots (multi-chain FK)
- `MANIPULATOR` - Robotic arms (6-DOF standard)
- `GROUND_VEHICLE` - Wheeled/tracked robots
- `HYBRID` - Multi-modal systems

### 2. Physics Constraints

```python
@dataclass
class PhysicsConstraints:
    max_velocity: float = 10.0      # m/s
    max_acceleration: float = 5.0   # m/s²
    max_angular_velocity: float = 3.14  # rad/s
    max_force: float = 1000.0       # N
    max_torque: float = 100.0       # N⋅m
    mass: float = 1.0               # kg
    moment_of_inertia: np.ndarray   # 3x3 tensor
    gravity: float = 9.81           # m/s²
```

### 3. CAN Bus Interface

**Location:** `NIS_Protocol/src/agents/robotics/can_interface.py`

```python
from can_interface import CANInterface, NISMessageID

can = CANInterface(channel="can0")

# Send motor command
can.send_motor_command(motor_id=1, velocity=100, torque=50)

# Receive sensor data
msg = can.receive()
if msg.arbitration_id == NISMessageID.IMU_ACCEL:
    accel = can.decode_imu_accel(msg.data)
```

**Standard Message IDs:**
- `EMERGENCY_STOP` (0x000) - Highest priority
- `HEARTBEAT` (0x001) - Node liveness
- `MOTOR_COMMAND` (0x100-0x1FF) - Motor control
- `IMU_ACCEL/GYRO` (0x200-0x2FF) - Sensor data
- `GPS_POSITION` (0x300) - Position data
- `AI_INFERENCE` (0x400) - AI commands

### 4. Trajectory Planning

```python
# Plan trajectory with physics validation
trajectory = robotics_agent.plan_trajectory(
    robot_id="drone_01",
    waypoints=[
        {"position": [0, 0, 1], "time": 0.0},
        {"position": [5, 0, 1], "time": 5.0},
        {"position": [5, 5, 1], "time": 10.0}
    ],
    constraints=PhysicsConstraints(max_velocity=5.0, max_acceleration=2.0)
)

# Validate against PINN
is_valid = model_matching.snap_to_reality(trajectory)
```

---

## Robot Configuration Format

### NeuroLinux Robot Description (NRD)

Instead of URDF, we use a simpler JSON format:

```json
{
  "robot_id": "arm_01",
  "robot_type": "manipulator",
  "dof": 6,
  "dh_parameters": {
    "link_lengths": [0.0, 0.4, 0.4, 0.0, 0.0, 0.0],
    "link_offsets": [0.1, 0.0, 0.0, 0.4, 0.0, 0.1],
    "link_twists": [-1.5708, 0.0, 0.0, -1.5708, 1.5708, 0.0],
    "joint_offsets": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
  },
  "joint_limits": {
    "position": [[-3.14, 3.14], [-1.57, 1.57], [-1.57, 1.57], [-3.14, 3.14], [-1.57, 1.57], [-3.14, 3.14]],
    "velocity": [2.0, 2.0, 2.0, 3.0, 3.0, 3.0],
    "effort": [100, 100, 100, 50, 50, 50]
  },
  "physics": {
    "mass": 10.0,
    "payload_max": 5.0
  }
}
```

### URDF Import (Optional)

For compatibility with existing robots:

```python
from neurolinux.robotics import urdf_parser

# Convert URDF to NRD
nrd = urdf_parser.from_urdf("robot.urdf")
robotics_agent.load_robot_config(nrd)
```

---

## Safety Integration

### NIS Protocol Safety Layers

All robotics commands pass through NIS Protocol safety:

```
┌─────────────────────────────────────────────────────────┐
│                    User Command                         │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 1: Ethics Evaluation                             │
│  - Is this action ethical?                              │
│  - Does it violate safety constraints?                  │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 2: Physics Validation (PINN)                     │
│  - Is this physically possible?                         │
│  - Does it violate kinematics/dynamics?                 │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 3: Redundancy Check (TMR)                        │
│  - Do 3 independent sensors agree?                      │
│  - Is there consensus on state?                         │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│  Layer 4: Execution with Watchdog                       │
│  - Execute command                                      │
│  - Monitor for anomalies                                │
│  - Emergency stop if needed                             │
└─────────────────────────────────────────────────────────┘
```

### Emergency Stop Protocol

```python
# Hardware E-Stop (CAN priority 0x000)
can.send_emergency_stop()

# Software E-Stop (all motors)
robotics_agent.emergency_stop(robot_id="all")

# Graceful stop (decelerate to zero)
robotics_agent.graceful_stop(robot_id="arm_01", decel_time=1.0)
```

---

## ROS 2 Bridge (When Needed)

### Installation

```bash
# Only install when needed
pip install rclpy ros2-interfaces

# Or use Docker
docker run -it ros:humble
```

### Bridge Usage

```python
from neurolinux.bridges.ros2_bridge import ROS2Bridge

# Create bridge
bridge = ROS2Bridge()

# Subscribe to ROS 2 topic
bridge.subscribe("/joint_states", callback=on_joint_states)

# Publish to ROS 2
bridge.publish("/cmd_vel", {"linear": {"x": 1.0}, "angular": {"z": 0.5}})

# Call ROS 2 service
result = bridge.call_service("/move_group/plan", request)
```

### When to Use Bridge

| Use Case | Native | ROS 2 Bridge |
|----------|--------|--------------|
| Simple arm control | ✅ | |
| Drone flight | ✅ | |
| CAN bus motors | ✅ | |
| MoveIt2 planning | | ✅ |
| nav2 navigation | | ✅ |
| Gazebo simulation | | ✅ |
| ROS 2 hardware drivers | | ✅ |

---

## Comparison: NeuroLinux vs ROS 2 vs Isaac

| Feature | NeuroLinux | ROS 2 | NVIDIA Isaac |
|---------|------------|-------|--------------|
| Target | Edge AI | General | GPU-heavy |
| Footprint | 50MB | 2GB+ | 10GB+ |
| Boot time | <10s | 30-60s | 60s+ |
| Kinematics | ✅ Native | MoveIt2 | Isaac Sim |
| CAN Bus | ✅ Native | ros2_control | Limited |
| AI Integration | ✅ Native | Separate | ✅ Native |
| Consciousness | ✅ NIS Protocol | ❌ | ❌ |
| Safety Layers | ✅ Built-in | ❌ | ❌ |
| Raspberry Pi | ✅ Optimized | Heavy | ❌ |
| Jetson | ✅ | ✅ | ✅ Optimized |

---

## Implementation Checklist

### Phase 1: Core (Complete)
- [x] Forward kinematics (DH parameters)
- [x] Inverse kinematics (optimization)
- [x] Physics constraints
- [x] CAN bus interface
- [x] Drone motor mixing
- [x] Humanoid multi-chain FK

### Phase 2: Standards (In Progress)
- [x] Robot configuration format (NRD)
- [ ] URDF import utility
- [ ] Transform tree (TF equivalent)
- [ ] Standard message formats

### Phase 3: Advanced (Planned)
- [ ] Trajectory optimization (CHOMP/STOMP)
- [ ] Collision detection
- [ ] Motion planning with obstacles
- [ ] ROS 2 bridge for MoveIt2/nav2

---

## References

- NIS Protocol v4.0 Robotics Agent
- NeuroLinux CAN Bus Interface
- Denavit-Hartenberg Convention
- ROS 2 Humble Documentation (for bridge compatibility)

---

*"We don't need ROS 2's complexity. We need ROS 2's capabilities with NeuroLinux's simplicity."*
