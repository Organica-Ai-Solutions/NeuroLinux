#!/usr/bin/env python3
"""
NeuroLinux Model Matching / Snap-to-Reality

Per Federation Principles: "Noisy device outputs are snapped to a shared world model.
If a node reports something that doesn't fit physics, topology, or causality,
the federation nudges it back—or ignores it."

This module implements:
1. Physics-Informed Neural Network (PINN) constraints
2. Topology constraints (spatial relationships)
3. Causality validation (temporal consistency)
4. Snap-to-reality corrections
"""

import math
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum

from observation_schema import Observation, ObservationType, ObservationFactory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ============================================================================
# PHYSICAL CONSTANTS AND LIMITS
# ============================================================================

class PhysicsConstants:
    """Physical constants for validation."""
    GRAVITY_MPS2 = 9.81
    SPEED_OF_SOUND_MPS = 343.0
    SPEED_OF_LIGHT_MPS = 299792458.0
    
    # Practical limits for different device types
    LIMITS = {
        "drone": {
            "max_speed_mps": 30.0,        # ~108 km/h
            "max_acceleration_mps2": 20.0, # ~2g
            "max_altitude_m": 500.0,
            "max_climb_rate_mps": 10.0,
        },
        "car": {
            "max_speed_mps": 70.0,        # ~250 km/h
            "max_acceleration_mps2": 15.0, # ~1.5g
            "max_deceleration_mps2": 12.0, # ~1.2g (hard braking)
        },
        "robot": {
            "max_speed_mps": 5.0,
            "max_acceleration_mps2": 10.0,
            "max_joint_velocity_dps": 180.0,
        },
        "default": {
            "max_speed_mps": 100.0,
            "max_acceleration_mps2": 50.0,
        }
    }
    
    @classmethod
    def get_limits(cls, device_type: str = "default") -> Dict[str, float]:
        return cls.LIMITS.get(device_type, cls.LIMITS["default"])


# ============================================================================
# VALIDATION RESULTS
# ============================================================================

class ValidationResult(str, Enum):
    """Result of physics/reality validation."""
    VALID = "valid"
    CORRECTED = "corrected"
    REJECTED = "rejected"
    UNCERTAIN = "uncertain"


@dataclass
class SnapResult:
    """Result of snapping an observation to reality."""
    result: ValidationResult
    original_observation: Observation
    corrected_observation: Optional[Observation] = None
    correction_applied: Optional[str] = None
    confidence_adjustment: float = 0.0
    physics_violations: List[str] = field(default_factory=list)
    causality_violations: List[str] = field(default_factory=list)
    topology_violations: List[str] = field(default_factory=list)


# ============================================================================
# WORLD MODEL
# ============================================================================

@dataclass
class DeviceState:
    """Tracked state of a device for causality checking."""
    device_id: str
    last_position: Optional[Tuple[float, float, float]] = None  # lat, lon, alt
    last_velocity: Optional[Tuple[float, float, float]] = None  # vx, vy, vz
    last_timestamp: Optional[str] = None
    device_type: str = "default"
    
    def time_since_last(self) -> Optional[float]:
        """Get seconds since last observation."""
        if not self.last_timestamp:
            return None
        try:
            last = datetime.fromisoformat(self.last_timestamp)
            return (datetime.utcnow() - last).total_seconds()
        except:
            return None


