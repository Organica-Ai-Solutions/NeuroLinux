# ADAS Agent Documentation

Advanced Driver Assistance System for NIS Car.

## Overview

The ADAS Agent provides real-time driver assistance features using computer vision and vehicle telemetry. It integrates with the Vision Agent for object detection and OBD-II Agent for vehicle data.

**File:** `deployments/automotive/adas_agent.py`  
**Port:** 8011  

## Features

| Feature | Description | Status |
|---------|-------------|--------|
| Lane Departure Warning (LDW) | Alerts when leaving lane | ✅ Active |
| Forward Collision Warning (FCW) | Warns of imminent collision | ✅ Active |
| Pedestrian Detection | Detects pedestrians/cyclists | ✅ Active |
| Speed Limit Recognition | Reads speed limit signs | 🔄 Planned |
| Drowsiness Detection | Monitors driver alertness | 🔄 Needs driver camera |
| Blind Spot Detection | Monitors blind spots | 🔄 Needs side cameras |

## API Endpoints

### Health Check

```http
GET /health
```

### Status

```http
GET /status
```

**Response:**

```json
{
  "features": {
    "lane_departure_warning": true,
    "forward_collision_warning": true,
    "pedestrian_detection": true,
    "speed_limit_recognition": true,
    "drowsiness_detection": false
  },
  "current_speed": 45.0,
  "alert_count": 3
}
```

### Get Alerts

```http
GET /alerts?count=10
```

**Response:**

```json
{
  "alerts": [
    {
      "alert_type": "lane_departure",
      "level": "warning",
      "message": "Lane departure left",
      "data": {
        "offset": -0.35,
        "direction": "left"
      },
      "timestamp": "2025-12-08T16:30:00Z"
    },
    {
      "alert_type": "forward_collision",
      "level": "critical",
      "message": "BRAKE! Collision imminent",
      "data": {
        "distance": 8.5,
        "ttc": 1.2,
        "vehicle_type": "car"
      },
      "timestamp": "2025-12-08T16:31:00Z"
    }
  ]
}
```

### Update Speed

```http
POST /speed?speed=55.0
```

## Alert Types

### Lane Departure Warning

Triggers when vehicle drifts from lane center.

**Thresholds:**

- Warning: >0.3m from center
- Active above: 30 mph
- Cooldown: 3 seconds

**Data:**

```json
{
  "alert_type": "lane_departure",
  "level": "warning",
  "data": {
    "offset": -0.35,
    "direction": "left"
  }
}
```

### Forward Collision Warning

Calculates time-to-collision (TTC) with vehicles ahead.

**Thresholds:**

- Warning: TTC < 3.0 seconds
- Critical: TTC < 1.5 seconds
- Active above: 10 mph

**Data:**

```json
{
  "alert_type": "forward_collision",
  "level": "critical",
  "data": {
    "distance": 8.5,
    "ttc": 1.2,
    "vehicle_type": "car"
  }
}
```

### Pedestrian Detection

Alerts when pedestrians/cyclists are in the path.

**Detection:**

- Uses YOLO classes: person (0), bicycle (1)
- Triggers when in center 60% of frame
- And close (bottom 30% of frame)

**Data:**

```json
{
  "alert_type": "pedestrian",
  "level": "warning",
  "data": {
    "type": "pedestrian",
    "confidence": 0.87
  }
}
```

## Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                      ADAS Agent                              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────┐    ┌─────────────────────────────┐    │
│  │  Camera Feed    │───►│    Vision Processing        │    │
│  │  (30 fps)       │    │                             │    │
│  └─────────────────┘    │  ┌───────────────────────┐ │    │
│                         │  │ Lane Detection        │ │    │
│  ┌─────────────────┐    │  │ (Canny + Hough)       │ │    │
│  │  OBD-II Data    │───►│  └───────────────────────┘ │    │
│  │  (Speed, etc.)  │    │                             │    │
│  └─────────────────┘    │  ┌───────────────────────┐ │    │
│                         │  │ Object Detection      │ │    │
│                         │  │ (YOLO)                │ │    │
│                         │  └───────────────────────┘ │    │
│                         │                             │    │
│                         │  ┌───────────────────────┐ │    │
│                         │  │ TTC Calculation       │ │    │
│                         │  └───────────────────────┘ │    │
│                         └──────────────┬──────────────┘    │
│                                        │                    │
│                              ┌─────────▼─────────┐          │
│                              │   Alert Manager   │          │
│                              │   (Cooldowns)     │          │
│                              └─────────┬─────────┘          │
│                                        │                    │
│                    ┌───────────────────┼───────────────┐    │
│                    ▼                   ▼               ▼    │
│              ┌──────────┐       ┌──────────┐    ┌──────────┐│
│              │  Audio   │       │  Redis   │    │Dashboard ││
│              │  Alert   │       │  Pub/Sub │    │  WebSocket│
│              └──────────┘       └──────────┘    └──────────┘│
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `YOLO_MODEL_PATH` | `yolov8n.pt` | YOLO model for detection |
| `REDIS_HOST` | `localhost` | Redis for pub/sub |
| `PORT` | `8011` | Server port |

### Thresholds

```python
# Lane Departure
DEPARTURE_THRESHOLD = 0.3  # meters
MIN_SPEED_LDW = 30  # mph

# Forward Collision
WARNING_TTC = 3.0  # seconds
CRITICAL_TTC = 1.5  # seconds
MIN_SPEED_FCW = 10  # mph

# Pedestrian
CONFIDENCE_THRESHOLD = 0.5
```

## Integration

### With OBD-II Agent

```python
# Get speed from OBD-II
speed = redis.hget("neurolinux:obd2", "speed")
adas_agent.set_speed(float(speed))
```

### With Dashboard

```python
# Subscribe to alerts
pubsub = redis.pubsub()
pubsub.subscribe("neurolinux:adas_alerts")

for message in pubsub.listen():
    alert = json.loads(message["data"])
    display_alert(alert)
```

### With Audio System

```python
# Play alert sound
if alert["level"] == "critical":
    play_sound("collision_warning.wav")
elif alert["level"] == "warning":
    play_sound("lane_departure.wav")
```

## Usage

### Start Agent

```bash
# With camera
python deployments/automotive/adas_agent.py

# Environment
export YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt
export REDIS_HOST=localhost
```

### Process Frame

```python
import cv2
from adas_agent import ADASAgent

agent = ADASAgent()
agent.set_speed(45.0)  # From OBD-II

cap = cv2.VideoCapture(0)
while True:
    ret, frame = cap.read()
    alerts = agent.process_frame(frame)
    
    for alert in alerts:
        print(f"[{alert.level}] {alert.message}")
```

## Performance

### Raspberry Pi 5

| Feature | Processing Time | RAM |
|---------|-----------------|-----|
| Lane Detection | ~20ms | ~50MB |
| Object Detection | ~150ms | ~1.2GB |
| Full Pipeline | ~200ms | ~1.5GB |

### Jetson Orin Nano

| Feature | Processing Time | GPU |
|---------|-----------------|-----|
| Lane Detection | ~5ms | ~10MB |
| Object Detection | ~15ms | ~500MB |
| Full Pipeline | ~25ms | ~600MB |

## Limitations

1. **Lane Detection** - Works best on well-marked roads
2. **Distance Estimation** - Approximate (based on bounding box size)
3. **Night Performance** - Reduced accuracy in low light
4. **Weather** - Rain/fog affects detection

## Future Improvements

- [ ] Traffic sign recognition
- [ ] Adaptive cruise control integration
- [ ] Multi-camera blind spot monitoring
- [ ] Driver monitoring (drowsiness)
- [ ] Road condition detection

## Related

- [Vision Agent](vision-agent.md)
- [OBD-II Agent](obd2-agent.md)
- [Camera Agent](camera-agent.md)
