"""
NeuroLinux Agentic Robotics Control System
Hybrid Architecture: NIS Protocol + RAI + SmolVLA

This module provides the core agentic control layer for NeuroLinux devices,
enabling tiered autonomy from voice-controlled to fully autonomous operation.

Supports:
- Raspberry Pi 5 with camera
- Jetson with robot arm
- Drones with navigation

Copyright 2026 Organica AI Solutions
Licensed under Apache License 2.0
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Dict, Any, List, Optional, Callable, Tuple
import numpy as np

logger = logging.getLogger("neurolinux.agentic_control")


# =============================================================================
# ENUMS AND DATA CLASSES
# =============================================================================

class AutonomyTier(Enum):
    """Autonomy levels for robot control"""
    TIER_1_VOICE_CONTROLLED = 1    # Human confirms every action
    TIER_2_SEMI_AUTONOMOUS = 2     # Human sets goals, monitors execution
    TIER_3_FULLY_AUTONOMOUS = 3    # Robot handles everything autonomously


class AgentType(Enum):
    """Types of agents in the agentic system"""
    PERCEPTION = auto()
    REASONING = auto()
    ACTION = auto()
    SAFETY = auto()


class ActionType(Enum):
    """Types of robot actions"""
    NAVIGATION = "navigation"
    MANIPULATION = "manipulation"
    VOICE = "voice"
    VLA = "vla"
    CUSTOM = "custom"


class DeviceType(Enum):
    """Supported device types"""
    RASPBERRY_PI_5 = "raspberry_pi_5"
    JETSON_NANO = "jetson_nano"
    JETSON_ORIN = "jetson_orin"
    DRONE = "drone"
    GENERIC = "generic"


@dataclass
class Observation:
    """Unified observation from all sensors"""
    camera_frame: Optional[np.ndarray] = None
    depth_frame: Optional[np.ndarray] = None
    audio: Optional[np.ndarray] = None
    joint_positions: Optional[np.ndarray] = None
    joint_velocities: Optional[np.ndarray] = None
    imu_data: Optional[Dict[str, np.ndarray]] = None
    gps_location: Optional[Dict[str, float]] = None
    lidar_scan: Optional[np.ndarray] = None
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Action:
    """Unified action command"""
    action_type: ActionType
    target_position: Optional[np.ndarray] = None
    target_velocity: Optional[np.ndarray] = None
    joint_commands: Optional[np.ndarray] = None
    voice_text: Optional[str] = None
    instruction: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)
    confidence: float = 1.0
    timestamp: float = field(default_factory=time.time)


@dataclass
class Plan:
    """Action plan from reasoning agent"""
    goal: str
    steps: List[Action]
    current_step: int = 0
    status: str = "pending"
    reasoning: str = ""
    confidence: float = 1.0
    created_at: float = field(default_factory=time.time)


@dataclass
class SafetyStatus:
    """Safety validation result"""
    is_safe: bool
    reason: str = ""
    violations: List[str] = field(default_factory=list)
    override_allowed: bool = False


# =============================================================================
# BASE AGENT CLASS
# =============================================================================

class BaseAgent(ABC):
    """Abstract base class for all agents"""
    
    def __init__(self, agent_type: AgentType, name: str):
        self.agent_type = agent_type
        self.name = name
        self.enabled = True
        self.logger = logging.getLogger(f"neurolinux.agent.{name}")
        self.stats = {
            "calls": 0,
            "successes": 0,
            "failures": 0,
            "avg_latency_ms": 0.0
        }
    
    @abstractmethod
    async def process(self, input_data: Any) -> Any:
        """Process input and return output"""
        pass
    
    def update_stats(self, success: bool, latency_ms: float):
        """Update agent statistics"""
        self.stats["calls"] += 1
        if success:
            self.stats["successes"] += 1
        else:
            self.stats["failures"] += 1
        
        # Running average of latency
        n = self.stats["calls"]
        self.stats["avg_latency_ms"] = (
            (self.stats["avg_latency_ms"] * (n - 1) + latency_ms) / n
        )


# =============================================================================
# PERCEPTION AGENT
# =============================================================================

class PerceptionAgent(BaseAgent):
    """
    Handles all sensory input processing:
    - Camera (object detection, scene understanding)
    - Audio (speech-to-text, sound classification)
    - Spatial memory (ReMEmbR-style)
    """
    
    def __init__(
        self,
        vision_model: Optional[Any] = None,
        audio_model: Optional[Any] = None,
        enable_spatial_memory: bool = True
    ):
        super().__init__(AgentType.PERCEPTION, "perception")
        
        self.vision_model = vision_model
        self.audio_model = audio_model
        self.enable_spatial_memory = enable_spatial_memory
        
        # Spatial memory (ReMEmbR-style)
        self.spatial_memory: Dict[str, Any] = {}
        self.memory_max_size = 1000
        
        # Object tracking
        self.tracked_objects: Dict[str, Dict] = {}
        
        self.logger.info("PerceptionAgent initialized")
    
    async def process(self, observation: Observation) -> Dict[str, Any]:
        """Process observation and extract perception data"""
        start_time = time.time()
        
        result = {
            "objects": [],
            "scene_description": "",
            "audio_text": "",
            "audio_intent": None,
            "spatial_context": {},
            "timestamp": observation.timestamp
        }
        
        try:
            # Process camera
            if observation.camera_frame is not None:
                vision_result = await self._process_vision(observation.camera_frame)
                result["objects"] = vision_result.get("objects", [])
                result["scene_description"] = vision_result.get("description", "")
                
                # Update spatial memory
                if self.enable_spatial_memory:
                    self._update_spatial_memory(vision_result, observation)
            
            # Process audio
            if observation.audio is not None:
                audio_result = await self._process_audio(observation.audio)
                result["audio_text"] = audio_result.get("text", "")
                result["audio_intent"] = audio_result.get("intent")
            
            # Get spatial context
            result["spatial_context"] = self._get_spatial_context()
            
            latency_ms = (time.time() - start_time) * 1000
            self.update_stats(True, latency_ms)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Perception processing failed: {e}")
            self.update_stats(False, (time.time() - start_time) * 1000)
            return result
    
    async def _process_vision(self, frame: np.ndarray) -> Dict[str, Any]:
        """Process camera frame"""
        if self.vision_model is None:
            return {"objects": [], "description": "No vision model loaded"}
        
        try:
            # Object detection
            objects = await self._detect_objects(frame)
            
            # Scene understanding (if VLM available)
            description = await self._describe_scene(frame)
            
            return {
                "objects": objects,
                "description": description
            }
        except Exception as e:
            self.logger.error(f"Vision processing failed: {e}")
            return {"objects": [], "description": ""}
    
    async def _detect_objects(self, frame: np.ndarray) -> List[Dict]:
        """Detect objects in frame"""
        # Placeholder - will be replaced with actual model
        # Supports: YOLO, open-set detection, VLM
        return []
    
    async def _describe_scene(self, frame: np.ndarray) -> str:
        """Generate scene description using VLM"""
        # Placeholder - will use SmolVLM or similar
        return ""
    
    async def _process_audio(self, audio: np.ndarray) -> Dict[str, Any]:
        """Process audio input"""
        if self.audio_model is None:
            return {"text": "", "intent": None}
        
        try:
            # Speech-to-text (NeMo ASR or RAI ASR)
            text = await self._transcribe_audio(audio)
            
            # Intent classification
            intent = await self._classify_intent(text)
            
            return {
                "text": text,
                "intent": intent
            }
        except Exception as e:
            self.logger.error(f"Audio processing failed: {e}")
            return {"text": "", "intent": None}
    
    async def _transcribe_audio(self, audio: np.ndarray) -> str:
        """Transcribe audio to text"""
        # Placeholder - will use NeMo ASR
        return ""
    
    async def _classify_intent(self, text: str) -> Optional[Dict]:
        """Classify intent from text"""
        # Placeholder - will use LLM or classifier
        return None
    
    def _update_spatial_memory(self, vision_result: Dict, observation: Observation):
        """Update spatial memory with new observations"""
        timestamp = observation.timestamp
        
        for obj in vision_result.get("objects", []):
            obj_id = obj.get("id", str(hash(str(obj))))
            
            self.spatial_memory[obj_id] = {
                "object": obj,
                "location": observation.gps_location,
                "timestamp": timestamp,
                "frame_position": obj.get("bbox")
            }
        
        # Prune old entries
        if len(self.spatial_memory) > self.memory_max_size:
            sorted_items = sorted(
                self.spatial_memory.items(),
                key=lambda x: x[1]["timestamp"]
            )
            self.spatial_memory = dict(sorted_items[-self.memory_max_size:])
    
    def _get_spatial_context(self) -> Dict[str, Any]:
        """Get recent spatial context"""
        recent_cutoff = time.time() - 60  # Last 60 seconds
        
        recent_objects = {
            k: v for k, v in self.spatial_memory.items()
            if v["timestamp"] > recent_cutoff
        }
        
        return {
            "recent_objects": list(recent_objects.values()),
            "total_memory_size": len(self.spatial_memory)
        }


# =============================================================================
# REASONING AGENT
# =============================================================================

class ReasoningAgent(BaseAgent):
    """
    LLM-based reasoning and planning:
    - Goal decomposition
    - Action planning
    - Context management
    - Adaptive replanning
    """
    
    def __init__(
        self,
        nis_client: Optional[Any] = None,
        system_prompt: Optional[str] = None
    ):
        super().__init__(AgentType.REASONING, "reasoning")
        
        self.nis_client = nis_client
        self.system_prompt = system_prompt or self._default_system_prompt()
        
        # Context management
        self.context_history: List[Dict] = []
        self.max_context_length = 50
        
        # Current goals and plans
        self.current_goal: Optional[str] = None
        self.current_plan: Optional[Plan] = None
        
        self.logger.info("ReasoningAgent initialized")
    
    def _default_system_prompt(self) -> str:
        return """You are an agentic robotics controller for NeuroLinux.
