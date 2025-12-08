#!/usr/bin/env python3
"""
NeuroLinux Predictive Maintenance Engine
Analyzes vehicle telemetry to predict maintenance needs.

Features:
- Oil life estimation based on driving patterns
- Brake wear prediction from deceleration patterns
- Battery health monitoring
- Tire wear estimation
- Engine anomaly detection
- DTC pattern analysis
"""

import os
import json
import time
import logging
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from collections import deque
import math

import numpy as np

# Optional ML libraries
try:
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

try:
    import redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('predictive_maintenance')

@dataclass
class MaintenanceAlert:
    component: str
    severity: str  # info, warning, critical
    message: str
    estimated_remaining: Optional[str]  # e.g., "500 miles", "2 weeks"
    confidence: float  # 0-1
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

@dataclass
class ComponentHealth:
    name: str
    health_percent: float  # 0-100
    last_service: Optional[str]
    next_service_estimate: Optional[str]
    trend: str  # improving, stable, degrading

@dataclass
class VehicleHealthReport:
    overall_health: float  # 0-100
    components: List[ComponentHealth]
    alerts: List[MaintenanceAlert]
    generated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

class TelemetryBuffer:
    """Rolling buffer for telemetry data analysis."""
    
    def __init__(self, max_size: int = 10000):
        self.data: deque = deque(maxlen=max_size)
        self.stats: Dict[str, Dict] = {}
    
    def add(self, telemetry: Dict[str, Any]):
        telemetry['_timestamp'] = time.time()
        self.data.append(telemetry)
        self._update_stats(telemetry)
    
    def _update_stats(self, t: Dict[str, Any]):
        """Update running statistics."""
        for key in ['rpm', 'speed', 'coolant_temp', 'throttle', 'engine_load']:
            if key in t and t[key] is not None:
                if key not in self.stats:
                    self.stats[key] = {'sum': 0, 'count': 0, 'min': float('inf'), 'max': float('-inf')}
                
                val = float(t[key])
                self.stats[key]['sum'] += val
                self.stats[key]['count'] += 1
                self.stats[key]['min'] = min(self.stats[key]['min'], val)
                self.stats[key]['max'] = max(self.stats[key]['max'], val)
    
    def get_recent(self, seconds: int = 300) -> List[Dict]:
        """Get data from last N seconds."""
        cutoff = time.time() - seconds
        return [d for d in self.data if d.get('_timestamp', 0) > cutoff]
    
    def get_average(self, key: str) -> Optional[float]:
        if key in self.stats and self.stats[key]['count'] > 0:
            return self.stats[key]['sum'] / self.stats[key]['count']
        return None

class OilLifePredictor:
    """Predict oil life based on driving conditions."""
    
    def __init__(self):
        self.base_interval_miles = 7500  # Synthetic oil
        self.severe_multiplier = 0.5  # Severe conditions halve interval
        
        # Driving condition weights
        self.high_rpm_threshold = 4000
        self.high_temp_threshold = 220  # °F
        self.short_trip_threshold = 5  # miles
        
        # Accumulated factors
        self.severe_miles = 0
        self.normal_miles = 0
        self.total_miles = 0
        self.last_oil_change_miles = 0
    
    def update(self, telemetry: Dict[str, Any], distance_delta: float):
        """Update with new telemetry."""
        self.total_miles += distance_delta
        
        # Check for severe conditions
        is_severe = False
        
        rpm = telemetry.get('rpm', 0)
        if rpm and rpm > self.high_rpm_threshold:
            is_severe = True
        
        temp = telemetry.get('coolant_temp', 0)
        if temp and temp > self.high_temp_threshold:
            is_severe = True
        
        # Short trips are hard on oil
        # (would need trip tracking to implement properly)
        
        if is_severe:
            self.severe_miles += distance_delta
        else:
            self.normal_miles += distance_delta
    
    def get_remaining_life(self) -> Tuple[float, float]:
        """Get remaining oil life (percent, miles)."""
        miles_since_change = self.total_miles - self.last_oil_change_miles
        
        # Weighted miles (severe counts double)
        effective_miles = self.normal_miles + (self.severe_miles * 2)
        
        # Calculate remaining
        remaining_miles = max(0, self.base_interval_miles - effective_miles)
        remaining_percent = (remaining_miles / self.base_interval_miles) * 100
        
        return remaining_percent, remaining_miles
    
    def record_oil_change(self):
        """Record an oil change."""
        self.last_oil_change_miles = self.total_miles
        self.severe_miles = 0
        self.normal_miles = 0

