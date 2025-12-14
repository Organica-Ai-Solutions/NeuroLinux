"""
🔧 Shared Components for NeuroLinux Deployments

Hardware-agnostic components usable across all deployment types:
- Drone (aerial, swarm)
- Automotive (V2V, autonomous)
- Smart City (sensors, monitoring)
- Droid (humanoid, service robots)

Components:
- VisionComponent: Object detection, tracking, motion
- MotorComponent: PWM, servo, ESC, stepper control
- MeshComponent: UDP multicast networking, leader election
"""

from .vision_component import (
    VisionComponent,
    DroneVision,
    AutomotiveVision,
    SmartCityVision,
    DroidVision,
    Detection,
    FrameResult,
    CameraSource,
    USBCamera,
    PiCamera
)

from .motor_component import (
    MotorComponent,
    DroneMotors,
    AutomotiveMotors,
    DroidMotors,
    MotorConfig,
    MotorState,
    MotorType,
    ControlMode
)

from .mesh_component import (
    MeshComponent,
    DroneMesh,
    AutomotiveMesh,
    SmartCityMesh,
    MeshMessage,
    MessageType,
    Peer,
    PeerStatus
)

__all__ = [
    # Vision
    "VisionComponent",
    "DroneVision",
    "AutomotiveVision", 
    "SmartCityVision",
    "DroidVision",
    "Detection",
    "FrameResult",
    "CameraSource",
    "USBCamera",
    "PiCamera",
    
    # Motor
    "MotorComponent",
    "DroneMotors",
    "AutomotiveMotors",
    "DroidMotors",
    "MotorConfig",
    "MotorState",
    "MotorType",
    "ControlMode",
    
    # Mesh
    "MeshComponent",
    "DroneMesh",
    "AutomotiveMesh",
    "SmartCityMesh",
    "MeshMessage",
    "MessageType",
    "Peer",
    "PeerStatus"
]
