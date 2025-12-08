#!/usr/bin/env python3
"""
NeuroLinux Fleet Management System
Centralized management for multiple NIS Car deployments.

Features:
- Real-time fleet tracking
- Vehicle health monitoring
- Driver behavior analytics
- Route optimization
- Geofencing alerts
- Maintenance scheduling
- Fuel/energy management
- Compliance reporting
"""

import os
import json
import time
import asyncio
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from collections import defaultdict
from enum import Enum

import aiohttp

try:
    import redis.asyncio as aioredis
    REDIS_AVAILABLE = True
except ImportError:
    try:
        import aioredis
        REDIS_AVAILABLE = True
    except ImportError:
        REDIS_AVAILABLE = False

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)
logger = logging.getLogger('fleet_manager')

class VehicleStatus(Enum):
    ONLINE = "online"
    OFFLINE = "offline"
    MOVING = "moving"
    IDLE = "idle"
    MAINTENANCE = "maintenance"
    ALERT = "alert"

@dataclass
class VehicleLocation:
    lat: float
    lng: float
    heading: float
    speed: float
    timestamp: str

@dataclass
class VehicleHealth:
    overall_score: float
    oil_life: float
    brake_health: float
    battery_health: float
    tire_pressure: Dict[str, float]
    active_dtcs: List[str]
    next_service_miles: int

@dataclass
class DriverMetrics:
    driver_id: str
    harsh_braking_count: int
    harsh_acceleration_count: int
    speeding_events: int
    idle_time_minutes: int
    total_miles: float
    fuel_efficiency: float
    safety_score: float

@dataclass
class Vehicle:
    vehicle_id: str
    name: str
    vin: Optional[str]
    status: VehicleStatus
    location: Optional[VehicleLocation]
    health: Optional[VehicleHealth]
    driver_id: Optional[str]
    last_seen: str
    metadata: Dict[str, Any] = field(default_factory=dict)

@dataclass
class Geofence:
    fence_id: str
    name: str
    fence_type: str  # circle, polygon
    center: Optional[Dict[str, float]]  # lat, lng for circle
    radius: Optional[float]  # meters for circle
    polygon: Optional[List[Dict[str, float]]]  # for polygon
    alert_on_enter: bool = True
    alert_on_exit: bool = True

@dataclass
class FleetAlert:
    alert_id: str
    vehicle_id: str
    alert_type: str
    severity: str
    message: str
    data: Dict[str, Any]
    acknowledged: bool = False
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())