class BrakeWearPredictor:
    """Predict brake wear from deceleration patterns."""
    
    def __init__(self):
        self.hard_brake_threshold = 0.4  # g-force
        self.hard_brake_count = 0
        self.total_brake_events = 0
        self.estimated_pad_life = 100.0  # percent
        
        # Each hard brake reduces life more
        self.hard_brake_wear = 0.01  # 1% per hard brake
        self.normal_brake_wear = 0.001  # 0.1% per normal brake
    
    def update(self, speed_history: List[float], time_delta: float):
        """Analyze speed history for braking events."""
        if len(speed_history) < 2:
            return
        
        # Calculate deceleration
        for i in range(1, len(speed_history)):
            speed_diff = speed_history[i-1] - speed_history[i]
            if speed_diff > 0:  # Decelerating
                # Convert to g-force (rough approximation)
                decel_g = (speed_diff / 2.237) / (time_delta * 9.81)  # mph to m/s
                
                if decel_g > self.hard_brake_threshold:
                    self.hard_brake_count += 1
                    self.estimated_pad_life -= self.hard_brake_wear
                elif decel_g > 0.1:  # Normal braking
                    self.total_brake_events += 1
                    self.estimated_pad_life -= self.normal_brake_wear
        
        self.estimated_pad_life = max(0, self.estimated_pad_life)
    
    def get_status(self) -> ComponentHealth:
        return ComponentHealth(
            name="Brake Pads",
            health_percent=self.estimated_pad_life,
            last_service=None,
            next_service_estimate=f"{int(self.estimated_pad_life * 300)} miles" if self.estimated_pad_life > 0 else "Now",
            trend="degrading" if self.hard_brake_count > 100 else "stable"
        )

class BatteryHealthMonitor:
    """Monitor 12V battery health."""
    
    def __init__(self):
        self.voltage_history: deque = deque(maxlen=1000)
        self.min_healthy_voltage = 12.4
        self.max_healthy_voltage = 14.7
        self.low_voltage_events = 0
    
    def update(self, voltage: float):
        self.voltage_history.append({
            'voltage': voltage,
            'timestamp': time.time()
        })
        
        if voltage < self.min_healthy_voltage:
            self.low_voltage_events += 1
    
    def get_health(self) -> float:
        """Get battery health percentage."""
        if not self.voltage_history:
            return 100.0
        
        recent = [v['voltage'] for v in list(self.voltage_history)[-100:]]
        avg_voltage = sum(recent) / len(recent)
        
        # Simple health calculation
        if avg_voltage >= 12.6:
            return 100.0
        elif avg_voltage >= 12.4:
            return 75.0
        elif avg_voltage >= 12.2:
            return 50.0
        elif avg_voltage >= 12.0:
            return 25.0
        else:
            return 10.0
    
    def get_status(self) -> ComponentHealth:
        health = self.get_health()
        return ComponentHealth(
            name="12V Battery",
            health_percent=health,
            last_service=None,
            next_service_estimate="Replace soon" if health < 50 else None,
            trend="degrading" if self.low_voltage_events > 10 else "stable"
        )

class EngineAnomalyDetector:
    """Detect engine anomalies using Isolation Forest."""
    
    def __init__(self):
        self.buffer: deque = deque(maxlen=1000)
        self.model: Optional[Any] = None
        self.scaler: Optional[Any] = None
        self.anomaly_count = 0
        self.features = ['rpm', 'speed', 'coolant_temp', 'throttle', 'engine_load']
    
    def update(self, telemetry: Dict[str, Any]):
        """Add telemetry and check for anomalies."""
        # Extract features
        feature_vec = []
        for f in self.features:
            val = telemetry.get(f, 0)
            feature_vec.append(float(val) if val is not None else 0)
        
        self.buffer.append(feature_vec)
        
        # Train model periodically
        if len(self.buffer) >= 500 and len(self.buffer) % 100 == 0:
            self._train()
        
        # Check for anomaly
        if self.model and self.scaler:
            return self._is_anomaly(feature_vec)
        
        return False
    
    def _train(self):
        """Train anomaly detection model."""
        if not SKLEARN_AVAILABLE:
            return
        
        data = np.array(list(self.buffer))
        self.scaler = StandardScaler()
        scaled = self.scaler.fit_transform(data)
        
        self.model = IsolationForest(
            contamination=0.05,  # Expect 5% anomalies
            random_state=42
        )
        self.model.fit(scaled)
        logger.info("Anomaly detection model trained")
    
    def _is_anomaly(self, features: List[float]) -> bool:
        """Check if features represent an anomaly."""
        if not self.model or not self.scaler:
            return False
        
        scaled = self.scaler.transform([features])
        prediction = self.model.predict(scaled)
        
        is_anomaly = prediction[0] == -1
        if is_anomaly:
            self.anomaly_count += 1
        
        return is_anomaly