Your role is to:
1. Understand goals and break them into actionable steps
2. Plan safe and efficient robot actions
3. Adapt plans based on perception feedback
4. Ensure all actions are physically feasible

Always respond with structured action plans in JSON format.
Prioritize safety and efficiency."""
    
    async def process(self, input_data: Dict[str, Any]) -> Plan:
        """Generate action plan from perception and goal"""
        start_time = time.time()
        
        perception = input_data.get("perception", {})
        goal = input_data.get("goal", self.current_goal)
        feedback = input_data.get("feedback")
        
        try:
            # Build context
            context = self._build_context(perception, goal, feedback)
            
            # Generate plan using NIS Protocol LLM
            plan = await self._generate_plan(context, goal)
            
            # Update current state
            self.current_goal = goal
            self.current_plan = plan
            
            # Update context history
            self._update_context_history(perception, goal, plan)
            
            latency_ms = (time.time() - start_time) * 1000
            self.update_stats(True, latency_ms)
            
            return plan
            
        except Exception as e:
            self.logger.error(f"Reasoning failed: {e}")
            self.update_stats(False, (time.time() - start_time) * 1000)
            
            # Return empty plan on failure
            return Plan(goal=goal or "", steps=[], status="failed", reasoning=str(e))
    
    def _build_context(
        self,
        perception: Dict,
        goal: Optional[str],
        feedback: Optional[Dict]
    ) -> str:
        """Build context string for LLM"""
        context_parts = []
        
        # Current perception
        if perception:
            context_parts.append(f"Current Perception:\n{self._format_perception(perception)}")
        
        # Goal
        if goal:
            context_parts.append(f"Goal: {goal}")
        
        # Feedback from previous action
        if feedback:
            context_parts.append(f"Feedback: {feedback}")
        
        # Recent context history
        if self.context_history:
            recent = self.context_history[-5:]
            context_parts.append(f"Recent History:\n{self._format_history(recent)}")
        
        return "\n\n".join(context_parts)
    
    def _format_perception(self, perception: Dict) -> str:
        """Format perception data for LLM"""
        parts = []
        
        if perception.get("objects"):
            parts.append(f"- Objects detected: {len(perception['objects'])}")
            for obj in perception["objects"][:5]:
                parts.append(f"  - {obj.get('label', 'unknown')}: {obj.get('confidence', 0):.2f}")
        
        if perception.get("scene_description"):
            parts.append(f"- Scene: {perception['scene_description']}")
        
        if perception.get("audio_text"):
            parts.append(f"- Audio: \"{perception['audio_text']}\"")
        
        return "\n".join(parts) if parts else "No perception data"
    
    def _format_history(self, history: List[Dict]) -> str:
        """Format context history for LLM"""
        parts = []
        for entry in history:
            parts.append(f"- Goal: {entry.get('goal', 'N/A')}, Status: {entry.get('status', 'N/A')}")
        return "\n".join(parts)
    
    async def _generate_plan(self, context: str, goal: str) -> Plan:
        """Generate plan using NIS Protocol LLM"""
        if self.nis_client is None:
            # Fallback: simple rule-based planning
            return self._rule_based_plan(goal)
        
        try:
            # Query NIS Protocol
            prompt = f"""Given the following context:
{context}

