"""
NeuroLinux VLA Controller
Vision-Language-Action model controller for edge robotics

Supports:
- SmolVLA (450M params) - Runs on Pi 5, Jetson Nano
- PI0 / PI0.5 - Runs on Jetson Orin
- GR00T N1.5 - Runs on Jetson Orin

Copyright 2026 Organica AI Solutions
Licensed under Apache License 2.0
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, Any, List, Optional, Callable, Tuple
import numpy as np

logger = logging.getLogger("neurolinux.vla_controller")


class VLAModelType(Enum):
    """Supported VLA model types"""
    SMOLVLA = "smolvla"           # 450M params, edge-friendly
    PI0 = "pi0"                   # Physical Intelligence base
    PI0_5 = "pi0.5"               # Physical Intelligence improved
    GROOT_N1_5 = "groot_n1.5"     # NVIDIA cross-embodiment


@dataclass
class VLAConfig:
    """Configuration for VLA controller"""
    model_type: VLAModelType = VLAModelType.SMOLVLA
    model_path: Optional[str] = None
    device: str = "cpu"  # "cpu", "cuda", "mps"
    
    # Inference settings
    action_chunk_size: int = 10
    enable_async: bool = True
    max_inference_time_ms: float = 200.0
    
    # Image preprocessing
    image_size: Tuple[int, int] = (224, 224)
    normalize_images: bool = True
    
    # Action space
    action_dim: int = 7  # Typical: 6 DOF + gripper
    action_scale: float = 1.0


@dataclass
class VLAObservation:
    """Observation for VLA model"""
    image: np.ndarray                    # Camera image (H, W, C)
    state: Optional[np.ndarray] = None   # Robot state (joint positions)
    instruction: str = ""                # Natural language instruction
    wrist_image: Optional[np.ndarray] = None  # Optional wrist camera
    depth_image: Optional[np.ndarray] = None  # Optional depth
    timestamp: float = field(default_factory=time.time)


@dataclass
class VLAAction:
    """Action output from VLA model"""
    joint_positions: np.ndarray          # Target joint positions
    joint_velocities: Optional[np.ndarray] = None
    gripper_action: float = 0.0          # Gripper open/close
    confidence: float = 1.0
    action_chunk: Optional[np.ndarray] = None  # Full action chunk
    timestamp: float = field(default_factory=time.time)


class VLAController:
    """
    Vision-Language-Action controller for NeuroLinux.
    
    Provides unified interface for different VLA models:
    - SmolVLA: Lightweight, runs on edge devices
    - PI0/PI0.5: Open-world generalization
    - GR00T N1.5: Cross-embodiment foundation model
    
    Features:
    - Asynchronous inference for smooth control
    - Action chunking for temporal consistency
    - Automatic model selection based on hardware
    """
    
    def __init__(self, config: Optional[VLAConfig] = None):
        self.config = config or VLAConfig()
        self.logger = logging.getLogger("neurolinux.vla")
        
        # Model state
        self._model = None
        self._model_loaded = False
        
        # Async inference state
        self._action_queue: asyncio.Queue = asyncio.Queue()
        self._current_action_chunk: Optional[np.ndarray] = None
        self._chunk_index: int = 0
        self._inference_task: Optional[asyncio.Task] = None
        
        # Performance tracking
        self.stats = {
            "inferences": 0,
            "avg_latency_ms": 0.0,
            "actions_executed": 0
        }
        
        self.logger.info(f"VLAController initialized (model: {self.config.model_type.value})")
    
    async def load_model(self) -> bool:
        """Load VLA model"""
        try:
            if self.config.model_type == VLAModelType.SMOLVLA:
                return await self._load_smolvla()
            elif self.config.model_type in [VLAModelType.PI0, VLAModelType.PI0_5]:
                return await self._load_pi0()
            elif self.config.model_type == VLAModelType.GROOT_N1_5:
                return await self._load_groot()
            else:
                self.logger.error(f"Unknown model type: {self.config.model_type}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to load model: {e}")
            return False
    
    async def _load_smolvla(self) -> bool:
        """Load SmolVLA model"""
        try:
            # Try LeRobot first
            try:
                from lerobot.common.policies.smolvla.modeling_smolvla import SmolVLAPolicy
                
                model_path = self.config.model_path or "lerobot/smolvla_base"
                self._model = SmolVLAPolicy.from_pretrained(model_path)
                
                # Move to device
                if self.config.device != "cpu":
                    import torch
                    self._model = self._model.to(self.config.device)
                
                self._model_loaded = True
                self.logger.info(f"SmolVLA loaded from LeRobot: {model_path}")
                return True
                
            except ImportError:
                self.logger.warning("LeRobot not installed, using mock model")
                self._model = MockVLAModel(self.config)
                self._model_loaded = True
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to load SmolVLA: {e}")
            return False
    
    async def _load_pi0(self) -> bool:
        """Load PI0/PI0.5 model"""
        try:
            try:
                from lerobot.common.policies.pi0.modeling_pi0 import Pi0Policy
                
                model_name = "pi0_base" if self.config.model_type == VLAModelType.PI0 else "pi0.5_base"
                model_path = self.config.model_path or f"physical-intelligence/{model_name}"
                
                self._model = Pi0Policy.from_pretrained(model_path)
                
                if self.config.device != "cpu":
                    import torch
                    self._model = self._model.to(self.config.device)
                
                self._model_loaded = True
                self.logger.info(f"PI0 loaded: {model_path}")
                return True
                
            except ImportError:
                self.logger.warning("LeRobot PI0 not available, using mock model")
                self._model = MockVLAModel(self.config)
                self._model_loaded = True
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to load PI0: {e}")
            return False
    
    async def _load_groot(self) -> bool:
        """Load GR00T N1.5 model"""
        try:
            try:
                from lerobot.common.policies.groot.modeling_groot import GrootPolicy
                
                model_path = self.config.model_path or "nvidia/GR00T-N1.5-3B"
                self._model = GrootPolicy.from_pretrained(model_path)
                
                if self.config.device != "cpu":
                    import torch
                    self._model = self._model.to(self.config.device)
                
                self._model_loaded = True
                self.logger.info(f"GR00T loaded: {model_path}")
                return True
                
            except ImportError:
                self.logger.warning("LeRobot GR00T not available, using mock model")
                self._model = MockVLAModel(self.config)
                self._model_loaded = True
                return True
                
        except Exception as e:
            self.logger.error(f"Failed to load GR00T: {e}")
            return False
    
    async def unload_model(self):
        """Unload model and free memory"""
        if self._inference_task:
            self._inference_task.cancel()
        
        self._model = None
        self._model_loaded = False
        self._current_action_chunk = None
        
        # Force garbage collection
        import gc
        gc.collect()
        
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
        except ImportError:
            pass
        
        self.logger.info("Model unloaded")
    
    async def act(
        self,
        observation: VLAObservation
    ) -> VLAAction:
        """
        Generate action from observation.
        
        Args:
            observation: VLAObservation with image, state, and instruction
            
        Returns:
            VLAAction with joint positions and gripper action
        """
        if not self._model_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        start_time = time.time()
        
        try:
            # Preprocess observation
            processed_obs = self._preprocess_observation(observation)
            
            # Run inference
            if self.config.enable_async:
                raw_action = await self._async_infer(processed_obs)
            else:
                raw_action = self._sync_infer(processed_obs)
            
            # Postprocess action
            action = self._postprocess_action(raw_action)
            
            # Update stats
            latency_ms = (time.time() - start_time) * 1000
            self._update_stats(latency_ms)
            
            return action
            
        except Exception as e:
            self.logger.error(f"Inference failed: {e}")
            # Return safe zero action
            return VLAAction(
                joint_positions=np.zeros(self.config.action_dim),
                confidence=0.0
            )
    
    def _preprocess_observation(self, observation: VLAObservation) -> Dict[str, Any]:
        """Preprocess observation for model"""
        processed = {}
        
        # Process image
        if observation.image is not None:
            image = observation.image
            
            # Resize if needed
            if image.shape[:2] != self.config.image_size:
                image = self._resize_image(image, self.config.image_size)
            
            # Normalize
            if self.config.normalize_images:
                image = image.astype(np.float32) / 255.0
            
            processed["observation.image"] = image
        
        # Process state
        if observation.state is not None:
            processed["observation.state"] = observation.state.astype(np.float32)
        else:
            processed["observation.state"] = np.zeros(self.config.action_dim, dtype=np.float32)
        
        # Process instruction
        processed["task"] = observation.instruction
        
        # Optional: wrist camera
        if observation.wrist_image is not None:
            wrist = observation.wrist_image
            if wrist.shape[:2] != self.config.image_size:
                wrist = self._resize_image(wrist, self.config.image_size)
            if self.config.normalize_images:
                wrist = wrist.astype(np.float32) / 255.0
            processed["observation.wrist_image"] = wrist
        
        return processed
    
    def _resize_image(self, image: np.ndarray, size: Tuple[int, int]) -> np.ndarray:
        """Resize image to target size"""
        try:
            import cv2
            return cv2.resize(image, size)
        except ImportError:
            # Fallback: simple resize using numpy
            from PIL import Image
            pil_image = Image.fromarray(image)
            pil_image = pil_image.resize(size)
            return np.array(pil_image)
    
    def _sync_infer(self, observation: Dict[str, Any]) -> np.ndarray:
        """Synchronous inference"""
        try:
            import torch
            with torch.no_grad():
                action = self._model.select_action(observation)
            return action
        except ImportError:
            # No torch - use mock
            return self._model.select_action(observation)
    
    async def _async_infer(self, observation: Dict[str, Any]) -> np.ndarray:
        """Asynchronous inference"""
        import concurrent.futures
        
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor() as executor:
            action = await loop.run_in_executor(
                executor,
                self._sync_infer,
                observation
            )
        
        return action
    
    def _postprocess_action(self, raw_action: np.ndarray) -> VLAAction:
        """Postprocess raw action from model"""
        # Handle action chunks
        if len(raw_action.shape) > 1:
            # Action chunk: (chunk_size, action_dim)
            self._current_action_chunk = raw_action
            self._chunk_index = 0
            action = raw_action[0]
        else:
            action = raw_action
        
        # Scale action
        action = action * self.config.action_scale
        
        # Split into joint positions and gripper
        if len(action) > self.config.action_dim - 1:
            joint_positions = action[:self.config.action_dim - 1]
            gripper_action = action[-1]
        else:
            joint_positions = action
            gripper_action = 0.0
        
        return VLAAction(
            joint_positions=joint_positions,
            gripper_action=float(gripper_action),
            action_chunk=self._current_action_chunk,
            confidence=1.0
        )
    
    def get_next_chunk_action(self) -> Optional[VLAAction]:
        """Get next action from current chunk (for smooth execution)"""
        if self._current_action_chunk is None:
            return None
        
        self._chunk_index += 1
        
        if self._chunk_index >= len(self._current_action_chunk):
            return None
        
        action = self._current_action_chunk[self._chunk_index]
        action = action * self.config.action_scale
        
        if len(action) > self.config.action_dim - 1:
            joint_positions = action[:self.config.action_dim - 1]
            gripper_action = action[-1]
        else:
            joint_positions = action
            gripper_action = 0.0
        
        return VLAAction(
            joint_positions=joint_positions,
            gripper_action=float(gripper_action),
            confidence=1.0
        )
    
    def _update_stats(self, latency_ms: float):
        """Update performance statistics"""
        self.stats["inferences"] += 1
        n = self.stats["inferences"]
        self.stats["avg_latency_ms"] = (
            (self.stats["avg_latency_ms"] * (n - 1) + latency_ms) / n
        )
    
    # =========================================================================
    # ASYNC CONTROL LOOP
    # =========================================================================
    
    async def start_async_control(
        self,
        observation_source: Callable[[], VLAObservation],
        action_sink: Callable[[VLAAction], None],
        instruction: str,
        control_frequency_hz: float = 10.0
    ):
        """
        Start asynchronous control loop.
        
        Pipelines inference and execution for smooth control:
        - Execute current action while computing next
        - Results in 2x throughput
        
        Args:
            observation_source: Async function returning observations
            action_sink: Async function to execute actions
            instruction: Task instruction
            control_frequency_hz: Control loop frequency
        """
        self._inference_task = asyncio.create_task(
            self._async_control_loop(
                observation_source,
                action_sink,
                instruction,
                control_frequency_hz
            )
        )
        self.logger.info(f"Async control started at {control_frequency_hz} Hz")
    
    async def stop_async_control(self):
        """Stop async control loop"""
        if self._inference_task:
            self._inference_task.cancel()
            try:
                await self._inference_task
            except asyncio.CancelledError:
                pass
        self.logger.info("Async control stopped")
    
    async def _async_control_loop(
        self,
        observation_source: Callable,
        action_sink: Callable,
        instruction: str,
        frequency_hz: float
    ):
        """Async control loop implementation"""
        interval = 1.0 / frequency_hz
        prev_action: Optional[VLAAction] = None
        
        while True:
            try:
                loop_start = time.time()
                
                # Get observation
                obs = await observation_source()
                obs.instruction = instruction
                
                # Start inference (non-blocking)
                inference_task = asyncio.create_task(self.act(obs))
                
                # Execute previous action while computing
                if prev_action is not None:
                    await action_sink(prev_action)
                    self.stats["actions_executed"] += 1
                
                # Get new action
                prev_action = await inference_task
                
                # Maintain frequency
                elapsed = time.time() - loop_start
                sleep_time = max(0, interval - elapsed)
                await asyncio.sleep(sleep_time)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                self.logger.error(f"Control loop error: {e}")
                await asyncio.sleep(0.1)
    
    def get_status(self) -> Dict[str, Any]:
        """Get controller status"""
        return {
            "model_type": self.config.model_type.value,
            "model_loaded": self._model_loaded,
            "device": self.config.device,
            "async_enabled": self.config.enable_async,
            "stats": self.stats,
            "has_action_chunk": self._current_action_chunk is not None,
            "chunk_index": self._chunk_index
        }


class MockVLAModel:
    """Mock VLA model for testing without actual model"""
    
    def __init__(self, config: VLAConfig):
        self.config = config
        self.logger = logging.getLogger("neurolinux.vla.mock")
        self.logger.info("Using mock VLA model")
    
    def select_action(self, observation: Dict[str, Any]) -> np.ndarray:
        """Generate mock action"""
        # Return small random actions
        action = np.random.randn(self.config.action_dim) * 0.01
        return action.astype(np.float32)
    
    def to(self, device: str):
        """Mock device transfer"""
        return self


# =============================================================================
# FACTORY FUNCTIONS
# =============================================================================

def create_vla_controller(
    model_type: str = "smolvla",
    device: str = "auto",
    model_path: Optional[str] = None
) -> VLAController:
    """
    Factory function to create VLA controller.
    
    Args:
        model_type: "smolvla", "pi0", "pi0.5", "groot"
        device: "cpu", "cuda", "mps", or "auto"
        model_path: Optional custom model path
        
    Returns:
        Configured VLAController
    """
    # Auto-detect device
    if device == "auto":
        device = _detect_best_device()
    
    # Map model type string to enum
    model_type_map = {
        "smolvla": VLAModelType.SMOLVLA,
        "pi0": VLAModelType.PI0,
        "pi0.5": VLAModelType.PI0_5,
        "groot": VLAModelType.GROOT_N1_5,
        "groot_n1.5": VLAModelType.GROOT_N1_5
    }
    
    vla_type = model_type_map.get(model_type.lower(), VLAModelType.SMOLVLA)
    
    config = VLAConfig(
        model_type=vla_type,
        model_path=model_path,
        device=device
    )
    
    return VLAController(config)


def _detect_best_device() -> str:
    """Detect best available device"""
    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
    except ImportError:
        pass
    
    return "cpu"


async def auto_select_model_for_hardware() -> VLAModelType:
    """
    Auto-select best VLA model based on hardware.
    
    Returns:
        Best VLAModelType for current hardware
    """
    import platform
    
    # Check for Jetson
    try:
        with open("/etc/nv_tegra_release", "r") as f:
            tegra_info = f.read()
            if "Orin" in tegra_info:
                return VLAModelType.PI0_5  # Orin can run PI0.5
            else:
                return VLAModelType.SMOLVLA  # Nano/Xavier use SmolVLA
    except FileNotFoundError:
        pass
    
    # Check for Raspberry Pi
    try:
        with open("/proc/device-tree/model", "r") as f:
            model = f.read()
            if "Raspberry Pi 5" in model:
                return VLAModelType.SMOLVLA
    except FileNotFoundError:
        pass
    
    # Check CUDA availability
    try:
        import torch
        if torch.cuda.is_available():
            # Check GPU memory
            gpu_mem = torch.cuda.get_device_properties(0).total_memory
            if gpu_mem > 8 * 1024**3:  # > 8GB
                return VLAModelType.PI0_5
            else:
                return VLAModelType.SMOLVLA
    except ImportError:
        pass
    
    # Default to SmolVLA (most compatible)
    return VLAModelType.SMOLVLA