class DTCAnalyzer:
    """Analyze Diagnostic Trouble Codes for patterns."""
    
    # Common DTC patterns and their implications
    DTC_PATTERNS = {
        'P0300': ('Engine Misfire', 'Check spark plugs, ignition coils, fuel injectors'),
        'P0171': ('System Too Lean', 'Check for vacuum leaks, MAF sensor, fuel pressure'),
        'P0420': ('Catalyst Efficiency', 'Catalytic converter may need replacement'),
        'P0442': ('EVAP Small Leak', 'Check gas cap, EVAP system hoses'),
        'P0128': ('Coolant Thermostat', 'Thermostat stuck open, replace'),
    }
    
    def __init__(self):
        self.dtc_history: List[Dict] = []
        self.active_dtcs: set = set()
    
    def update(self, dtcs: List[str]):
        """Update with current DTCs."""
        new_dtcs = set(dtcs) - self.active_dtcs
        cleared_dtcs = self.active_dtcs - set(dtcs)
        
        for dtc in new_dtcs:
            self.dtc_history.append({
                'code': dtc,
                'event': 'set',
                'timestamp': datetime.utcnow().isoformat()
            })
        
        for dtc in cleared_dtcs:
            self.dtc_history.append({
                'code': dtc,
                'event': 'cleared',
                'timestamp': datetime.utcnow().isoformat()
            })
        
        self.active_dtcs = set(dtcs)
    
    def get_alerts(self) -> List[MaintenanceAlert]:
        """Generate alerts from active DTCs."""
        alerts = []
        
        for dtc in self.active_dtcs:
            prefix = dtc[:4]
            if prefix in self.DTC_PATTERNS:
                name, action = self.DTC_PATTERNS[prefix]
                severity = 'critical' if prefix.startswith('P0') else 'warning'
            else:
                name = f"Code {dtc}"
                action = "Consult service manual"
                severity = 'warning'
            
            alerts.append(MaintenanceAlert(
                component="Engine/Emissions",
                severity=severity,
                message=f"{name}: {action}",
                estimated_remaining=None,
                confidence=0.9
            ))
        
        return alerts