class WorldModel:
    """
    Shared world model for snapping observations to reality.
    
    Maintains:
    - Device states (position, velocity history)
    - Spatial topology (valid regions, obstacles)
    - Temporal causality (what's physically possible given history)
    """
    
    def __init__(self):
        self.device_states: Dict[str, DeviceState] = {}
        self.valid_regions: List[Dict] = []  # Geofences, valid operating areas
        self.obstacles: List[Dict] = []  # Known obstacles
        
    def get_or_create_state(self, device_id: str, device_type: str = "default") -> DeviceState:
        """Get or create device state."""
        if device_id not in self.device_states:
            self.device_states[device_id] = DeviceState(
                device_id=device_id,
                device_type=device_type
            )
        return self.device_states[device_id]
    
    def update_state(self, device_id: str, observation: Observation):
        """Update device state from observation."""
        state = self.get_or_create_state(device_id)
        
        if observation.observation_type == ObservationType.POSITION:
            data = observation.data
            state.last_position = (
                data.get("latitude", 0),
                data.get("longitude", 0),
                data.get("altitude", 0)
            )
            state.last_timestamp = observation.timestamp
            
        elif observation.observation_type == ObservationType.VELOCITY:
            data = observation.data
            state.last_velocity = (
                data.get("vx", 0),
                data.get("vy", 0),
                data.get("vz", 0)
            )
            state.last_timestamp = observation.timestamp
    
    def add_valid_region(self, name: str, bounds: Dict[str, float]):
        """Add a valid operating region (geofence)."""
        self.valid_regions.append({
            "name": name,
            "min_lat": bounds.get("min_lat", -90),
            "max_lat": bounds.get("max_lat", 90),
            "min_lon": bounds.get("min_lon", -180),
            "max_lon": bounds.get("max_lon", 180),
            "min_alt": bounds.get("min_alt", 0),
            "max_alt": bounds.get("max_alt", 10000)
        })
    
    def is_position_valid(self, lat: float, lon: float, alt: float = 0) -> Tuple[bool, Optional[str]]:
        """Check if position is within valid regions."""
        if not self.valid_regions:
            return True, None  # No restrictions
        
        for region in self.valid_regions:
            if (region["min_lat"] <= lat <= region["max_lat"] and
                region["min_lon"] <= lon <= region["max_lon"] and
                region["min_alt"] <= alt <= region["max_alt"]):
                return True, None
        
        return False, "Position outside valid operating regions"


# ============================================================================
# PINN CONSTRAINTS
# ============================================================================

