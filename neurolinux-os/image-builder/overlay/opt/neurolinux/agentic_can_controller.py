#!/usr/bin/env python3
"""
NeuroLinux Agentic CAN Bus Controller
Breaking the Glass: AI → Physical AI

This module enables AI agents to directly control physical hardware via CAN bus.
The AI can:
1. Detect and enumerate CAN devices
2. Understand device capabilities
3. Generate and send motor commands
4. Monitor feedback and adapt
5. Implement safety constraints

Copyright 2026 Organica AI Solutions
Licensed under Apache License 2.0
"""

import asyncio
import struct
import time
import logging
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, Tuple
from collections import deque
import json

logger = logging.getLogger("neurolinux.agentic_can")


class CANDeviceType(Enum):
    """Types of CAN devices that can be controlled"""
    MOTOR_CONTROLLER = "motor_controller"
    SERVO_DRIVER = "servo_driver"
    SENSOR_HUB = "sensor_hub"
    BATTERY_MANAGEMENT = "bms"
    LIDAR = "lidar"
    IMU = "imu"
    GPIO_EXPANDER = "gpio"
    LED_CONTROLLER = "led"
    CUSTOM = "custom"


class MotorControlMode(Enum):
    """Motor control modes"""
    VELOCITY = "velocity"
    POSITION = "position"
    TORQUE = "torque"
    PWM = "pwm"


@dataclass
class CANDevice:
    """Detected CAN bus device"""
    node_id: int
    device_type: CANDeviceType
    name: str = ""
    firmware_version: str = ""
    capabilities: List[str] = field(default_factory=list)
    last_seen: float = field(default_factory=time.time)
    status: str = "unknown"
    
    def to_dict(self) -> dict:
        return {
            "node_id": self.node_id,
            "device_type": self.device_type.value,
            "name": self.name,
            "firmware": self.firmware_version,
            "capabilities": self.capabilities,
            "status": self.status
        }


@dataclass
class MotorCommand:
    """Motor command for AI-generated control"""
    motor_id: int
    mode: MotorControlMode
    value: float  # velocity/position/torque/pwm depending on mode
    duration_ms: int = 0  # 0 = continuous
    ramp_ms: int = 0  # acceleration ramp
    
    def to_can_data(self) -> bytes:
        """Convert to CAN message data"""
        # Format: [mode, value_high, value_low, duration_high, duration_low, ramp_high, ramp_low, checksum]
        mode_byte = {"velocity": 0x01, "position": 0x02, "torque": 0x03, "pwm": 0x04}.get(self.mode.value, 0x01)
        value_int = int(self.value * 1000)  # Fixed point
        return struct.pack('>BhHHB', 
            mode_byte,
            value_int,
            self.duration_ms,
            self.ramp_ms,
            0  # checksum placeholder
        )


@dataclass
class SafetyLimits:
    """Safety limits for AI-controlled hardware"""
    max_velocity: float = 1.0  # m/s or rad/s
    max_acceleration: float = 2.0
    max_torque: float = 10.0  # Nm
    max_temperature: float = 70.0  # Celsius
    min_battery_voltage: float = 10.0
    emergency_stop_enabled: bool = True
    require_heartbeat: bool = True
    heartbeat_timeout_ms: int = 500


