# Fleet Manager Documentation

Centralized management for multiple NIS Car deployments.

## Overview

The Fleet Manager provides a central dashboard and API for managing multiple vehicles. It aggregates telemetry, tracks locations, monitors health, and manages alerts across the entire fleet.

**File:** `deployments/automotive/fleet_manager.py`  
**Port:** 8012  

## Features

- Real-time fleet tracking
- Vehicle health monitoring
- Driver behavior analytics
- Geofencing with alerts
- Maintenance scheduling
- Route optimization (planned)

## API Endpoints

### Fleet Summary

```http
GET /summary
```

**Response:**

```json
{
  "total_vehicles": 25,
  "online": 22,
  "offline": 3,
  "moving": 15,
  "idle": 7,
  "average_health": 87.5,
  "active_alerts": 4,
  "vehicles_needing_service": 2
}
```

### List Vehicles

```http
GET /vehicles
```

**Response:**

```json
{
  "vehicles": [
    {
      "vehicle_id": "nis-car-001",
      "name": "Fleet Vehicle 1",
      "status": "moving",
      "location": {
        "lat": 40.7128,
        "lng": -74.0060,
        "heading": 45.0,
        "speed": 35.5
      },
      "health_score": 92.0,
      "driver_id": "driver-123",
      "last_seen": "2025-12-08T16:30:00Z"
    }
  ]
}
```

### Register Vehicle

```http
POST /vehicles
Content-Type: application/json
```

**Request:**

```json
{
  "vehicle_id": "nis-car-002",
  "name": "Fleet Vehicle 2",
  "vin": "1HGBH41JXMN109186"
}
```

### Get Vehicle Details

```http
GET /vehicles/{vehicle_id}
```

### Update Location

```http
POST /vehicles/{vehicle_id}/location
Content-Type: application/json
```

**Request:**

```json
{
  "lat": 40.7128,
  "lng": -74.0060,
  "heading": 45.0,
  "speed": 35.5
}
```

### Update Health

```http
POST /vehicles/{vehicle_id}/health
Content-Type: application/json
```

**Request:**

```json
{
  "overall_health": 85.0,
  "oil_life": 65.0,
  "brake_health": 80.0,
  "battery_health": 95.0,
  "tire_pressure": {
    "fl": 32.0,
    "fr": 32.5,
    "rl": 31.5,
    "rr": 32.0
  },
  "dtcs": ["P0420"],
  "next_service_miles": 2500
}
```

### Alerts

```http
GET /alerts?limit=50&unacknowledged_only=true
```

**Response:**

```json
{
  "alerts": [
    {
      "alert_id": "abc123",
      "vehicle_id": "nis-car-001",
      "alert_type": "geofence_exit",
      "severity": "info",
      "message": "Vehicle exited Downtown Zone",
      "data": {
        "fence_id": "downtown",
        "fence_name": "Downtown Zone"
      },
      "acknowledged": false,
      "timestamp": "2025-12-08T16:30:00Z"
    }
  ]
}
```

### Acknowledge Alert

```http
POST /alerts/{alert_id}/acknowledge
```

### Geofences

```http
GET /geofences
POST /geofences
```

**Create Geofence:**

```json
{
  "fence_id": "warehouse",
  "name": "Main Warehouse",
  "fence_type": "circle",
  "center": {"lat": 40.7128, "lng": -74.0060},
  "radius": 500,
  "alert_on_enter": true,
  "alert_on_exit": true
}
```

### Driver Metrics

```http
GET /drivers
GET /drivers/{driver_id}
```

**Response:**

```json
{
  "driver_id": "driver-123",
  "harsh_braking_count": 5,
  "harsh_acceleration_count": 3,
  "speeding_events": 2,
  "idle_time_minutes": 45,
  "total_miles": 1250.5,
  "fuel_efficiency": 28.5,
  "safety_score": 85.0
}
```

## Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                     Fleet Manager                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                  FastAPI Server                      │   │
│  │                                                      │   │
│  │  /summary  /vehicles  /alerts  /geofences  /drivers │   │
│  └──────────────────────────┬───────────────────────────┘   │
│                             │                               │
│  ┌──────────────────────────▼───────────────────────────┐   │
│  │                  Core Services                        │   │
│  │                                                       │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │  Vehicle    │  │  Geofence   │  │   Driver    │  │   │
│  │  │  Tracker    │  │  Manager    │  │  Analytics  │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  │                                                       │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │   Alert     │  │   Health    │  │  Location   │  │   │
│  │  │  Manager    │  │  Monitor    │  │  History    │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  └───────────────────────────────────────────────────────┘   │
│                             │                               │
│  ┌──────────────────────────▼───────────────────────────┐   │
│  │                    Data Layer                         │   │
│  │                                                       │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │   Redis     │  │  PostgreSQL │  │  InfluxDB   │  │   │
│  │  │  (Real-time)│  │  (History)  │  │  (Metrics)  │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  └───────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘

                              ▲
                              │ LTE/WiFi
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
   ┌────▼────┐          ┌────▼────┐          ┌────▼────┐
   │Vehicle 1│          │Vehicle 2│          │Vehicle N│
   │(NIS Car)│          │(NIS Car)│          │(NIS Car)│
   └─────────┘          └─────────┘          └─────────┘
```

## Data Models

### Vehicle

```python
@dataclass
class Vehicle:
    vehicle_id: str
    name: str
    vin: Optional[str]
    status: VehicleStatus  # online, offline, moving, idle
    location: Optional[VehicleLocation]
    health: Optional[VehicleHealth]
    driver_id: Optional[str]
    last_seen: str
```

### Geofence

```python
@dataclass
class Geofence:
    fence_id: str
    name: str
    fence_type: str  # circle, polygon
    center: Optional[Dict]  # {lat, lng}
    radius: Optional[float]  # meters
    polygon: Optional[List[Dict]]
    alert_on_enter: bool
    alert_on_exit: bool
```

### Driver Metrics

```python
@dataclass
class DriverMetrics:
    driver_id: str
    harsh_braking_count: int
    harsh_acceleration_count: int
    speeding_events: int
    idle_time_minutes: int
    total_miles: float
    fuel_efficiency: float
    safety_score: float  # 0-100
```

## Alert Types

| Type | Severity | Trigger |
|------|----------|---------|
| `geofence_enter` | info | Vehicle enters geofence |
| `geofence_exit` | info | Vehicle exits geofence |
| `health` | warning | Health score < 50% |
| `dtc` | warning | Active diagnostic codes |
| `driver_behavior` | warning | Safety score < 70 |
| `maintenance` | warning | Service due < 500 miles |
| `offline` | warning | No data for 5+ minutes |

## Integration

### Vehicle Side (LTE Agent)

```python
# Push location updates
await api.post(
    f"{FLEET_URL}/vehicles/{device_id}/location",
    json={"lat": lat, "lng": lng, "heading": heading, "speed": speed}
)

# Push health updates
await api.post(
    f"{FLEET_URL}/vehicles/{device_id}/health",
    json=health_data
)
```

### Dashboard Integration

```javascript
// WebSocket for real-time updates
const ws = new WebSocket('wss://fleet.neurolinux.io/ws');

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === 'location_update') {
    updateVehicleMarker(data.vehicle_id, data.location);
  } else if (data.type === 'alert') {
    showAlert(data.alert);
  }
};
```

## Deployment

### Docker

```bash
docker run -d \
  --name fleet-manager \
  -p 8012:8012 \
  -e REDIS_URL=redis://redis:6379 \
  neurolinux/fleet-manager:latest
```

### Docker Compose

```yaml
services:
  fleet-manager:
    image: neurolinux/fleet-manager:latest
    ports:
      - "8012:8012"
    environment:
      - REDIS_URL=redis://redis:6379
      - DATABASE_URL=postgresql://user:pass@db:5432/fleet
    depends_on:
      - redis
      - db
```

## Scaling

### Horizontal Scaling

```yaml
services:
  fleet-manager:
    deploy:
      replicas: 3
    environment:
      - REDIS_URL=redis://redis-cluster:6379
```

### Load Balancing

```nginx
upstream fleet_api {
    server fleet-manager-1:8012;
    server fleet-manager-2:8012;
    server fleet-manager-3:8012;
}

server {
    location /api/fleet {
        proxy_pass http://fleet_api;
    }
}
```

## Security

- JWT authentication for API access
- Vehicle certificates for registration
- Rate limiting per vehicle
- Geofence access controls

## Related

- [LTE Agent](lte-agent.md)
- [Predictive Maintenance](predictive-maintenance.md)
- [Mobile App](../guides/mobile-app.md)
