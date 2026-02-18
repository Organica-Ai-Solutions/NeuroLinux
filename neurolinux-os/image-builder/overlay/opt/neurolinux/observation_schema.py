#!/usr/bin/env python3
"""
NeuroLinux Observation Schema

Standardized schema for nodes to publish observations (not conclusions).
Per Federation Principles: "Nodes emit raw or lightly processed facts.
Conclusions belong higher in the NIS stack."

This module defines the canonical observation types that all NeuroLinux
devices should use when reporting to the federation.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
import json
import hashlib
import uuid


# ============================================================================
# OBSERVATION TYPES
# ============================================================================

class ObservationType(str, Enum):
    """Categories of observations that nodes can emit."""
    # Sensor observations
    POSITION = "position"
    VELOCITY = "velocity"
    ACCELERATION = "acceleration"
    ORIENTATION = "orientation"
    TEMPERATURE = "temperature"
    PRESSURE = "pressure"
    HUMIDITY = "humidity"
    LIGHT = "light"
    SOUND = "sound"
    
    # Vision observations
    OBJECT_DETECTED = "object_detected"
    FACE_DETECTED = "face_detected"
    SCENE_CLASSIFICATION = "scene_classification"
    MOTION_DETECTED = "motion_detected"
    ANOMALY_VISUAL = "anomaly_visual"
    
    # Audio observations
    SPEECH_DETECTED = "speech_detected"
    COMMAND_RECOGNIZED = "command_recognized"
    ANOMALY_AUDIO = "anomaly_audio"
    
    # System observations
    RESOURCE_USAGE = "resource_usage"
    NETWORK_STATUS = "network_status"
    BATTERY_STATUS = "battery_status"
    SENSOR_HEALTH = "sensor_health"
    
    # Robotics observations
    MOTOR_STATE = "motor_state"
    JOINT_POSITION = "joint_position"
    COLLISION_PROXIMITY = "collision_proximity"
    PATH_DEVIATION = "path_deviation"
    
    # CAN Bus observations
    CAN_MESSAGE = "can_message"
    OBD_READING = "obd_reading"
    
    # Learning observations
    TRAINING_EXAMPLE = "training_example"
    MODEL_INFERENCE = "model_inference"
    KNOWLEDGE_GAP = "knowledge_gap"


class ConfidenceLevel(str, Enum):
    """Confidence levels for observations."""
    VERY_LOW = "very_low"      # < 0.2
    LOW = "low"                # 0.2 - 0.4
    MEDIUM = "medium"          # 0.4 - 0.6
    HIGH = "high"              # 0.6 - 0.8
    VERY_HIGH = "very_high"    # > 0.8


class SensorQuality(str, Enum):
    """Sensor quality indicators."""
    NOMINAL = "nominal"
    DEGRADED = "degraded"
    CALIBRATING = "calibrating"
    FAILED = "failed"
    UNKNOWN = "unknown"


# ============================================================================
# OBSERVATION DATA CLASSES
# ============================================================================

@dataclass
class SensorMetadata:
    """Metadata about the sensor that produced the observation."""
    sensor_id: str
    sensor_type: str
    quality: SensorQuality = SensorQuality.NOMINAL
    calibration_date: Optional[str] = None
    noise_level: float = 0.0  # 0-1 scale
    sample_rate_hz: Optional[float] = None


@dataclass
class Observation:
    """
    Base observation class - the canonical format for all node emissions.
    
    Key principle: Observations are FACTS, not CONCLUSIONS.
    
    Good: "velocity dropped from 12.5 to 3.2 m/s"
    Bad: "collision imminent!"
    """
    # Required fields
    observation_id: str
    observation_type: ObservationType
    device_id: str
    timestamp: str
    
    # The actual observation data (type-specific)
    data: Dict[str, Any]
    
    # Confidence and quality
    confidence: float = 0.5  # 0-1 scale
    confidence_level: ConfidenceLevel = ConfidenceLevel.MEDIUM
    
    # Sensor information
    sensor: Optional[SensorMetadata] = None
    
    # Context
    context: Dict[str, Any] = field(default_factory=dict)
    
    # TTL in seconds (soft state)
    ttl_seconds: int = 30
    
    # For deduplication
    content_hash: str = ""
    
    def __post_init__(self):
        """Compute content hash for deduplication."""
        if not self.content_hash:
            content = json.dumps({
                "type": self.observation_type.value if isinstance(self.observation_type, Enum) else self.observation_type,
                "data": self.data,
                "device_id": self.device_id
            }, sort_keys=True)
            self.content_hash = hashlib.sha256(content.encode()).hexdigest()[:16]
        
        # Set confidence level from numeric confidence
        if self.confidence < 0.2:
            self.confidence_level = ConfidenceLevel.VERY_LOW
        elif self.confidence < 0.4:
            self.confidence_level = ConfidenceLevel.LOW
        elif self.confidence < 0.6:
            self.confidence_level = ConfidenceLevel.MEDIUM
        elif self.confidence < 0.8:
            self.confidence_level = ConfidenceLevel.HIGH
        else:
            self.confidence_level = ConfidenceLevel.VERY_HIGH
    
    def is_expired(self) -> bool:
        """Check if observation has exceeded its TTL."""
        try:
            obs_time = datetime.fromisoformat(self.timestamp)
            age = (datetime.utcnow() - obs_time).total_seconds()
            return age > self.ttl_seconds
        except:
            return True
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        result = asdict(self)
        if isinstance(self.observation_type, Enum):
            result["observation_type"] = self.observation_type.value
        if self.sensor and isinstance(self.sensor.quality, Enum):
            result["sensor"]["quality"] = self.sensor.quality.value
        if isinstance(self.confidence_level, Enum):
            result["confidence_level"] = self.confidence_level.value
        return result
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict())


# ============================================================================
# OBSERVATION FACTORIES
# ============================================================================

class ObservationFactory:
    """Factory for creating standardized observations."""
    
    def __init__(self, device_id: str):
        self.device_id = device_id
    
    def _create_base(
        self,
        obs_type: ObservationType,
        data: Dict[str, Any],
        confidence: float = 0.5,
        sensor: Optional[SensorMetadata] = None,
        context: Optional[Dict[str, Any]] = None,
        ttl: int = 30
    ) -> Observation:
        """Create a base observation with common fields."""
        return Observation(
            observation_id=str(uuid.uuid4()),
            observation_type=obs_type,
            device_id=self.device_id,
            timestamp=datetime.utcnow().isoformat(),
            data=data,
            confidence=confidence,
            sensor=sensor,
            context=context or {},
            ttl_seconds=ttl
        )
    
    # ==================== Position/Motion ====================
    
    def position(
        self,
        latitude: float,
        longitude: float,
        altitude: Optional[float] = None,
        accuracy_meters: float = 10.0,
        source: str = "gps",
        confidence: float = 0.8
    ) -> Observation:
        """Create a position observation."""
        return self._create_base(
            ObservationType.POSITION,
            {
                "latitude": latitude,
                "longitude": longitude,
                "altitude": altitude,
                "accuracy_meters": accuracy_meters,
                "source": source
            },
            confidence=confidence,
            ttl=10  # Position data expires fast
        )
    
    def velocity(
        self,
        vx: float,
        vy: float,
        vz: float = 0.0,
        unit: str = "m/s",
        confidence: float = 0.7
    ) -> Observation:
        """Create a velocity observation."""
        speed = (vx**2 + vy**2 + vz**2) ** 0.5
        return self._create_base(
            ObservationType.VELOCITY,
            {
                "vx": vx,
                "vy": vy,
                "vz": vz,
                "speed": speed,
                "unit": unit
            },
            confidence=confidence,
            ttl=5  # Velocity changes rapidly
        )
    
    def velocity_delta(
        self,
        from_speed: float,
        to_speed: float,
        duration_seconds: float,
        unit: str = "m/s",
        confidence: float = 0.7
    ) -> Observation:
        """Create a velocity change observation (key for traffic-like analysis)."""
        return self._create_base(
            ObservationType.VELOCITY,
            {
                "from_speed": from_speed,
                "to_speed": to_speed,
                "delta": to_speed - from_speed,
                "duration_seconds": duration_seconds,
                "unit": unit,
                "is_delta": True
            },
            confidence=confidence,
            ttl=10
        )
    
    def acceleration(
        self,
        ax: float,
        ay: float,
        az: float,
        unit: str = "m/s2",
        confidence: float = 0.8
    ) -> Observation:
        """Create an acceleration observation."""
        return self._create_base(
            ObservationType.ACCELERATION,
            {"ax": ax, "ay": ay, "az": az, "unit": unit},
            confidence=confidence,
            ttl=5
        )
    
    # ==================== Vision ====================
    
    def object_detected(
        self,
        class_name: str,
        bbox: Tuple[int, int, int, int],  # x, y, width, height
        confidence: float,
        frame_id: Optional[int] = None
    ) -> Observation:
        """Create an object detection observation."""
        return self._create_base(
            ObservationType.OBJECT_DETECTED,
            {
                "class_name": class_name,
                "bbox": {"x": bbox[0], "y": bbox[1], "width": bbox[2], "height": bbox[3]},
                "frame_id": frame_id
            },
            confidence=confidence,
            ttl=5
        )
    
    def motion_detected(
        self,
        region: Tuple[int, int, int, int],
        intensity: float,
        direction: Optional[Tuple[float, float]] = None,
        confidence: float = 0.6
    ) -> Observation:
        """Create a motion detection observation."""
        return self._create_base(
            ObservationType.MOTION_DETECTED,
            {
                "region": {"x": region[0], "y": region[1], "width": region[2], "height": region[3]},
                "intensity": intensity,
                "direction": {"dx": direction[0], "dy": direction[1]} if direction else None
            },
            confidence=confidence,
            ttl=5
        )
    
    # ==================== Audio ====================
    
    def speech_detected(
        self,
        transcript: str,
        language: str = "en",
        confidence: float = 0.7
    ) -> Observation:
        """Create a speech detection observation."""
        return self._create_base(
            ObservationType.SPEECH_DETECTED,
            {
                "transcript": transcript,
                "language": language,
                "word_count": len(transcript.split())
            },
            confidence=confidence,
            ttl=30
        )
    
    def command_recognized(
        self,
        command: str,
        parameters: Dict[str, Any],
        confidence: float = 0.8
    ) -> Observation:
        """Create a command recognition observation."""
        return self._create_base(
            ObservationType.COMMAND_RECOGNIZED,
            {
                "command": command,
                "parameters": parameters
            },
            confidence=confidence,
            ttl=30
        )
    
    # ==================== System ====================
    
    def resource_usage(
        self,
        cpu_percent: float,
        memory_percent: float,
        disk_percent: Optional[float] = None,
        gpu_percent: Optional[float] = None,
        temperature_c: Optional[float] = None
    ) -> Observation:
        """Create a resource usage observation."""
        return self._create_base(
            ObservationType.RESOURCE_USAGE,
            {
                "cpu_percent": cpu_percent,
                "memory_percent": memory_percent,
                "disk_percent": disk_percent,
                "gpu_percent": gpu_percent,
                "temperature_c": temperature_c
            },
            confidence=0.95,  # System metrics are reliable
            ttl=60
        )
    
    def battery_status(
        self,
        percent: float,
        is_charging: bool,
        voltage: Optional[float] = None,
        estimated_minutes: Optional[int] = None
    ) -> Observation:
        """Create a battery status observation."""
        return self._create_base(
            ObservationType.BATTERY_STATUS,
            {
                "percent": percent,
                "is_charging": is_charging,
                "voltage": voltage,
                "estimated_minutes": estimated_minutes
            },
            confidence=0.9,
            ttl=60
        )
    
    # ==================== Robotics ====================
    
    def collision_proximity(
        self,
        distance_meters: float,
        direction: Tuple[float, float, float],
        object_type: Optional[str] = None,
        confidence: float = 0.7
    ) -> Observation:
        """Create a collision proximity observation."""
        return self._create_base(
            ObservationType.COLLISION_PROXIMITY,
            {
                "distance_meters": distance_meters,
                "direction": {"x": direction[0], "y": direction[1], "z": direction[2]},
                "object_type": object_type
            },
            confidence=confidence,
            ttl=1  # Critical safety data - very short TTL
        )
    
    def joint_position(
        self,
        joint_id: str,
        position_degrees: float,
        velocity_dps: Optional[float] = None,
        torque_nm: Optional[float] = None,
        confidence: float = 0.9
    ) -> Observation:
        """Create a joint position observation."""
        return self._create_base(
            ObservationType.JOINT_POSITION,
            {
                "joint_id": joint_id,
                "position_degrees": position_degrees,
                "velocity_dps": velocity_dps,
                "torque_nm": torque_nm
            },
            confidence=confidence,
            ttl=10
        )
    
    # ==================== CAN Bus ====================
    
    def can_message(
        self,
        arbitration_id: int,
        data: bytes,
        is_extended: bool = False,
        channel: str = "can0"
    ) -> Observation:
        """Create a CAN message observation."""
        return self._create_base(
            ObservationType.CAN_MESSAGE,
            {
                "arbitration_id": hex(arbitration_id),
                "data": data.hex(),
                "dlc": len(data),
                "is_extended": is_extended,
                "channel": channel
            },
            confidence=0.99,  # CAN is deterministic
            ttl=5
        )
    
    def obd_reading(
        self,
        pid: str,
        value: float,
        unit: str,
        name: str
    ) -> Observation:
        """Create an OBD-II reading observation."""
        return self._create_base(
            ObservationType.OBD_READING,
            {
                "pid": pid,
                "value": value,
                "unit": unit,
                "name": name
            },
            confidence=0.95,
            ttl=10
        )
    
    # ==================== Learning ====================
    
    def training_example(
        self,
        domain: str,
        instruction: str,
        output: str,
        quality: float = 0.5
    ) -> Observation:
        """Create a training example observation."""
        return self._create_base(
            ObservationType.TRAINING_EXAMPLE,
            {
                "domain": domain,
                "instruction": instruction,
                "output": output,
                "quality": quality
            },
            confidence=quality,
            ttl=86400  # Training data lasts 24 hours
        )
    
    def knowledge_gap(
        self,
        domain: str,
        query: str,
        attempted_response: str,
        failure_reason: str
    ) -> Observation:
        """Create a knowledge gap observation."""
        return self._create_base(
            ObservationType.KNOWLEDGE_GAP,
            {
                "domain": domain,
                "query": query,
                "attempted_response": attempted_response,
                "failure_reason": failure_reason
            },
            confidence=0.8,
            ttl=86400
        )


# ============================================================================
# OBSERVATION VALIDATOR
# ============================================================================

class ObservationValidator:
    """Validates observations before they are published."""
    
    # Physical limits for validation
    MAX_SPEED_MPS = 500  # ~1800 km/h (faster than commercial aircraft)
    MAX_ACCELERATION_MPS2 = 150  # ~15g (fighter jet territory)
    MAX_TEMPERATURE_C = 200
    MIN_TEMPERATURE_C = -100
    
    def validate(self, observation: Observation) -> Tuple[bool, Optional[str]]:
        """
        Validate an observation against physical and logical constraints.
        
        Returns (is_valid, error_message)
        """
        # Check if expired
        if observation.is_expired():
            return False, "Observation has expired (TTL exceeded)"
        
        # Type-specific validation
        obs_type = observation.observation_type
        data = observation.data
        
        if obs_type == ObservationType.VELOCITY:
            return self._validate_velocity(data)
        elif obs_type == ObservationType.ACCELERATION:
            return self._validate_acceleration(data)
        elif obs_type == ObservationType.POSITION:
            return self._validate_position(data)
        elif obs_type == ObservationType.TEMPERATURE:
            return self._validate_temperature(data)
        
        # Default: valid
        return True, None
    
    def _validate_velocity(self, data: Dict) -> Tuple[bool, Optional[str]]:
        """Validate velocity observation."""
        if "speed" in data:
            if data["speed"] > self.MAX_SPEED_MPS:
                return False, f"Speed {data['speed']} m/s exceeds physical limit"
            if data["speed"] < 0:
                return False, "Speed cannot be negative"
        
        if "delta" in data and "duration_seconds" in data:
            # Check if acceleration implied by delta is physically possible
            delta = abs(data["delta"])
            duration = data["duration_seconds"]
            if duration > 0:
                implied_accel = delta / duration
                if implied_accel > self.MAX_ACCELERATION_MPS2:
                    return False, f"Implied acceleration {implied_accel} m/s² exceeds physical limit"
        
        return True, None
    
    def _validate_acceleration(self, data: Dict) -> Tuple[bool, Optional[str]]:
        """Validate acceleration observation."""
        for axis in ["ax", "ay", "az"]:
            if axis in data:
                if abs(data[axis]) > self.MAX_ACCELERATION_MPS2:
                    return False, f"Acceleration {axis}={data[axis]} exceeds physical limit"
        return True, None
    
    def _validate_position(self, data: Dict) -> Tuple[bool, Optional[str]]:
        """Validate position observation."""
        if "latitude" in data:
            if not -90 <= data["latitude"] <= 90:
                return False, f"Invalid latitude: {data['latitude']}"
        if "longitude" in data:
            if not -180 <= data["longitude"] <= 180:
                return False, f"Invalid longitude: {data['longitude']}"
        return True, None
    
    def _validate_temperature(self, data: Dict) -> Tuple[bool, Optional[str]]:
        """Validate temperature observation."""
        if "value" in data:
            if not self.MIN_TEMPERATURE_C <= data["value"] <= self.MAX_TEMPERATURE_C:
                return False, f"Temperature {data['value']}°C outside valid range"
        return True, None


# ============================================================================
# OBSERVATION AGGREGATOR
# ============================================================================

class ObservationAggregator:
    """Aggregates observations from multiple sources."""
    
    def __init__(self):
        self.observations: Dict[str, List[Observation]] = {}
        self.validator = ObservationValidator()
    
    def add(self, observation: Observation) -> Tuple[bool, Optional[str]]:
        """Add an observation after validation."""
        is_valid, error = self.validator.validate(observation)
        if not is_valid:
            return False, error
        
        obs_type = observation.observation_type.value
        if obs_type not in self.observations:
            self.observations[obs_type] = []
        
        self.observations[obs_type].append(observation)
        return True, None
    
    def get_consensus(self, obs_type: ObservationType, field: str) -> Optional[float]:
        """
        Compute consensus value for a field across observations.
        
        This is the "peer consensus" used for trust scoring.
        """
        obs_list = self.observations.get(obs_type.value, [])
        if not obs_list:
            return None
        
        # Filter expired observations
        valid_obs = [o for o in obs_list if not o.is_expired()]
        if not valid_obs:
            return None
        
        # Extract field values weighted by confidence
        values = []
        weights = []
        for obs in valid_obs:
            if field in obs.data:
                values.append(obs.data[field])
                weights.append(obs.confidence)
        
        if not values:
            return None
        
        # Weighted average
        total_weight = sum(weights)
        if total_weight == 0:
            return sum(values) / len(values)
        
        return sum(v * w for v, w in zip(values, weights)) / total_weight
    
    def cleanup_expired(self) -> int:
        """Remove expired observations. Returns count removed."""
        removed = 0
        for obs_type in self.observations:
            before = len(self.observations[obs_type])
            self.observations[obs_type] = [
                o for o in self.observations[obs_type] if not o.is_expired()
            ]
            removed += before - len(self.observations[obs_type])
        return removed


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    # Create factory for this device
    factory = ObservationFactory(device_id="drone-alpha-7")
    
    # Create some observations
    pos = factory.position(37.7749, -122.4194, altitude=100.0, confidence=0.85)
    vel = factory.velocity_delta(from_speed=12.5, to_speed=3.2, duration_seconds=2.0)
    obj = factory.object_detected("person", (100, 200, 50, 120), confidence=0.92)
    
    # Validate
    validator = ObservationValidator()
    
    for obs in [pos, vel, obj]:
        is_valid, error = validator.validate(obs)
        print(f"{obs.observation_type.value}: valid={is_valid}, error={error}")
        print(f"  Data: {obs.data}")
        print(f"  Confidence: {obs.confidence} ({obs.confidence_level.value})")
        print()
    
    # Aggregate
    aggregator = ObservationAggregator()
    aggregator.add(pos)
    aggregator.add(vel)
    
    # Get consensus (would need multiple observations in practice)
    print("Observations added to aggregator")
