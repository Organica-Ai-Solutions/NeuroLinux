# Predictive Maintenance Documentation

AI-powered vehicle maintenance prediction.

## Overview

The Predictive Maintenance agent analyzes vehicle telemetry to predict maintenance needs before failures occur. It uses statistical analysis and machine learning to estimate component health.

**File:** `deployments/automotive/predictive_maintenance.py`  
**Port:** 8010  

## Features

| Feature | Method | Accuracy |
|---------|--------|----------|
| Oil Life | Driving pattern analysis | ~85% |
| Brake Wear | Deceleration patterns | ~70% |
| Battery Health | Voltage monitoring | ~80% |
| Engine Anomalies | Isolation Forest ML | ~60% |
| DTC Analysis | Pattern matching | ~90% |

## API Endpoints

### Health Check

```http
GET /health
```

### Maintenance Report

```http
GET /report
```

**Response:**

```json
{
  "overall_health": 85.5,
  "components": [
    {
      "name": "Engine Oil",
      "health_percent": 65.0,
      "last_service": "2025-10-15",
      "next_service_estimate": "1500 miles",
      "trend": "stable"
    },
    {
      "name": "Brake Pads",
      "health_percent": 78.0,
      "last_service": null,
      "next_service_estimate": "8000 miles",
      "trend": "degrading"
    },
    {
      "name": "12V Battery",
      "health_percent": 92.0,
      "last_service": null,
      "next_service_estimate": null,
      "trend": "stable"
    }
  ],
  "alerts": [
    {
      "component": "Engine Oil",
      "severity": "warning",
      "message": "Oil change recommended soon",
      "estimated_remaining": "1500 miles",
      "confidence": 0.85
    }
  ],
  "generated_at": "2025-12-08T16:30:00Z"
}
```

### Active Alerts

```http
GET /alerts
```

**Response:**

```json
{
  "alerts": [
    {
      "component": "Engine Oil",
      "severity": "warning",
      "message": "Oil change recommended soon",
      "estimated_remaining": "1500 miles",
      "confidence": 0.85,
      "timestamp": "2025-12-08T16:30:00Z"
    }
  ]
}
```

### Ingest Telemetry

```http
POST /telemetry
Content-Type: application/json
```

**Request:**

```json
{
  "speed": 45.5,
  "rpm": 2500,
  "coolant_temp": 195,
  "throttle": 25,
  "engine_load": 35,
  "battery_voltage": 14.2,
  "dtcs": []
}
```

### Record Service

```http
POST /service/oil
```

**Response:**

```json
{
  "status": "recorded",
  "message": "Oil change recorded"
}
```

## Prediction Algorithms

### Oil Life Estimation

Based on driving conditions:

```python
class OilLifePredictor:
    base_interval_miles = 7500  # Synthetic oil
    
    # Severe conditions reduce interval
    severe_conditions = [
        "High RPM (>4000)",
        "High temp (>220°F)",
        "Short trips (<5 miles)",
        "Dusty conditions",
        "Towing/heavy loads"
    ]
    
    def calculate_remaining(self):
        # Weighted miles (severe counts 2x)
        effective_miles = normal_miles + (severe_miles * 2)
        remaining = base_interval - effective_miles
        return remaining
```

### Brake Wear Prediction

Based on braking patterns:

```python
class BrakeWearPredictor:
    hard_brake_threshold = 0.4  # g-force
    
    # Each hard brake reduces pad life more
    hard_brake_wear = 0.01  # 1% per hard brake
    normal_brake_wear = 0.001  # 0.1% per normal brake
    
    def analyze_braking(self, speed_history):
        for deceleration in decelerations:
            if deceleration > hard_brake_threshold:
                self.hard_brake_count += 1
                self.pad_life -= hard_brake_wear
```

### Battery Health

Based on voltage patterns:

```python
class BatteryHealthMonitor:
    healthy_voltage_range = (12.4, 14.7)
    
    def calculate_health(self):
        avg_voltage = mean(recent_voltages)
        
        if avg_voltage >= 12.6:
            return 100  # Excellent
        elif avg_voltage >= 12.4:
            return 75   # Good
        elif avg_voltage >= 12.2:
            return 50   # Fair
        elif avg_voltage >= 12.0:
            return 25   # Poor
        else:
            return 10   # Replace soon
```

### Engine Anomaly Detection

Using Isolation Forest:

```python
class EngineAnomalyDetector:
    features = ['rpm', 'speed', 'coolant_temp', 'throttle', 'engine_load']
    
    def train(self, telemetry_buffer):
        # Train on normal operation data
        self.model = IsolationForest(contamination=0.05)
        self.model.fit(scaled_data)
    
    def is_anomaly(self, telemetry):
        prediction = self.model.predict([features])
        return prediction == -1  # Anomaly
```

