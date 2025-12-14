#!/usr/bin/env python3
"""
🔧 NIS Protocol v4.1 - Shared Components

Hardware-agnostic components usable across all deployment types:
- Drone (aerial, swarm)
- Automotive (V2V, autonomous)
- Smart City (sensors, monitoring)
- Droid (humanoid, service robots)

Components:
- VisionComponent: Object detection, tracking, motion
- MotorComponent: PWM, servo, ESC, stepper control
- MeshComponent: UDP multicast networking, leader election

Ported from NeuroLinux deployments/shared/ for NIS Protocol v4.1
"""

from .vision_component import (
    VisionComponent,
    DroneVision,
    AutomotiveVision,
    SmartCityVision,
    DroidVision,
    Detection,
    FrameResult,
    DetectionClass,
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
    ControlMode,
    MotorController,
    PWMController,
    PCA9685Controller,
    CANMotorController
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
    "DetectionClass",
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
    "MotorController",
    "PWMController",
    "PCA9685Controller",
    "CANMotorController",
    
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