class FleetManager:
    """Central fleet management system."""
    
    def __init__(self):
        self.vehicles: Dict[str, Vehicle] = {}
        self.geofences: Dict[str, Geofence] = {}
        self.alerts: List[FleetAlert] = []
        self.driver_metrics: Dict[str, DriverMetrics] = {}
        
        self.redis: Optional[Any] = None
        self.hub_url = os.environ.get('NIS_HUB_URL', 'https://hub.neurolinux.io')
        self.api_key = os.environ.get('NIS_HUB_API_KEY', '')
        
        # Thresholds
        self.offline_threshold = 300  # 5 minutes
        self.speeding_threshold = 10  # mph over limit
        self.harsh_brake_threshold = 0.4  # g-force
        self.idle_alert_threshold = 15  # minutes
    
    async def connect_redis(self):
        """Connect to Redis for real-time data."""
        if REDIS_AVAILABLE:
            try:
                redis_url = os.environ.get('REDIS_URL', 'redis://localhost:6379')
                self.redis = await aioredis.from_url(redis_url)
                logger.info("Connected to Redis")
            except Exception as e:
                logger.error(f"Redis connection failed: {e}")
    
    async def register_vehicle(self, vehicle_id: str, name: str, vin: Optional[str] = None) -> Vehicle:
        """Register a new vehicle in the fleet."""
        vehicle = Vehicle(
            vehicle_id=vehicle_id,
            name=name,
            vin=vin,
            status=VehicleStatus.OFFLINE,
            location=None,
            health=None,
            driver_id=None,
            last_seen=datetime.utcnow().isoformat()
        )
        self.vehicles[vehicle_id] = vehicle
        logger.info(f"Registered vehicle: {vehicle_id} ({name})")
        return vehicle
    
    async def update_vehicle_location(self, vehicle_id: str, lat: float, lng: float, 
                                       heading: float, speed: float):
        """Update vehicle location."""
        if vehicle_id not in self.vehicles:
            return
        
        vehicle = self.vehicles[vehicle_id]
        vehicle.location = VehicleLocation(
            lat=lat,
            lng=lng,
            heading=heading,
            speed=speed,
            timestamp=datetime.utcnow().isoformat()
        )
        vehicle.last_seen = datetime.utcnow().isoformat()
        vehicle.status = VehicleStatus.MOVING if speed > 2 else VehicleStatus.IDLE
        
        # Check geofences
        await self._check_geofences(vehicle)
        
        # Publish to Redis
        if self.redis:
            await self.redis.hset(
                f"fleet:vehicle:{vehicle_id}:location",
                mapping={
                    "lat": lat,
                    "lng": lng,
                    "heading": heading,
                    "speed": speed,
                    "timestamp": vehicle.location.timestamp
                }
            )
    
    async def update_vehicle_health(self, vehicle_id: str, health_data: Dict[str, Any]):
        """Update vehicle health metrics."""
        if vehicle_id not in self.vehicles:
            return
        
        vehicle = self.vehicles[vehicle_id]
        vehicle.health = VehicleHealth(
            overall_score=health_data.get('overall_health', 100),
            oil_life=health_data.get('oil_life', 100),
            brake_health=health_data.get('brake_health', 100),
            battery_health=health_data.get('battery_health', 100),
            tire_pressure=health_data.get('tire_pressure', {}),
            active_dtcs=health_data.get('dtcs', []),
            next_service_miles=health_data.get('next_service_miles', 5000)
        )
        
        # Check for health alerts
        if vehicle.health.overall_score < 50:
            await self._create_alert(
                vehicle_id=vehicle_id,
                alert_type="health",
                severity="warning",
                message=f"Vehicle health score low: {vehicle.health.overall_score}%",
                data={"health_score": vehicle.health.overall_score}
            )
        
        if vehicle.health.active_dtcs:
            await self._create_alert(
                vehicle_id=vehicle_id,
                alert_type="dtc",
                severity="warning",
                message=f"Active DTCs: {', '.join(vehicle.health.active_dtcs)}",
                data={"dtcs": vehicle.health.active_dtcs}
            )
    
    async def update_driver_metrics(self, vehicle_id: str, driver_id: str, 
                                     event_type: str, event_data: Dict[str, Any]):
        """Update driver behavior metrics."""
        if driver_id not in self.driver_metrics:
            self.driver_metrics[driver_id] = DriverMetrics(
                driver_id=driver_id,
                harsh_braking_count=0,
                harsh_acceleration_count=0,
                speeding_events=0,
                idle_time_minutes=0,
                total_miles=0,
                fuel_efficiency=0,
                safety_score=100
            )
        
        metrics = self.driver_metrics[driver_id]
        
        if event_type == "harsh_brake":
            metrics.harsh_braking_count += 1
            metrics.safety_score = max(0, metrics.safety_score - 2)
        elif event_type == "harsh_accel":
            metrics.harsh_acceleration_count += 1
            metrics.safety_score = max(0, metrics.safety_score - 1)
        elif event_type == "speeding":
            metrics.speeding_events += 1
            metrics.safety_score = max(0, metrics.safety_score - 3)
        elif event_type == "idle":
            metrics.idle_time_minutes += event_data.get('duration', 1)
        elif event_type == "trip_complete":
            metrics.total_miles += event_data.get('miles', 0)
            metrics.fuel_efficiency = event_data.get('mpg', metrics.fuel_efficiency)
        
        # Alert on poor driving
        if metrics.safety_score < 70:
            await self._create_alert(
                vehicle_id=vehicle_id,
                alert_type="driver_behavior",
                severity="warning",
                message=f"Driver {driver_id} safety score: {metrics.safety_score}",
                data={"driver_id": driver_id, "safety_score": metrics.safety_score}
            )
    
    async def add_geofence(self, fence: Geofence):
        """Add a geofence."""
        self.geofences[fence.fence_id] = fence
        logger.info(f"Added geofence: {fence.name}")
    
    async def _check_geofences(self, vehicle: Vehicle):
        """Check if vehicle entered/exited any geofences."""
        if not vehicle.location:
            return
        
        for fence in self.geofences.values():
            inside = self._is_inside_geofence(
                vehicle.location.lat,
                vehicle.location.lng,
                fence
            )
            
            # Track previous state (would need persistent storage)
            fence_key = f"{vehicle.vehicle_id}:{fence.fence_id}"
            
            if inside and fence.alert_on_enter:
                await self._create_alert(
                    vehicle_id=vehicle.vehicle_id,
                    alert_type="geofence_enter",
                    severity="info",
                    message=f"Vehicle entered {fence.name}",
                    data={"fence_id": fence.fence_id, "fence_name": fence.name}
                )
            elif not inside and fence.alert_on_exit:
                await self._create_alert(
                    vehicle_id=vehicle.vehicle_id,
                    alert_type="geofence_exit",
                    severity="info",
                    message=f"Vehicle exited {fence.name}",
                    data={"fence_id": fence.fence_id, "fence_name": fence.name}
                )
    
    def _is_inside_geofence(self, lat: float, lng: float, fence: Geofence) -> bool:
        """Check if point is inside geofence."""
        if fence.fence_type == "circle" and fence.center and fence.radius:
            # Haversine distance
            from math import radians, sin, cos, sqrt, atan2
            
            R = 6371000  # Earth radius in meters
            lat1, lon1 = radians(fence.center['lat']), radians(fence.center['lng'])
            lat2, lon2 = radians(lat), radians(lng)
            
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            
            a = sin(dlat/2)**2 + cos(lat1) * cos(lat2) * sin(dlon/2)**2
            c = 2 * atan2(sqrt(a), sqrt(1-a))
            distance = R * c
            
            return distance <= fence.radius
        
        # Polygon would use ray casting algorithm
        return False
    
    async def _create_alert(self, vehicle_id: str, alert_type: str, 
                            severity: str, message: str, data: Dict[str, Any]):
        """Create a fleet alert."""
        import uuid
        
        alert = FleetAlert(
            alert_id=str(uuid.uuid4())[:8],
            vehicle_id=vehicle_id,
            alert_type=alert_type,
            severity=severity,
            message=message,
            data=data
        )
        
        self.alerts.append(alert)
        
        # Keep only last 1000 alerts
        if len(self.alerts) > 1000:
            self.alerts = self.alerts[-1000:]
        
        # Publish to Redis
        if self.redis:
            await self.redis.publish('fleet:alerts', json.dumps(asdict(alert)))
        
        logger.info(f"Alert [{severity}]: {message}")
    
    def get_fleet_summary(self) -> Dict[str, Any]:
        """Get fleet summary statistics."""
        total = len(self.vehicles)
        online = sum(1 for v in self.vehicles.values() if v.status != VehicleStatus.OFFLINE)
        moving = sum(1 for v in self.vehicles.values() if v.status == VehicleStatus.MOVING)
        
        health_scores = [v.health.overall_score for v in self.vehicles.values() if v.health]
        avg_health = sum(health_scores) / len(health_scores) if health_scores else 100
        
        return {
            "total_vehicles": total,
            "online": online,
            "offline": total - online,
            "moving": moving,
            "idle": online - moving,
            "average_health": round(avg_health, 1),
            "active_alerts": len([a for a in self.alerts if not a.acknowledged]),
            "vehicles_needing_service": sum(
                1 for v in self.vehicles.values() 
                if v.health and v.health.next_service_miles < 500
            )
        }
    
    def get_vehicle_list(self) -> List[Dict[str, Any]]:
        """Get list of all vehicles with current status."""
        return [
            {
                "vehicle_id": v.vehicle_id,
                "name": v.name,
                "status": v.status.value,
                "location": asdict(v.location) if v.location else None,
                "health_score": v.health.overall_score if v.health else None,
                "driver_id": v.driver_id,
                "last_seen": v.last_seen
            }
            for v in self.vehicles.values()
        ]