Generate a step-by-step action plan to achieve the goal: {goal}

Respond with a JSON object containing:
- steps: list of action objects with type, parameters, and description
- reasoning: explanation of the plan
- confidence: 0.0 to 1.0
"""
            
            response = await self.nis_client.chat(
                message=prompt,
                system_prompt=self.system_prompt
            )
            
            # Parse response into Plan
            plan = self._parse_plan_response(response, goal)
            return plan
            
        except Exception as e:
            self.logger.error(f"LLM plan generation failed: {e}")
            return self._rule_based_plan(goal)
    
    def _rule_based_plan(self, goal: str) -> Plan:
        """Simple rule-based planning fallback"""
        goal_lower = goal.lower() if goal else ""
        
        steps = []
        
        if "move" in goal_lower or "go" in goal_lower:
            steps.append(Action(
                action_type=ActionType.NAVIGATION,
                instruction=goal
            ))
        elif "pick" in goal_lower or "grab" in goal_lower:
            steps.append(Action(
                action_type=ActionType.MANIPULATION,
                instruction=goal
            ))
        elif "say" in goal_lower or "speak" in goal_lower:
            steps.append(Action(
                action_type=ActionType.VOICE,
                voice_text=goal.replace("say", "").replace("speak", "").strip()
            ))
        else:
            steps.append(Action(
                action_type=ActionType.CUSTOM,
                instruction=goal
            ))
        
        return Plan(
            goal=goal,
            steps=steps,
            reasoning="Rule-based planning (LLM unavailable)",
            confidence=0.5
        )
    
    def _parse_plan_response(self, response: Any, goal: str) -> Plan:
        """Parse LLM response into Plan object"""
        # Placeholder - will parse actual LLM response
        return Plan(
            goal=goal,
            steps=[],
            reasoning="Parsed from LLM response",
            confidence=0.8
        )
    
    def _update_context_history(self, perception: Dict, goal: str, plan: Plan):
        """Update context history"""
        self.context_history.append({
            "perception_summary": len(perception.get("objects", [])),
            "goal": goal,
            "plan_steps": len(plan.steps),
            "status": plan.status,
            "timestamp": time.time()
        })
        
        # Prune old entries
        if len(self.context_history) > self.max_context_length:
            self.context_history = self.context_history[-self.max_context_length:]
    
    async def adapt_plan(self, feedback: Dict) -> Plan:
        """Adapt current plan based on feedback"""
        if self.current_plan is None:
            return Plan(goal="", steps=[], status="no_plan")
        
        return await self.process({
            "perception": feedback.get("perception", {}),
            "goal": self.current_goal,
            "feedback": feedback
        })


# =============================================================================
# ACTION AGENT
# =============================================================================

class ActionAgent(BaseAgent):
    """
    Executes actions on hardware:
    - Navigation (Isaac RL)
    - Manipulation (VLA / IK)
    - Voice (TTS)
    """
    
    def __init__(
        self,
        robotics_agent: Optional[Any] = None,
        vla_controller: Optional[Any] = None,
        rl_policy: Optional[Any] = None,
        tts_model: Optional[Any] = None
    ):
        super().__init__(AgentType.ACTION, "action")
        
        self.robotics_agent = robotics_agent  # UnifiedRoboticsAgent
        self.vla_controller = vla_controller  # SmolVLA / PI0
        self.rl_policy = rl_policy            # Isaac RL
        self.tts_model = tts_model            # Text-to-speech
        
        # Action queue for async execution
        self.action_queue: asyncio.Queue = asyncio.Queue()
        self.is_executing = False
        
        self.logger.info("ActionAgent initialized")
    
    async def process(self, action: Action) -> Dict[str, Any]:
        """Execute action on robot"""
        start_time = time.time()
        
        try:
            result = await self._execute_action(action)
            
            latency_ms = (time.time() - start_time) * 1000
            self.update_stats(result.get("success", False), latency_ms)
            
            return result
            
        except Exception as e:
            self.logger.error(f"Action execution failed: {e}")
            self.update_stats(False, (time.time() - start_time) * 1000)
            return {"success": False, "error": str(e)}
    
    async def _execute_action(self, action: Action) -> Dict[str, Any]:
        """Execute action based on type"""
        
        if action.action_type == ActionType.NAVIGATION:
            return await self._execute_navigation(action)
        elif action.action_type == ActionType.MANIPULATION:
            return await self._execute_manipulation(action)
        elif action.action_type == ActionType.VOICE:
            return await self._execute_voice(action)
        elif action.action_type == ActionType.VLA:
            return await self._execute_vla(action)
        else:
            return await self._execute_custom(action)
    
    async def _execute_navigation(self, action: Action) -> Dict[str, Any]:
        """Execute navigation action using Isaac RL"""
        if self.rl_policy is None and self.robotics_agent is None:
            return {"success": False, "error": "No navigation controller available"}
        
        try:
            if self.rl_policy:
                # Use Isaac RL policy
                observation = await self._get_robot_state()
                rl_action = self.rl_policy.infer(observation)
                
                if self.robotics_agent:
                    await self.robotics_agent.send_motor_command(rl_action)
                
                return {"success": True, "action": rl_action.tolist() if hasattr(rl_action, 'tolist') else rl_action}
            
            elif self.robotics_agent:
                # Use UnifiedRoboticsAgent directly
                if action.target_position is not None:
                    result = self.robotics_agent.plan_trajectory(
                        "robot",
                        action.target_position,
                        action.target_velocity or np.zeros(3)
                    )
                    return {"success": True, "trajectory": result}
            
            return {"success": False, "error": "Navigation not configured"}
            
        except Exception as e:
            self.logger.error(f"Navigation failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def _execute_manipulation(self, action: Action) -> Dict[str, Any]:
        """Execute manipulation action"""
        if self.vla_controller:
            # Use VLA for manipulation
            return await self._execute_vla(action)
        
        if self.robotics_agent:
            # Use IK-based manipulation
            try:
                if action.joint_commands is not None:
                    # Direct joint control
                    for i, cmd in enumerate(action.joint_commands):
                        await self.robotics_agent.send_joint_command(i, cmd)
                    return {"success": True, "joints_commanded": len(action.joint_commands)}
                
                elif action.target_position is not None:
                    # IK to target position
                    result = self.robotics_agent.compute_inverse_kinematics(
                        "robot",
                        action.target_position,
                        action.parameters.get("orientation")
                    )
                    return {"success": result.get("success", False), "ik_result": result}
                
            except Exception as e:
                self.logger.error(f"Manipulation failed: {e}")
                return {"success": False, "error": str(e)}
        
        return {"success": False, "error": "No manipulation controller available"}
    
    async def _execute_voice(self, action: Action) -> Dict[str, Any]:
        """Execute voice/TTS action"""
        if action.voice_text is None:
            return {"success": False, "error": "No voice text provided"}
        
        if self.tts_model:
            try:
                # Generate and play audio
                audio = await self.tts_model.synthesize(action.voice_text)
                # Play audio (implementation depends on hardware)
                return {"success": True, "text": action.voice_text}
            except Exception as e:
                self.logger.error(f"TTS failed: {e}")
                return {"success": False, "error": str(e)}
        
        # Fallback: just log the text
        self.logger.info(f"Voice output: {action.voice_text}")
        return {"success": True, "text": action.voice_text, "note": "TTS not available"}
    
    async def _execute_vla(self, action: Action) -> Dict[str, Any]:
        """Execute VLA-based action (SmolVLA / PI0)"""
        if self.vla_controller is None:
            return {"success": False, "error": "VLA controller not available"}
        
        try:
            from .vla_controller import VLAObservation
            
            obs_data = await self._get_observation()
            
            # Create VLAObservation with instruction
            vla_obs = VLAObservation(
                image=obs_data.get("image", np.zeros((224, 224, 3), dtype=np.uint8)),
                state=obs_data.get("state"),
                instruction=action.instruction or ""
            )
            
            vla_action = await self.vla_controller.act(vla_obs)
            
            # Execute VLA action on robot
            if self.robotics_agent and vla_action is not None:
                # VLA typically outputs joint positions/velocities
                if hasattr(vla_action, 'joint_positions'):
                    for i, pos in enumerate(vla_action.joint_positions):
                        await self.robotics_agent.send_joint_command(i, pos)
            
            return {"success": True, "vla_action": vla_action}
            
        except Exception as e:
            self.logger.error(f"VLA execution failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def _execute_custom(self, action: Action) -> Dict[str, Any]:
        """Execute custom action"""
        self.logger.info(f"Custom action: {action.instruction}")
        return {"success": True, "action": "custom", "instruction": action.instruction}
    
    async def _get_robot_state(self) -> np.ndarray:
        """Get current robot state for RL policy"""
        if self.robotics_agent:
            state = self.robotics_agent.memory.get('robot_states', {})
            # Convert to numpy array
            return np.zeros(64)  # Placeholder
        return np.zeros(64)
    
    async def _get_observation(self) -> Dict[str, Any]:
        """Get observation for VLA"""
        return {
            "image": None,
            "state": await self._get_robot_state()
        }


# =============================================================================
# SAFETY AGENT
# =============================================================================

class SafetyAgent(BaseAgent):
    """
    Monitors safety and can override actions:
    - Physics constraint validation
    - Collision detection
    - Emergency stop
    - Operational limits
    """
    
    def __init__(
        self,
        physics_constraints: Optional[Dict] = None,
        enable_collision_detection: bool = True
    ):
        super().__init__(AgentType.SAFETY, "safety")
        
        self.physics_constraints = physics_constraints or self._default_constraints()
        self.enable_collision_detection = enable_collision_detection
        
        # Emergency stop state
        self.emergency_stop_active = False
        
        # Violation history
        self.violation_history: List[Dict] = []
        
        self.logger.info("SafetyAgent initialized")
    
    def _default_constraints(self) -> Dict:
        return {
            "max_velocity": 10.0,        # m/s
            "max_acceleration": 5.0,     # m/s²
            "max_angular_velocity": 3.14, # rad/s
            "max_force": 1000.0,         # N
            "max_torque": 100.0,         # N⋅m
            "workspace_bounds": {
                "x": (-10, 10),
                "y": (-10, 10),
                "z": (0, 5)
            }
        }
    
    async def process(self, action: Action) -> SafetyStatus:
        """Validate action against safety constraints"""
        start_time = time.time()
        
        violations = []
        
        try:
            # Check emergency stop
            if self.emergency_stop_active:
                return SafetyStatus(
                    is_safe=False,
                    reason="Emergency stop active",
                    violations=["emergency_stop"]
                )
            
            # Check physics constraints
            physics_violations = self._check_physics_constraints(action)
            violations.extend(physics_violations)
            
            # Check workspace bounds
            bounds_violations = self._check_workspace_bounds(action)
            violations.extend(bounds_violations)
            
            # Check collision (if enabled)
            if self.enable_collision_detection:
                collision_violations = await self._check_collision(action)
                violations.extend(collision_violations)
            
            is_safe = len(violations) == 0
            
            if not is_safe:
                self._log_violation(action, violations)
            
            latency_ms = (time.time() - start_time) * 1000
            self.update_stats(is_safe, latency_ms)
            
            return SafetyStatus(
                is_safe=is_safe,
                reason="" if is_safe else f"Violations: {', '.join(violations)}",
                violations=violations
            )
            
        except Exception as e:
            self.logger.error(f"Safety check failed: {e}")
            return SafetyStatus(
                is_safe=False,
                reason=f"Safety check error: {e}",
                violations=["check_error"]
            )
    
    def _check_physics_constraints(self, action: Action) -> List[str]:
        """Check action against physics constraints"""
        violations = []
        
        if action.target_velocity is not None:
            velocity_mag = np.linalg.norm(action.target_velocity)
            if velocity_mag > self.physics_constraints["max_velocity"]:
                violations.append(f"velocity_exceeded:{velocity_mag:.2f}")
        
        return violations
    
    def _check_workspace_bounds(self, action: Action) -> List[str]:
        """Check if action is within workspace bounds"""
        violations = []
        
        if action.target_position is not None:
            bounds = self.physics_constraints["workspace_bounds"]
            pos = action.target_position
            
            if len(pos) >= 1 and not (bounds["x"][0] <= pos[0] <= bounds["x"][1]):
                violations.append(f"x_out_of_bounds:{pos[0]:.2f}")
            if len(pos) >= 2 and not (bounds["y"][0] <= pos[1] <= bounds["y"][1]):
                violations.append(f"y_out_of_bounds:{pos[1]:.2f}")
            if len(pos) >= 3 and not (bounds["z"][0] <= pos[2] <= bounds["z"][1]):
                violations.append(f"z_out_of_bounds:{pos[2]:.2f}")
        
        return violations
    
    async def _check_collision(self, action: Action) -> List[str]:
        """Check for potential collisions"""
        # Placeholder - will integrate with perception
        return []
    
    def _log_violation(self, action: Action, violations: List[str]):
        """Log safety violation"""
        self.violation_history.append({
            "action_type": action.action_type.value,
            "violations": violations,
            "timestamp": time.time()
        })
        
        self.logger.warning(f"Safety violation: {violations}")
    
    async def trigger_emergency_stop(self):
        """Trigger emergency stop"""
        self.emergency_stop_active = True
        self.logger.critical("🚨 EMERGENCY STOP TRIGGERED")
    
    async def clear_emergency_stop(self):
        """Clear emergency stop"""
        self.emergency_stop_active = False
        self.logger.info("✅ Emergency stop cleared")


# =============================================================================
# AGENT ORCHESTRATOR
# =============================================================================

class AgentOrchestrator:
    """
    Orchestrates all agents for agentic robotics control.
    Manages the perception → reasoning → action loop.
    """
    
    def __init__(
        self,
        autonomy_tier: AutonomyTier = AutonomyTier.TIER_1_VOICE_CONTROLLED,
        device_type: DeviceType = DeviceType.GENERIC
    ):
        self.autonomy_tier = autonomy_tier
        self.device_type = device_type
        self.logger = logging.getLogger("neurolinux.orchestrator")
        
        # Initialize agents
        self.perception_agent = PerceptionAgent()
        self.reasoning_agent = ReasoningAgent()
        self.action_agent = ActionAgent()
        self.safety_agent = SafetyAgent()
        
        # Control loop state
        self.is_running = False
        self.control_loop_task: Optional[asyncio.Task] = None
        
        # Current state
        self.current_goal: Optional[str] = None
        self.current_plan: Optional[Plan] = None
        self.last_observation: Optional[Observation] = None
        self.last_perception: Optional[Dict] = None
        
        # Callbacks
        self.on_action_request: Optional[Callable] = None  # For Tier 1 confirmation
        self.on_state_update: Optional[Callable] = None
        
        # Control frequencies (Hz)
        self.frequencies = {
            "perception": 30,
            "reasoning": 5,
            "action": 100,
            "safety": 100
        }
        
        self.logger.info(f"AgentOrchestrator initialized (Tier: {autonomy_tier.name}, Device: {device_type.value})")
    
    def set_nis_client(self, nis_client: Any):
        """Set NIS Protocol client for reasoning"""
        self.reasoning_agent.nis_client = nis_client
    
    def set_robotics_agent(self, robotics_agent: Any):
        """Set UnifiedRoboticsAgent for action execution"""
        self.action_agent.robotics_agent = robotics_agent
    
    def set_vla_controller(self, vla_controller: Any):
        """Set VLA controller (SmolVLA / PI0)"""
        self.action_agent.vla_controller = vla_controller
    
    def set_rl_policy(self, rl_policy: Any):
        """Set RL policy (Isaac RL)"""
        self.action_agent.rl_policy = rl_policy
    
    def set_vision_model(self, vision_model: Any):
        """Set vision model for perception"""
        self.perception_agent.vision_model = vision_model
    
    def set_audio_model(self, audio_model: Any):
        """Set audio model for perception"""
        self.perception_agent.audio_model = audio_model
    
    async def set_goal(self, goal: str):
        """Set current goal for the robot"""
        self.current_goal = goal
        self.logger.info(f"Goal set: {goal}")
        
        # Generate initial plan
        self.current_plan = await self.reasoning_agent.process({
            "perception": self.last_perception or {},
            "goal": goal
        })
    
    async def process_observation(self, observation: Observation) -> Dict[str, Any]:
        """Process a single observation through the agent pipeline"""
        self.last_observation = observation
        
        # 1. Perception
        perception = await self.perception_agent.process(observation)
        self.last_perception = perception
        
        # 2. Check for voice commands (Tier 1)
        if perception.get("audio_intent"):
            await self._handle_voice_command(perception)
        
        # 3. Reasoning (if we have a goal)
        if self.current_goal:
            plan = await self.reasoning_agent.process({
                "perception": perception,
                "goal": self.current_goal
            })
            self.current_plan = plan
        
        # 4. Execute next action (based on autonomy tier)
        action_result = None
        if self.current_plan and self.current_plan.steps:
            action_result = await self._execute_next_action()
        
        # 5. State update callback
        if self.on_state_update:
            await self.on_state_update({
                "perception": perception,
                "plan": self.current_plan,
                "action_result": action_result
            })
        
        return {
            "perception": perception,
            "plan": self.current_plan,
            "action_result": action_result
        }
    
    async def _handle_voice_command(self, perception: Dict):
        """Handle voice command from perception"""
        intent = perception.get("audio_intent", {})
        text = perception.get("audio_text", "")
        
        if intent.get("type") == "goal":
            await self.set_goal(text)
        elif intent.get("type") == "stop":
            await self.safety_agent.trigger_emergency_stop()
        elif intent.get("type") == "resume":
            await self.safety_agent.clear_emergency_stop()
    
    async def _execute_next_action(self) -> Optional[Dict]:
        """Execute next action from current plan"""
        if not self.current_plan or not self.current_plan.steps:
            return None
        
        if self.current_plan.current_step >= len(self.current_plan.steps):
            self.current_plan.status = "completed"
            return {"status": "plan_completed"}
        
        action = self.current_plan.steps[self.current_plan.current_step]
        
        # Safety check
        safety_status = await self.safety_agent.process(action)
        if not safety_status.is_safe:
            self.logger.warning(f"Action blocked by safety: {safety_status.reason}")
            return {"status": "blocked", "reason": safety_status.reason}
        
        # Tier 1: Request human confirmation
        if self.autonomy_tier == AutonomyTier.TIER_1_VOICE_CONTROLLED:
            if self.on_action_request:
                confirmed = await self.on_action_request(action)
                if not confirmed:
                    return {"status": "rejected_by_human"}
        
        # Execute action
        result = await self.action_agent.process(action)
        
        if result.get("success"):
            self.current_plan.current_step += 1
        
        return result
    
    async def start_control_loop(self, observation_source: Callable):
        """Start the main control loop"""
        self.is_running = True
        self.control_loop_task = asyncio.create_task(
            self._control_loop(observation_source)
        )
        self.logger.info("Control loop started")
    
    async def stop_control_loop(self):
        """Stop the control loop"""
        self.is_running = False
        if self.control_loop_task:
            self.control_loop_task.cancel()
            try:
                await self.control_loop_task
            except asyncio.CancelledError:
                pass
        self.logger.info("Control loop stopped")
    
    async def _control_loop(self, observation_source: Callable):
        """Main control loop"""
        perception_interval = 1.0 / self.frequencies["perception"]
        
        while self.is_running:
            try:
                loop_start = time.time()
                
                # Get observation
                observation = await observation_source()
                
                # Process through pipeline
                await self.process_observation(observation)
                
                # Maintain loop frequency
                elapsed = time.time() - loop_start
                sleep_time = max(0, perception_interval - elapsed)
                await asyncio.sleep(sleep_time)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Control loop error: {e}")
                await asyncio.sleep(0.1)
    
    def get_status(self) -> Dict[str, Any]:
        """Get current orchestrator status"""
        return {
            "autonomy_tier": self.autonomy_tier.name,
            "device_type": self.device_type.value,
            "is_running": self.is_running,
            "current_goal": self.current_goal,
            "current_plan_status": self.current_plan.status if self.current_plan else None,
            "emergency_stop": self.safety_agent.emergency_stop_active,
            "agent_stats": {
                "perception": self.perception_agent.stats,
                "reasoning": self.reasoning_agent.stats,
                "action": self.action_agent.stats,
                "safety": self.safety_agent.stats
            }
        }


# =============================================================================
# FACTORY FUNCTION
# =============================================================================

def create_agentic_controller(
    autonomy_tier: AutonomyTier = AutonomyTier.TIER_1_VOICE_CONTROLLED,
    device_type: DeviceType = DeviceType.GENERIC,
    nis_client: Optional[Any] = None,
    robotics_agent: Optional[Any] = None
) -> AgentOrchestrator:
    """
    Factory function to create an agentic controller.
    
    Args:
        autonomy_tier: Level of autonomy
        device_type: Type of device
        nis_client: NIS Protocol client for reasoning
        robotics_agent: UnifiedRoboticsAgent for action execution
    
    Returns:
        Configured AgentOrchestrator
    """
    orchestrator = AgentOrchestrator(
        autonomy_tier=autonomy_tier,
        device_type=device_type
    )
    
    if nis_client:
        orchestrator.set_nis_client(nis_client)
    
    if robotics_agent:
        orchestrator.set_robotics_agent(robotics_agent)
    
    return orchestrator