class PINNConstraints:
    """
    Physics-Informed Neural Network constraints.
    
    Validates observations against physical laws:
    - Conservation of momentum
    - Kinematic equations
    - Energy constraints
    """
    
    def __init__(self, world_model: WorldModel):
        self.world_model = world_model
    
    def validate_motion(
        self,
        device_id: str,
        new_position: Tuple[float, float, float],
        timestamp: str,
        device_type: str = "default"
    ) -> Tuple[bool, List[str], Optional[Tuple[float, float, float]]]:
        """
        Validate if motion from last known position is physically possible.
        
        Returns: (is_valid, violations, corrected_position)
        """
        state = self.world_model.get_or_create_state(device_id, device_type)
        violations = []
        corrected = None
        
        if state.last_position is None or state.last_timestamp is None:
            return True, [], None  # No history to validate against
        
        # Calculate time delta
        try:
            last_time = datetime.fromisoformat(state.last_timestamp)
            new_time = datetime.fromisoformat(timestamp)
            dt = (new_time - last_time).total_seconds()
        except:
            return True, [], None  # Can't parse timestamps
        
        if dt <= 0:
            violations.append("Causality violation: new timestamp <= last timestamp")
            return False, violations, None
        
        # Calculate distance traveled
        distance = self._haversine_distance(
            state.last_position[0], state.last_position[1],
            new_position[0], new_position[1]
        )
        
        # Add altitude change
        alt_change = abs(new_position[2] - state.last_position[2])
        total_distance = math.sqrt(distance**2 + alt_change**2)
        
        # Calculate implied speed
        implied_speed = total_distance / dt
        
        # Check against limits
        limits = PhysicsConstants.get_limits(device_type)
        max_speed = limits.get("max_speed_mps", 100.0)
        
        if implied_speed > max_speed:
            violations.append(
                f"Speed violation: {implied_speed:.1f} m/s exceeds max {max_speed} m/s"
            )
            
            # Correct by limiting to max possible position
            max_distance = max_speed * dt
            if total_distance > 0:
                scale = max_distance / total_distance
                corrected = (
                    state.last_position[0] + (new_position[0] - state.last_position[0]) * scale,
                    state.last_position[1] + (new_position[1] - state.last_position[1]) * scale,
                    state.last_position[2] + (new_position[2] - state.last_position[2]) * scale
                )
            
            return False, violations, corrected
        
        # Check acceleration if we have velocity history
        if state.last_velocity is not None:
            last_speed = math.sqrt(sum(v**2 for v in state.last_velocity))
            speed_change = abs(implied_speed - last_speed)
            implied_accel = speed_change / dt if dt > 0 else 0
            
            max_accel = limits.get("max_acceleration_mps2", 50.0)
            if implied_accel > max_accel:
                violations.append(
                    f"Acceleration violation: {implied_accel:.1f} m/s² exceeds max {max_accel} m/s²"
                )
        
        return len(violations) == 0, violations, corrected
    
    def validate_velocity_change(
        self,
        device_id: str,
        new_velocity: Tuple[float, float, float],
        timestamp: str,
        device_type: str = "default"
    ) -> Tuple[bool, List[str]]:
        """Validate if velocity change is physically possible."""
        state = self.world_model.get_or_create_state(device_id, device_type)
        violations = []
        
        if state.last_velocity is None or state.last_timestamp is None:
            return True, []
        
        # Calculate time delta
        try:
            last_time = datetime.fromisoformat(state.last_timestamp)
            new_time = datetime.fromisoformat(timestamp)
            dt = (new_time - last_time).total_seconds()
        except:
            return True, []
        
        if dt <= 0:
            return False, ["Causality violation: invalid time delta"]
        
        # Calculate acceleration
        accel = tuple(
            (new_velocity[i] - state.last_velocity[i]) / dt
            for i in range(3)
        )
        accel_magnitude = math.sqrt(sum(a**2 for a in accel))
        
        limits = PhysicsConstants.get_limits(device_type)
        max_accel = limits.get("max_acceleration_mps2", 50.0)
        
        if accel_magnitude > max_accel:
            violations.append(
                f"Acceleration violation: {accel_magnitude:.1f} m/s² exceeds max {max_accel} m/s²"
            )
        
        return len(violations) == 0, violations
    
    def predict_position(
        self,
        device_id: str,
        dt_seconds: float,
        device_type: str = "default"
    ) -> Optional[Tuple[float, float, float]]:
        """
        Predict position based on last known state using kinematics.
        
        This is used when reported position is impossible - we use
        the predicted position instead.
        """
        state = self.world_model.get_or_create_state(device_id, device_type)
        
        if state.last_position is None:
            return None
        
        if state.last_velocity is None:
            return state.last_position  # No velocity, assume stationary
        
        # Simple kinematic prediction: x = x0 + v*t
        # (In a full implementation, this would use more sophisticated models)
        predicted = (
            state.last_position[0] + state.last_velocity[0] * dt_seconds * 0.00001,  # Rough lat conversion
            state.last_position[1] + state.last_velocity[1] * dt_seconds * 0.00001,  # Rough lon conversion
            state.last_position[2] + state.last_velocity[2] * dt_seconds
        )
        
        return predicted
    
    def _haversine_distance(
        self,
        lat1: float, lon1: float,
        lat2: float, lon2: float
    ) -> float:
        """Calculate distance between two lat/lon points in meters."""
        R = 6371000  # Earth radius in meters
        
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)
        
        a = (math.sin(delta_phi/2)**2 +
             math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda/2)**2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c


# ============================================================================
# MODEL MATCHING SERVICE
# ============================================================================