### DTC Pattern Analysis

Common diagnostic trouble codes:

```python
DTC_PATTERNS = {
    'P0300': ('Engine Misfire', 'Check spark plugs, ignition coils'),
    'P0171': ('System Too Lean', 'Check vacuum leaks, MAF sensor'),
    'P0420': ('Catalyst Efficiency', 'Catalytic converter may need replacement'),
    'P0442': ('EVAP Small Leak', 'Check gas cap, EVAP hoses'),
    'P0128': ('Coolant Thermostat', 'Thermostat stuck open'),
}
```

## Data Models

### Component Health

```python
@dataclass
class ComponentHealth:
    name: str
    health_percent: float  # 0-100
    last_service: Optional[str]
    next_service_estimate: Optional[str]
    trend: str  # improving, stable, degrading
```

### Maintenance Alert

```python
@dataclass
class MaintenanceAlert:
    component: str
    severity: str  # info, warning, critical
    message: str
    estimated_remaining: Optional[str]
    confidence: float  # 0-1
    timestamp: str
```

## Integration

### With OBD-II Agent

```python
# OBD-II agent sends telemetry
telemetry = {
    "speed": obd.speed,
    "rpm": obd.rpm,
    "coolant_temp": obd.coolant_temp,
    "dtcs": obd.get_dtcs()
}

await maintenance_agent.process_telemetry(telemetry)
```

### With Redis

```python
# Publish maintenance status
redis.hset('neurolinux:maintenance', mapping={
    'overall_health': report.overall_health,
    'alert_count': len(report.alerts),
    'updated': report.generated_at
})

# Full report as JSON
redis.set('neurolinux:maintenance:report', json.dumps(report))
```

### With Fleet Manager

```python
# Push health to fleet
await fleet_api.post(
    f"/vehicles/{device_id}/health",
    json={
        "overall_health": report.overall_health,
        "oil_life": oil_predictor.get_remaining_life()[0],
        "brake_health": brake_predictor.estimated_pad_life,
        "battery_health": battery_monitor.get_health(),
        "dtcs": dtc_analyzer.active_dtcs
    }
)
```

## Alert Thresholds

| Component | Warning | Critical |
|-----------|---------|----------|
| Oil Life | <20% | <10% |
| Brake Pads | <30% | <15% |
| Battery | <50% | <25% |
| Anomaly Count | >10 | >50 |

## Accuracy Improvement

### More Data = Better Predictions

```python
# Minimum samples for reliable predictions
MIN_SAMPLES = {
    "oil_life": 1000,      # ~1 hour driving
    "brake_wear": 500,     # ~30 min driving
    "battery": 100,        # ~5 min
    "anomaly": 500         # Before training
}
```

### Calibration

```python
# Record actual service to calibrate
@app.post("/service/oil")
async def record_oil_change():
    # Compare prediction vs actual
    predicted = oil_predictor.get_remaining_life()
    actual = oil_predictor.total_miles - oil_predictor.last_oil_change_miles
    
    # Adjust model
    oil_predictor.calibrate(predicted, actual)
    oil_predictor.record_oil_change()
```

## Deployment

### Standalone

```bash
python deployments/automotive/predictive_maintenance.py
```

### With Docker

```yaml
services:
  predictive-maintenance:
    build:
      context: .
      dockerfile: docker/base/Dockerfile.core
    command: python deployments/automotive/predictive_maintenance.py
    ports:
      - "8010:8010"
    environment:
      - REDIS_HOST=redis
    depends_on:
      - redis
```

### Systemd Service

```ini
[Unit]
Description=NIS Car Predictive Maintenance
After=network.target redis.service

[Service]
Type=simple
ExecStart=/usr/bin/python3 /opt/neurolinux/automotive/predictive_maintenance.py
Restart=always

[Install]
WantedBy=multi-user.target
```

## Troubleshooting

### No Predictions

```bash
# Check telemetry is being received
curl http://localhost:8010/status

# Verify OBD-II connection
curl http://localhost:8004/health
```

### Inaccurate Predictions

```bash
# Record actual service events
curl -X POST http://localhost:8010/service/oil

# Check data quality
curl http://localhost:8010/report | jq '.components'
```

### High Alert Count

```bash
# Check for actual issues vs false positives
curl http://localhost:8010/alerts

# Review DTC codes
curl http://localhost:8004/dtcs
```

## Related

- [OBD-II Agent](obd2-agent.md)
- [Fleet Manager](fleet-manager.md)
- [Mobile App](../guides/mobile-app.md)