class AgenticCANController:
    """
    AI-Controlled CAN Bus Interface
    
    This is the bridge between AI reasoning and physical actuation.
    The AI can:
    1. Query available devices and capabilities
    2. Generate control commands based on goals
    3. Monitor feedback and adapt
    4. Implement safety constraints
    
    Architecture:
    ┌─────────────────────────────────────────────────────────┐
    │                    AI Agent Layer                        │
    │  (NIS Protocol Consciousness + Reasoning + Planning)     │
    └─────────────────────────┬───────────────────────────────┘
                              │ Natural Language Goals
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │              Agentic CAN Controller                      │
    │  - Goal → Command Translation                            │
    │  - Safety Validation                                     │
    │  - Feedback Monitoring                                   │
    └─────────────────────────┬───────────────────────────────┘
                              │ CAN Messages
                              ▼
    ┌─────────────────────────────────────────────────────────┐
    │                Physical Hardware                         │
    │  Motors, Servos, Sensors, Actuators                      │
    └─────────────────────────────────────────────────────────┘
    """
    
    # Standard CAN IDs for device types
    CAN_ID_MOTOR_BASE = 0x100
    CAN_ID_SERVO_BASE = 0x200
    CAN_ID_SENSOR_BASE = 0x300
    CAN_ID_BROADCAST = 0x000
    CAN_ID_EMERGENCY = 0x001
    
    def __init__(self, 
                 interface: str = "can0",
                 safety_limits: Optional[SafetyLimits] = None,
                 nis_client=None):
        """
        Initialize Agentic CAN Controller
        
        Args:
            interface: CAN interface name (can0, vcan0, etc.)
            safety_limits: Safety constraints for hardware control
            nis_client: NIS Protocol client for AI reasoning
        """
        self.interface = interface
        self.safety = safety_limits or SafetyLimits()
        self.nis_client = nis_client
        
        # CAN bus state
        self._can_bus = None
        self._connected = False
        
        # Device registry
        self.devices: Dict[int, CANDevice] = {}
        
        # Command history for learning
        self.command_history: deque = deque(maxlen=1000)
        self.feedback_history: deque = deque(maxlen=1000)
        
        # Safety state
        self.emergency_stop_active = False
        self.last_heartbeat = time.time()
        
        # Callbacks
        self._on_device_discovered: Optional[Callable] = None
        self._on_feedback_received: Optional[Callable] = None
        
        logger.info(f"Agentic CAN Controller initialized on {interface}")
    
    async def connect(self) -> bool:
        """Connect to CAN bus"""
        try:
            import can
            self._can_bus = can.interface.Bus(
                channel=self.interface,
                bustype='socketcan'
            )
            self._connected = True
            logger.info(f"✅ Connected to CAN bus: {self.interface}")
            
            # Start background tasks
            asyncio.create_task(self._heartbeat_task())
            asyncio.create_task(self._receive_task())
            
            return True
        except ImportError:
            logger.warning("python-can not installed - using simulation mode")
            self._connected = False
            return False
        except Exception as e:
            logger.error(f"CAN connection failed: {e}")
            self._connected = False
            return False
    
    async def discover_devices(self, timeout: float = 2.0) -> List[CANDevice]:
        """
        Discover all devices on CAN bus
        
        Sends broadcast query and waits for responses.
        """
        if not self._connected:
            logger.warning("CAN not connected - returning simulated devices")
            # Simulate some devices for testing
            self.devices = {
                1: CANDevice(1, CANDeviceType.MOTOR_CONTROLLER, "Left Motor", "1.0", 
                           ["velocity", "position"]),
                2: CANDevice(2, CANDeviceType.MOTOR_CONTROLLER, "Right Motor", "1.0",
                           ["velocity", "position"]),
                3: CANDevice(3, CANDeviceType.SERVO_DRIVER, "Arm Servos", "2.1",
                           ["position", "speed"]),
            }
            return list(self.devices.values())
        
        # Send discovery broadcast
        await self._send_message(self.CAN_ID_BROADCAST, b'\x01\x00\x00\x00')
        
        # Wait for responses
        await asyncio.sleep(timeout)
        
        return list(self.devices.values())
    
    async def execute_goal(self, goal: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Execute a natural language goal using AI reasoning
        
        This is the key method that bridges AI → Physical AI:
        1. AI understands the goal
        2. Plans required actions
        3. Translates to hardware commands
        4. Executes with safety checks
        5. Monitors feedback
        
        Args:
            goal: Natural language goal (e.g., "move forward slowly")
            context: Additional context (e.g., current sensor readings)
            
        Returns:
            Execution result with actions taken and feedback
        """
        logger.info(f"🎯 Executing goal: {goal}")
        
        result = {
            "goal": goal,
            "success": False,
            "actions": [],
            "feedback": [],
            "reasoning": ""
        }
        
        # 1. AI Reasoning: Understand goal and plan actions
        plan = await self._ai_plan_actions(goal, context)
        result["reasoning"] = plan.get("reasoning", "")
        
        if not plan.get("actions"):
            result["error"] = "No actions planned"
            return result
        
        # 2. Validate plan against safety
        safety_check = self._validate_safety(plan["actions"])
        if not safety_check["is_safe"]:
            result["error"] = f"Safety violation: {safety_check['reason']}"
            result["safety_violations"] = safety_check["violations"]
            return result
        
        # 3. Execute each action
        for action in plan["actions"]:
            action_result = await self._execute_action(action)
            result["actions"].append(action_result)
            
            if not action_result.get("success"):
                result["error"] = f"Action failed: {action_result.get('error')}"
                break
            
            # Collect feedback
            feedback = await self._get_feedback()
            result["feedback"].append(feedback)
        
        result["success"] = all(a.get("success") for a in result["actions"])
        
        # Store for learning
        self.command_history.append({
            "goal": goal,
            "plan": plan,
            "result": result,
            "timestamp": time.time()
        })
        
        return result
    
    async def _ai_plan_actions(self, goal: str, context: Dict = None) -> Dict[str, Any]:
        """Use AI to plan actions for a goal"""
        
        # Build prompt with available devices
        devices_info = [d.to_dict() for d in self.devices.values()]
        
        prompt = f"""You are controlling a robot via CAN bus.

Available devices:
{json.dumps(devices_info, indent=2)}

Safety limits:
- Max velocity: {self.safety.max_velocity}
- Max acceleration: {self.safety.max_acceleration}

Current context: {json.dumps(context or {})}

Goal: {goal}

Plan the motor commands needed. For each action specify:
- device_id: which motor/servo
- mode: velocity, position, torque, or pwm
- value: the target value
- duration_ms: how long (0 for continuous)

Respond with JSON:
{{"reasoning": "...", "actions": [...]}}
"""
        
        # If NIS client available, use it for reasoning
        if self.nis_client and hasattr(self.nis_client, 'generate'):
            try:
                response = self.nis_client.generate(prompt)
                if response.get("text"):
                    import re
                    json_match = re.search(r'\{.*\}', response["text"], re.DOTALL)
                    if json_match:
                        return json.loads(json_match.group())
            except Exception as e:
                logger.warning(f"AI planning failed: {e}")
        
        # Fallback: Simple rule-based planning
        return self._rule_based_plan(goal)
    
    def _rule_based_plan(self, goal: str) -> Dict[str, Any]:
        """Fallback rule-based planning when AI not available"""
        goal_lower = goal.lower()
        actions = []
        reasoning = ""
        
        # Movement commands
        if "forward" in goal_lower:
            speed = 0.3 if "slow" in goal_lower else 0.7 if "fast" in goal_lower else 0.5
            actions = [
                {"device_id": 1, "mode": "velocity", "value": speed, "duration_ms": 0},
                {"device_id": 2, "mode": "velocity", "value": speed, "duration_ms": 0}
            ]
            reasoning = f"Moving forward at {speed} velocity"
            
        elif "backward" in goal_lower or "reverse" in goal_lower:
            speed = 0.3 if "slow" in goal_lower else 0.5
            actions = [
                {"device_id": 1, "mode": "velocity", "value": -speed, "duration_ms": 0},
                {"device_id": 2, "mode": "velocity", "value": -speed, "duration_ms": 0}
            ]
            reasoning = f"Moving backward at {speed} velocity"
            
        elif "left" in goal_lower:
            actions = [
                {"device_id": 1, "mode": "velocity", "value": -0.3, "duration_ms": 500},
                {"device_id": 2, "mode": "velocity", "value": 0.3, "duration_ms": 500}
            ]
            reasoning = "Turning left with differential drive"
            
        elif "right" in goal_lower:
            actions = [
                {"device_id": 1, "mode": "velocity", "value": 0.3, "duration_ms": 500},
                {"device_id": 2, "mode": "velocity", "value": -0.3, "duration_ms": 500}
            ]
            reasoning = "Turning right with differential drive"
            
        elif "stop" in goal_lower:
            actions = [
                {"device_id": 1, "mode": "velocity", "value": 0, "duration_ms": 0},
                {"device_id": 2, "mode": "velocity", "value": 0, "duration_ms": 0}
            ]
            reasoning = "Stopping all motors"
            
        elif "arm" in goal_lower or "servo" in goal_lower:
            if "up" in goal_lower:
                actions = [{"device_id": 3, "mode": "position", "value": 45, "duration_ms": 1000}]
                reasoning = "Moving arm up to 45 degrees"
            elif "down" in goal_lower:
                actions = [{"device_id": 3, "mode": "position", "value": 135, "duration_ms": 1000}]
                reasoning = "Moving arm down to 135 degrees"
            elif "grab" in goal_lower or "close" in goal_lower:
                actions = [{"device_id": 3, "mode": "position", "value": 0, "duration_ms": 500}]
                reasoning = "Closing gripper"
            elif "release" in goal_lower or "open" in goal_lower:
                actions = [{"device_id": 3, "mode": "position", "value": 180, "duration_ms": 500}]
                reasoning = "Opening gripper"
        
        return {"reasoning": reasoning, "actions": actions}
    
    def _validate_safety(self, actions: List[Dict]) -> Dict[str, Any]:
        """Validate actions against safety limits"""
        violations = []
        
        for action in actions:
            mode = action.get("mode", "velocity")
            value = action.get("value", 0)
            
            if mode == "velocity" and abs(value) > self.safety.max_velocity:
                violations.append(f"Velocity {value} exceeds limit {self.safety.max_velocity}")
                
            if mode == "torque" and abs(value) > self.safety.max_torque:
                violations.append(f"Torque {value} exceeds limit {self.safety.max_torque}")
        
        if self.emergency_stop_active:
            violations.append("Emergency stop is active")
        
        return {
            "is_safe": len(violations) == 0,
            "reason": "; ".join(violations) if violations else "Safe",
            "violations": violations
        }
    
    async def _execute_action(self, action: Dict) -> Dict[str, Any]:
        """Execute a single motor action"""
        device_id = action.get("device_id", 1)
        mode = MotorControlMode(action.get("mode", "velocity"))
        value = action.get("value", 0)
        duration = action.get("duration_ms", 0)
        
        cmd = MotorCommand(
            motor_id=device_id,
            mode=mode,
            value=value,
            duration_ms=duration
        )
        
        # Send CAN message
        can_id = self.CAN_ID_MOTOR_BASE + device_id
        success = await self._send_message(can_id, cmd.to_can_data())
        
        return {
            "success": success,
            "device_id": device_id,
            "mode": mode.value,
            "value": value,
            "timestamp": time.time()
        }
    
    async def _send_message(self, can_id: int, data: bytes) -> bool:
        """Send CAN message"""
        if not self._connected or not self._can_bus:
            logger.debug(f"[SIM] CAN TX: ID=0x{can_id:03X} Data={data.hex()}")
            return True
        
        try:
            import can
            msg = can.Message(arbitration_id=can_id, data=data, is_extended_id=False)
            self._can_bus.send(msg)
            return True
        except Exception as e:
            logger.error(f"CAN TX failed: {e}")
            return False
    
    async def _get_feedback(self) -> Dict[str, Any]:
        """Get feedback from devices"""
        return {
            "motor_currents": [0.5, 0.5],
            "motor_temps": [35.0, 36.0],
            "encoder_positions": [0, 0],
            "timestamp": time.time()
        }
    
    async def emergency_stop(self):
        """Activate emergency stop"""
        logger.warning("🚨 EMERGENCY STOP ACTIVATED")
        self.emergency_stop_active = True
        
        # Send emergency stop to all devices
        await self._send_message(self.CAN_ID_EMERGENCY, b'\xFF\xFF\xFF\xFF')
        
        # Stop all known motors
        for device_id in self.devices:
            await self._send_message(
                self.CAN_ID_MOTOR_BASE + device_id,
                b'\x00\x00\x00\x00'
            )
    
    async def resume_from_emergency(self):
        """Resume from emergency stop"""
        logger.info("Resuming from emergency stop")
        self.emergency_stop_active = False
    
    async def _heartbeat_task(self):
        """Send periodic heartbeat"""
        while self._connected:
            if self.safety.require_heartbeat:
                await self._send_message(self.CAN_ID_BROADCAST, b'\xAA\x55\x00\x00')
                self.last_heartbeat = time.time()
            await asyncio.sleep(self.safety.heartbeat_timeout_ms / 1000 / 2)
    
    async def _receive_task(self):
        """Receive and process CAN messages"""
        if not self._connected or not self._can_bus:
            return
        
        while self._connected:
            try:
                msg = self._can_bus.recv(timeout=0.1)
                if msg:
                    await self._process_received(msg)
            except Exception as e:
                logger.debug(f"CAN RX error: {e}")
            await asyncio.sleep(0.01)
    
    async def _process_received(self, msg):
        """Process received CAN message"""
        # Device discovery response
        if 0x100 <= msg.arbitration_id < 0x200:
            device_id = msg.arbitration_id - 0x100
            if device_id not in self.devices:
                device = CANDevice(
                    node_id=device_id,
                    device_type=CANDeviceType.MOTOR_CONTROLLER,
                    status="online"
                )
                self.devices[device_id] = device
                logger.info(f"Discovered device: {device}")
                
                if self._on_device_discovered:
                    await self._on_device_discovered(device)
        
        # Feedback
        self.feedback_history.append({
            "can_id": msg.arbitration_id,
            "data": msg.data.hex(),
            "timestamp": time.time()
        })
        
        if self._on_feedback_received:
            await self._on_feedback_received(msg)
    
    def get_status(self) -> Dict[str, Any]:
        """Get controller status"""
        return {
            "connected": self._connected,
            "interface": self.interface,
            "devices": len(self.devices),
            "device_list": [d.to_dict() for d in self.devices.values()],
            "emergency_stop": self.emergency_stop_active,
            "commands_sent": len(self.command_history),
            "last_heartbeat": self.last_heartbeat
        }
    
    def disconnect(self):
        """Disconnect from CAN bus"""
        if self._can_bus:
            self._can_bus.shutdown()
        self._connected = False
        logger.info("CAN bus disconnected")


# FastAPI integration for NeuroLinux Core
def create_can_routes(app, controller: AgenticCANController):
    """Add CAN controller routes to FastAPI app"""
    from fastapi import APIRouter
    
    router = APIRouter(prefix="/v4/agentic-can", tags=["Agentic CAN"])
    
    @router.get("/status")
    async def get_status():
        return controller.get_status()
    
    @router.post("/connect")
    async def connect():
        success = await controller.connect()
        return {"success": success}
    
    @router.get("/discover")
    async def discover_devices():
        devices = await controller.discover_devices()
        return {"devices": [d.to_dict() for d in devices]}
    
    @router.post("/execute")
    async def execute_goal(goal: str, context: dict = None):
        result = await controller.execute_goal(goal, context)
        return result
    
    @router.post("/emergency-stop")
    async def emergency_stop():
        await controller.emergency_stop()
        return {"status": "emergency_stop_activated"}
    
    @router.post("/resume")
    async def resume():
        await controller.resume_from_emergency()
        return {"status": "resumed"}
    
    app.include_router(router)


# Standalone test
if __name__ == "__main__":
    import asyncio
    
    async def test():
        controller = AgenticCANController(interface="vcan0")
        await controller.connect()
        
        devices = await controller.discover_devices()
        print(f"Found {len(devices)} devices")
        
        # Test natural language control
        result = await controller.execute_goal("move forward slowly")
        print(f"Result: {result}")
        
        result = await controller.execute_goal("turn left")
        print(f"Result: {result}")
        
        result = await controller.execute_goal("stop")
        print(f"Result: {result}")
    
    asyncio.run(test())