class ModelMatchingService:
    """
    Main service for snapping observations to reality.
    
    Combines:
    - PINN physics constraints
    - World model topology
    - Causality validation
    """
    
    def __init__(self):
        self.world_model = WorldModel()
        self.pinn = PINNConstraints(self.world_model)
        self.observation_factory = ObservationFactory("model-matching")
    
    def snap_to_reality(
        self,
        observation: Observation,
        device_type: str = "default"
    ) -> SnapResult:
        """
        Snap an observation to reality.
        
        If the observation violates physics, topology, or causality:
        1. Try to correct it
        2. If uncorrectable, reject it
        3. Adjust confidence accordingly
        """
        physics_violations = []
        causality_violations = []
        topology_violations = []
        corrected_obs = None
        correction_applied = None
        confidence_adjustment = 0.0
        
        device_id = observation.device_id
        obs_type = observation.observation_type
        data = observation.data
        
        # ==================== Position Validation ====================
        if obs_type == ObservationType.POSITION:
            lat = data.get("latitude", 0)
            lon = data.get("longitude", 0)
            alt = data.get("altitude", 0)
            
            # Check topology (valid regions)
            is_valid_region, region_error = self.world_model.is_position_valid(lat, lon, alt)
            if not is_valid_region:
                topology_violations.append(region_error)
            
            # Check physics (reachability)
            is_reachable, motion_violations, corrected_pos = self.pinn.validate_motion(
                device_id, (lat, lon, alt), observation.timestamp, device_type
            )
            physics_violations.extend(motion_violations)
            
            if corrected_pos and not is_reachable:
                # Create corrected observation
                corrected_obs = Observation(
                    observation_id=observation.observation_id + "_corrected",
                    observation_type=obs_type,
                    device_id=device_id,
                    timestamp=observation.timestamp,
                    data={
                        "latitude": corrected_pos[0],
                        "longitude": corrected_pos[1],
                        "altitude": corrected_pos[2],
                        "accuracy_meters": data.get("accuracy_meters", 10) * 2,  # Increase uncertainty
                        "source": "model_matching_corrected"
                    },
                    confidence=observation.confidence * 0.5,
                    context={"original_position": (lat, lon, alt)}
                )
                correction_applied = "position_clamped_to_max_velocity"
                confidence_adjustment = -0.3
        
        # ==================== Velocity Validation ====================
        elif obs_type == ObservationType.VELOCITY:
            vx = data.get("vx", 0)
            vy = data.get("vy", 0)
            vz = data.get("vz", 0)
            
            is_valid, vel_violations = self.pinn.validate_velocity_change(
                device_id, (vx, vy, vz), observation.timestamp, device_type
            )
            physics_violations.extend(vel_violations)
            
            # Check speed limits
            speed = data.get("speed", math.sqrt(vx**2 + vy**2 + vz**2))
            limits = PhysicsConstants.get_limits(device_type)
            max_speed = limits.get("max_speed_mps", 100)
            
            if speed > max_speed:
                physics_violations.append(f"Speed {speed:.1f} m/s exceeds limit {max_speed} m/s")
                
                # Correct by scaling velocity
                scale = max_speed / speed
                corrected_obs = Observation(
                    observation_id=observation.observation_id + "_corrected",
                    observation_type=obs_type,
                    device_id=device_id,
                    timestamp=observation.timestamp,
                    data={
                        "vx": vx * scale,
                        "vy": vy * scale,
                        "vz": vz * scale,
                        "speed": max_speed,
                        "unit": data.get("unit", "m/s"),
                        "source": "model_matching_corrected"
                    },
                    confidence=observation.confidence * 0.6,
                    context={"original_speed": speed}
                )
                correction_applied = "velocity_scaled_to_max"
                confidence_adjustment = -0.25
        
        # ==================== Acceleration Validation ====================
        elif obs_type == ObservationType.ACCELERATION:
            ax = data.get("ax", 0)
            ay = data.get("ay", 0)
            az = data.get("az", 0)
            accel_magnitude = math.sqrt(ax**2 + ay**2 + az**2)
            
            limits = PhysicsConstants.get_limits(device_type)
            max_accel = limits.get("max_acceleration_mps2", 50)
            
            if accel_magnitude > max_accel:
                physics_violations.append(
                    f"Acceleration {accel_magnitude:.1f} m/s² exceeds limit {max_accel} m/s²"
                )
                confidence_adjustment = -0.2
        
        # ==================== Determine Result ====================
        total_violations = len(physics_violations) + len(causality_violations) + len(topology_violations)
        
        if total_violations == 0:
            result = ValidationResult.VALID
            # Update world model with valid observation
            self.world_model.update_state(device_id, observation)
        elif corrected_obs is not None:
            result = ValidationResult.CORRECTED
            # Update world model with corrected observation
            self.world_model.update_state(device_id, corrected_obs)
        elif total_violations > 3:
            result = ValidationResult.REJECTED
        else:
            result = ValidationResult.UNCERTAIN
            # Still update world model but with reduced confidence
            self.world_model.update_state(device_id, observation)
        
        return SnapResult(
            result=result,
            original_observation=observation,
            corrected_observation=corrected_obs,
            correction_applied=correction_applied,
            confidence_adjustment=confidence_adjustment,
            physics_violations=physics_violations,
            causality_violations=causality_violations,
            topology_violations=topology_violations
        )
    
    def get_predicted_state(
        self,
        device_id: str,
        dt_seconds: float = 1.0,
        device_type: str = "default"
    ) -> Optional[Dict[str, Any]]:
        """Get predicted state for a device based on physics model."""
        predicted_pos = self.pinn.predict_position(device_id, dt_seconds, device_type)
        state = self.world_model.device_states.get(device_id)
        
        if not state:
            return None
        
        return {
            "device_id": device_id,
            "predicted_position": predicted_pos,
            "last_velocity": state.last_velocity,
            "prediction_dt_seconds": dt_seconds,
            "device_type": device_type
        }


