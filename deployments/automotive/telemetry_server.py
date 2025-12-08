#!/usr/bin/env python3
"""
NIS Car - Telemetry WebSocket Server
Bridges OBD-II agent data to the dashboard via WebSocket

Endpoints:
- GET  /health          - Health check
- GET  /api/telemetry   - Latest telemetry (REST)
- WS   /ws/telemetry    - Real-time telemetry stream
"""

import asyncio
import json
import logging
import os
from datetime import datetime
from typing import Set

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import redis.asyncio as redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="NIS Car Telemetry API",
    description="Real-time vehicle telemetry for NIS Car Dashboard",
    version="0.1.0"
)

# CORS for dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connected WebSocket clients
clients: Set[WebSocket] = set()

# Redis connection
redis_client = None

# Latest telemetry cache
latest_telemetry = {
    "timestamp": None,
    "vehicle_id": "nis-car-001",
    "connected": False,
    "telemetry": {
        "speed": 0,
        "rpm": 800,
        "engine_load": 0,
        "coolant_temp": 20,
        "intake_temp": 20,
        "throttle": 0,
        "maf": 0,
        "fuel_level": 75,
        "control_voltage": 12.6,
        "ambient_temp": 25,
    }
}


@app.on_event("startup")
async def startup():
    global redis_client
    try:
        redis_client = redis.Redis(
            host=os.getenv("REDIS_HOST", "localhost"),
            port=int(os.getenv("REDIS_PORT", 6379)),
            decode_responses=True
        )
        await redis_client.ping()
        logger.info("Connected to Redis")
        
        # Start Redis subscriber
        asyncio.create_task(redis_subscriber())
    except Exception as e:
        logger.warning(f"Redis not available: {e}")
        # Start simulation mode
        asyncio.create_task(simulation_loop())


@app.on_event("shutdown")
async def shutdown():
    if redis_client:
        await redis_client.close()


async def redis_subscriber():
    """Subscribe to Redis telemetry channel"""
    global latest_telemetry
    
    try:
        pubsub = redis_client.pubsub()
        await pubsub.subscribe("vehicle.telemetry")
        
        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    data = json.loads(message["data"])
                    latest_telemetry = data
                    await broadcast(data)
                except json.JSONDecodeError:
                    pass
    except Exception as e:
        logger.error(f"Redis subscriber error: {e}")
        # Fall back to simulation
        await simulation_loop()


async def simulation_loop():
    """Generate simulated telemetry when Redis unavailable"""
    global latest_telemetry
    import random
    
    logger.info("Running in simulation mode")
    
    while True:
        # Simulate realistic driving patterns
        speed = latest_telemetry["telemetry"].get("speed", 60)
        
        # Gradual speed changes
        speed_delta = random.uniform(-3, 3)
        if random.random() < 0.1:  # Occasional larger changes
            speed_delta = random.uniform(-15, 15)
        
        new_speed = max(0, min(180, speed + speed_delta))
        new_rpm = max(800, min(7000, 800 + new_speed * 35 + random.uniform(-100, 100)))
        
        # Simulate GPS movement
        base_lat = latest_telemetry.get("location", {}).get("latitude", 40.7128)
        base_lon = latest_telemetry.get("location", {}).get("longitude", -74.0060)
        heading = latest_telemetry.get("location", {}).get("heading", 0)
        
        # Move based on speed and heading
        heading = (heading + random.uniform(-5, 5)) % 360
        distance = new_speed / 3600 / 111  # km to degrees (approx)
        import math
        new_lat = base_lat + distance * math.cos(math.radians(heading))
        new_lon = base_lon + distance * math.sin(math.radians(heading))
        
        latest_telemetry = {
            "timestamp": datetime.utcnow().isoformat(),
            "vehicle_id": "nis-car-001",
            "connected": False,
            "telemetry": {
                "speed": round(new_speed, 1),
                "rpm": round(new_rpm),
                "engine_load": round(20 + (new_speed / 180) * 60 + random.uniform(-5, 5), 1),
                "coolant_temp": round(85 + random.uniform(-3, 8), 1),
                "intake_temp": round(28 + random.uniform(-5, 10), 1),
                "throttle": round((new_speed / 180) * 80 + random.uniform(-10, 10), 1),
                "maf": round(5 + (new_speed / 180) * 25 + random.uniform(-2, 2), 2),
                "fuel_level": max(0, latest_telemetry["telemetry"].get("fuel_level", 75) - 0.01),
                "control_voltage": round(12.4 + random.uniform(0, 1.8), 2),
                "ambient_temp": round(22 + random.uniform(-2, 5), 1),
            },
            "location": {
                "latitude": round(new_lat, 6),
                "longitude": round(new_lon, 6),
                "altitude": round(50 + random.uniform(-2, 2), 1),
                "heading": round(heading, 1),
                "speed_gps": round(new_speed + random.uniform(-2, 2), 1),
                "satellites": random.randint(8, 12),
            }
        }
        
        await broadcast(latest_telemetry)
        await asyncio.sleep(0.5)  # 2 Hz update rate


async def broadcast(data: dict):
    """Broadcast telemetry to all connected WebSocket clients"""
    if not clients:
        return
    
    message = json.dumps(data)
    disconnected = set()
    
    for client in clients:
        try:
            await client.send_text(message)
        except Exception:
            disconnected.add(client)
    
    clients.difference_update(disconnected)


@app.get("/health")
async def health():
    """Health check endpoint"""
    return JSONResponse({
        "status": "healthy",
        "service": "nis-car-telemetry",
        "redis": redis_client is not None,
        "clients": len(clients),
        "timestamp": datetime.utcnow().isoformat()
    })


@app.get("/api/telemetry")
async def get_telemetry():
    """Get latest telemetry (REST endpoint)"""
    return JSONResponse(latest_telemetry)


@app.get("/api/status")
async def get_status():
    """Get system status"""
    return JSONResponse({
        "vehicle_id": latest_telemetry.get("vehicle_id"),
        "connected": latest_telemetry.get("connected", False),
        "last_update": latest_telemetry.get("timestamp"),
        "websocket_clients": len(clients),
        "redis_connected": redis_client is not None,
    })


@app.websocket("/ws/telemetry")
async def websocket_telemetry(websocket: WebSocket):
    """WebSocket endpoint for real-time telemetry"""
    await websocket.accept()
    clients.add(websocket)
    logger.info(f"Client connected. Total: {len(clients)}")
    
    try:
        # Send current state immediately
        await websocket.send_text(json.dumps(latest_telemetry))
        
        # Keep connection alive
        while True:
            try:
                # Handle incoming messages (commands, etc.)
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                
                # Process commands if needed
                try:
                    cmd = json.loads(data)
                    if cmd.get("type") == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                except json.JSONDecodeError:
                    pass
                    
            except asyncio.TimeoutError:
                # Send heartbeat
                await websocket.send_text(json.dumps({"type": "heartbeat"}))
                
    except WebSocketDisconnect:
        pass
    finally:
        clients.discard(websocket)
        logger.info(f"Client disconnected. Total: {len(clients)}")


if __name__ == "__main__":
    import uvicorn
    
    port = int(os.getenv("TELEMETRY_PORT", 8002))
    uvicorn.run(app, host="0.0.0.0", port=port)