# FastAPI Application
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="NIS Fleet Manager", version="0.5.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

fleet = FleetManager()

class VehicleRegistration(BaseModel):
    vehicle_id: str
    name: str
    vin: Optional[str] = None

class LocationUpdate(BaseModel):
    lat: float
    lng: float
    heading: float
    speed: float

class GeofenceCreate(BaseModel):
    fence_id: str
    name: str
    fence_type: str
    center: Optional[Dict[str, float]] = None
    radius: Optional[float] = None
    polygon: Optional[List[Dict[str, float]]] = None
    alert_on_enter: bool = True
    alert_on_exit: bool = True

@app.on_event("startup")
async def startup():
    await fleet.connect_redis()

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "fleet_manager"}

@app.get("/summary")
async def get_summary():
    """Get fleet summary."""
    return fleet.get_fleet_summary()

@app.get("/vehicles")
async def list_vehicles():
    """List all vehicles."""
    return {"vehicles": fleet.get_vehicle_list()}

@app.post("/vehicles")
async def register_vehicle(reg: VehicleRegistration):
    """Register a new vehicle."""
    vehicle = await fleet.register_vehicle(reg.vehicle_id, reg.name, reg.vin)
    return {"status": "registered", "vehicle": asdict(vehicle)}

@app.get("/vehicles/{vehicle_id}")
async def get_vehicle(vehicle_id: str):
    """Get vehicle details."""
    if vehicle_id not in fleet.vehicles:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    return asdict(fleet.vehicles[vehicle_id])