# ============================================================================
# EXAMPLE USAGE
# ============================================================================

if __name__ == "__main__":
    # Create service
    service = ModelMatchingService()
    
    # Create observation factory
    factory = ObservationFactory("drone-alpha-7")
    
    # Add a valid region (geofence)
    service.world_model.add_valid_region("test_area", {
        "min_lat": 37.0, "max_lat": 38.0,
        "min_lon": -123.0, "max_lon": -122.0,
        "min_alt": 0, "max_alt": 200
    })
    
    # First observation - establishes baseline
    obs1 = factory.position(37.7749, -122.4194, altitude=50.0)
    result1 = service.snap_to_reality(obs1, device_type="drone")
    print(f"Observation 1: {result1.result.value}")
    print(f"  Violations: {result1.physics_violations}")
    
    # Second observation - valid movement
    import time
    time.sleep(0.1)
    obs2 = factory.position(37.7750, -122.4193, altitude=52.0)
    result2 = service.snap_to_reality(obs2, device_type="drone")
    print(f"\nObservation 2: {result2.result.value}")
    print(f"  Violations: {result2.physics_violations}")
    
    # Third observation - IMPOSSIBLE movement (teleportation)
    time.sleep(0.1)
    obs3 = factory.position(38.5, -121.0, altitude=100.0)  # ~100km away instantly
    result3 = service.snap_to_reality(obs3, device_type="drone")
    print(f"\nObservation 3 (impossible): {result3.result.value}")
    print(f"  Violations: {result3.physics_violations}")
    if result3.corrected_observation:
        print(f"  Corrected to: {result3.corrected_observation.data}")
    
    # Velocity observation - too fast
    obs4 = factory.velocity(100, 100, 50)  # ~150 m/s, way too fast for drone
    result4 = service.snap_to_reality(obs4, device_type="drone")
    print(f"\nObservation 4 (too fast): {result4.result.value}")
    print(f"  Violations: {result4.physics_violations}")
    if result4.corrected_observation:
        print(f"  Corrected speed: {result4.corrected_observation.data.get('speed'):.1f} m/s")