class PredictiveMaintenanceEngine:
    """Main predictive maintenance engine."""
    
    def __init__(self):
        self.telemetry_buffer = TelemetryBuffer()
        self.oil_predictor = OilLifePredictor()
        self.brake_predictor = BrakeWearPredictor()
        self.battery_monitor = BatteryHealthMonitor()
        self.anomaly_detector = EngineAnomalyDetector()
        self.dtc_analyzer = DTCAnalyzer()
        
        self.speed_history: deque = deque(maxlen=100)
        self.last_update = time.time()
        self.total_distance = 0
        
        # Redis connection
        self.redis: Optional[redis.Redis] = None
        if REDIS_AVAILABLE:
            try:
                redis_host = os.environ.get('REDIS_HOST', 'localhost')
                redis_port = int(os.environ.get('REDIS_PORT', 6379))
                self.redis = redis.Redis(host=redis_host, port=redis_port, decode_responses=True)
                self.redis.ping()
            except:
                self.redis = None
    
    def process_telemetry(self, telemetry: Dict[str, Any]):
        """Process incoming telemetry data."""
        now = time.time()
        time_delta = now - self.last_update
        self.last_update = now
        
        # Add to buffer
        self.telemetry_buffer.add(telemetry)
        
        # Calculate distance traveled
        speed = telemetry.get('speed', 0) or 0
        distance_delta = (speed * time_delta) / 3600  # miles
        self.total_distance += distance_delta
        
        # Update predictors
        self.oil_predictor.update(telemetry, distance_delta)
        
        self.speed_history.append(speed)
        if len(self.speed_history) >= 2:
            self.brake_predictor.update(list(self.speed_history), time_delta)
        
        voltage = telemetry.get('battery_voltage')
        if voltage:
            self.battery_monitor.update(voltage)
        
        # Check for anomalies
        is_anomaly = self.anomaly_detector.update(telemetry)
        if is_anomaly:
            logger.warning("Engine anomaly detected!")
        
        # Update DTCs
        dtcs = telemetry.get('dtcs', [])
        if dtcs:
            self.dtc_analyzer.update(dtcs)
        
        # Publish to Redis
        if self.redis:
            self._publish_status()
    
    def _publish_status(self):
        """Publish maintenance status to Redis."""
        report = self.generate_report()
        
        self.redis.hset('neurolinux:maintenance', mapping={
            'overall_health': report.overall_health,
            'alert_count': len(report.alerts),
            'updated': report.generated_at
        })
        
        self.redis.set(
            'neurolinux:maintenance:report',
            json.dumps(asdict(report))
        )
    
    def generate_report(self) -> VehicleHealthReport:
        """Generate comprehensive health report."""
        components = []
        alerts = []
        
        # Oil life
        oil_percent, oil_miles = self.oil_predictor.get_remaining_life()
        components.append(ComponentHealth(
            name="Engine Oil",
            health_percent=oil_percent,
            last_service=None,
            next_service_estimate=f"{int(oil_miles)} miles",
            trend="stable"
        ))
        if oil_percent < 20:
            alerts.append(MaintenanceAlert(
                component="Engine Oil",
                severity="warning" if oil_percent > 10 else "critical",
                message="Oil change recommended soon",
                estimated_remaining=f"{int(oil_miles)} miles",
                confidence=0.85
            ))
        
        # Brakes
        brake_status = self.brake_predictor.get_status()
        components.append(brake_status)
        if brake_status.health_percent < 30:
            alerts.append(MaintenanceAlert(
                component="Brake Pads",
                severity="warning",
                message="Brake inspection recommended",
                estimated_remaining=brake_status.next_service_estimate,
                confidence=0.7
            ))
        
        # Battery
        battery_status = self.battery_monitor.get_status()
        components.append(battery_status)
        if battery_status.health_percent < 50:
            alerts.append(MaintenanceAlert(
                component="12V Battery",
                severity="warning",
                message="Battery showing signs of wear",
                estimated_remaining=None,
                confidence=0.8
            ))
        
        # DTCs
        alerts.extend(self.dtc_analyzer.get_alerts())
        
        # Anomaly alerts
        if self.anomaly_detector.anomaly_count > 10:
            alerts.append(MaintenanceAlert(
                component="Engine",
                severity="warning",
                message="Unusual engine behavior detected - recommend inspection",
                estimated_remaining=None,
                confidence=0.6
            ))
        
        # Calculate overall health
        component_healths = [c.health_percent for c in components]
        overall = sum(component_healths) / len(component_healths) if component_healths else 100
        
        # Reduce for active alerts
        critical_alerts = len([a for a in alerts if a.severity == 'critical'])
        warning_alerts = len([a for a in alerts if a.severity == 'warning'])
        overall -= (critical_alerts * 15 + warning_alerts * 5)
        overall = max(0, min(100, overall))
        
        return VehicleHealthReport(
            overall_health=overall,
            components=components,
            alerts=alerts
        )

# FastAPI endpoints
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="NIS Car Predictive Maintenance", version="0.5.0")
engine = PredictiveMaintenanceEngine()

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "predictive_maintenance"}

@app.get("/report")
async def get_report():
    """Get current maintenance report."""
    report = engine.generate_report()
    return asdict(report)

@app.get("/alerts")
async def get_alerts():
    """Get active maintenance alerts."""
    report = engine.generate_report()
    return {"alerts": [asdict(a) for a in report.alerts]}

@app.post("/telemetry")
async def ingest_telemetry(data: Dict[str, Any]):
    """Ingest telemetry for analysis."""
    engine.process_telemetry(data)
    return {"status": "processed"}

@app.post("/service/oil")
async def record_oil_change():
    """Record an oil change service."""
    engine.oil_predictor.record_oil_change()
    return {"status": "recorded", "message": "Oil change recorded"}

def main():
    import uvicorn
    port = int(os.environ.get('PORT', 8010))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == '__main__':
    main()