@app.post("/vehicles/{vehicle_id}/location")
async def update_location(vehicle_id: str, loc: LocationUpdate):
    """Update vehicle location."""
    await fleet.update_vehicle_location(
        vehicle_id, loc.lat, loc.lng, loc.heading, loc.speed
    )
    return {"status": "updated"}

@app.post("/vehicles/{vehicle_id}/health")
async def update_health(vehicle_id: str, health: Dict[str, Any]):
    """Update vehicle health."""
    await fleet.update_vehicle_health(vehicle_id, health)
    return {"status": "updated"}

@app.get("/alerts")
async def get_alerts(limit: int = 50, unacknowledged_only: bool = False):
    """Get fleet alerts."""
    alerts = fleet.alerts
    if unacknowledged_only:
        alerts = [a for a in alerts if not a.acknowledged]
    return {"alerts": [asdict(a) for a in alerts[-limit:]]}

@app.post("/alerts/{alert_id}/acknowledge")
async def acknowledge_alert(alert_id: str):
    """Acknowledge an alert."""
    for alert in fleet.alerts:
        if alert.alert_id == alert_id:
            alert.acknowledged = True
            return {"status": "acknowledged"}
    raise HTTPException(status_code=404, detail="Alert not found")

@app.get("/geofences")
async def list_geofences():
    """List all geofences."""
    return {"geofences": [asdict(g) for g in fleet.geofences.values()]}

@app.post("/geofences")
async def create_geofence(fence: GeofenceCreate):
    """Create a geofence."""
    geofence = Geofence(**fence.dict())
    await fleet.add_geofence(geofence)
    return {"status": "created", "geofence": asdict(geofence)}

@app.get("/drivers")
async def list_drivers():
    """List driver metrics."""
    return {
        "drivers": [asdict(m) for m in fleet.driver_metrics.values()]
    }

@app.get("/drivers/{driver_id}")
async def get_driver(driver_id: str):
    """Get driver metrics."""
    if driver_id not in fleet.driver_metrics:
        raise HTTPException(status_code=404, detail="Driver not found")
    return asdict(fleet.driver_metrics[driver_id])

def main():
    import uvicorn
    port = int(os.environ.get('PORT', 8012))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == '__main__':
    main()
