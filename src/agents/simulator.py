#!/usr/bin/env python3
"""
NeuroLinux Hardware Simulator
=============================
Mocks the Pi agent endpoints (xArm, camera, system) so the dashboard and
Cosmos pipeline run end-to-end without any real hardware.

Run:
    python -m src.agents.simulator
    # or
    uvicorn src.agents.simulator:app --host 0.0.0.0 --port 8085

The dashboard at http://localhost:8080 will see this as a real Pi agent.
"""

import base64
import math
import os
import platform
import random
import time
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel

PORT = int(os.environ.get("SIM_AGENT_PORT", "8085"))
START_TIME = time.time()

app = FastAPI(title="NeuroLinux Simulator Agent", version="0.8.1-sim")
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)


# ============== Fake hardware state ==============

_arm_positions: Dict[int, int] = {1: 500, 2: 500, 3: 500, 4: 500, 5: 500, 6: 500}
_gripper_open = True
_named_positions: Dict[str, Dict[int, int]] = {
    "home": {1: 100, 2: 500, 3: 310, 4: 870, 5: 680, 6: 500},
    "ready": {1: 100, 2: 500, 3: 500, 4: 500, 5: 500, 6: 500},
    "pick_table": {1: 100, 2: 500, 3: 142, 4: 856, 5: 430, 6: 500},
    "place_bin": {1: 700, 2: 500, 3: 220, 4: 827, 5: 425, 6: 875},
}


def _make_placeholder_jpeg() -> bytes:
    """Generate a tiny synthetic JPEG so /camera/snapshot returns valid bytes."""
    try:
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (640, 480), color=(30, 30, 40))
        draw = ImageDraw.Draw(img)
        for _ in range(30):
            x, y = random.randint(0, 640), random.randint(0, 480)
            r = random.randint(5, 25)
            color = (
                random.randint(50, 255),
                random.randint(50, 255),
                random.randint(50, 255),
            )
            draw.ellipse((x - r, y - r, x + r, y + r), fill=color)
        draw.text((10, 10), f"SIM t={time.time():.1f}", fill=(255, 255, 255))
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=70)
        return buf.getvalue()
    except ImportError:
        # PIL not installed — return a tiny static jpeg (1x1 grey pixel)
        return bytes.fromhex(
            "ffd8ffe000104a46494600010100000100010000ffdb004300080606070605"
            "08070707090908"
            "0a0c140d0c0b0b0c1912130f141d1a1f1e1d1a1c1c2024372530"
            "323523ffd9"
        )


# ============== Pydantic models ==============


class ArmMove(BaseModel):
    servo_id: int
    position: int
    duration_ms: int = 1000


class ArmGroupMove(BaseModel):
    positions: Dict[str, int]
    duration_ms: int = 1000


class ArmGoto(BaseModel):
    name: str


# ============== Health & system ==============


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "neurolinux-simulator",
        "version": "0.8.1-sim",
        "xarm": "simulated",
        "camera": "simulated",
        "uptime_seconds": int(time.time() - START_TIME),
    }


@app.get("/status")
async def status():
    return await health()


@app.get("/system/info")
async def system_info():
    return {
        "hostname": platform.node(),
        "platform": platform.system(),
        "python": platform.python_version(),
        "cpu_percent": round(random.uniform(8, 22), 1),
        "mem_percent": round(random.uniform(30, 55), 1),
        "disk_percent": round(random.uniform(12, 30), 1),
        "temp_c": round(40 + random.uniform(-2, 5), 1),
        "uptime_seconds": int(time.time() - START_TIME),
        "docker_version": "27.0.0 (simulated)",
        "simulated": True,
    }


@app.get("/system/metrics")
async def system_metrics():
    info = await system_info()
    return {
        "cpu": info["cpu_percent"],
        "memory": info["mem_percent"],
        "disk": info["disk_percent"],
        "temp": info["temp_c"],
        "ts": time.time(),
    }


# ============== xArm ==============


@app.get("/arm/read_hw_positions")
async def read_hw_positions():
    return {"positions": dict(_arm_positions), "simulated": True}


@app.post("/arm/move")
async def arm_move(req: ArmMove):
    _arm_positions[req.servo_id] = req.position
    return {"ok": True, "servo_id": req.servo_id, "position": req.position, "simulated": True}


@app.post("/arm/group_move")
async def arm_group_move(req: ArmGroupMove):
    for sid, pos in req.positions.items():
        _arm_positions[int(sid)] = pos
    return {"ok": True, "positions": dict(_arm_positions), "simulated": True}


@app.post("/arm/goto")
async def arm_goto(req: ArmGoto):
    if req.name not in _named_positions:
        return {"ok": False, "error": f"unknown named position '{req.name}'"}
    _arm_positions.update(_named_positions[req.name])
    return {"ok": True, "name": req.name, "positions": dict(_arm_positions), "simulated": True}


@app.get("/arm/positions")
async def arm_positions():
    return {"positions": list(_named_positions.keys()), "current": dict(_arm_positions)}


# ============== Camera ==============


@app.get("/camera/snapshot")
async def camera_snapshot():
    jpeg = _make_placeholder_jpeg()
    return Response(content=jpeg, media_type="image/jpeg")


@app.get("/camera/snapshot.b64")
async def camera_snapshot_b64():
    jpeg = _make_placeholder_jpeg()
    return {"image_base64": base64.b64encode(jpeg).decode(), "simulated": True}


@app.websocket("/ws/camera")
async def ws_camera(ws: WebSocket):
    """Stream synthetic frames at 5fps so the dashboard's live feed lights up."""
    await ws.accept()
    try:
        while True:
            jpeg = _make_placeholder_jpeg()
            await ws.send_json({
                "type": "frame",
                "image_base64": base64.b64encode(jpeg).decode(),
                "ts": time.time(),
            })
            time.sleep(0.2)
    except WebSocketDisconnect:
        pass


# ============== Dashboard expects these ==============


@app.get("/skills")
async def skills():
    return {
        "skills": ["pick", "place", "wave", "home", "inspect"],
        "count": 5,
        "simulated": True,
    }


@app.get("/devices")
async def devices():
    return {
        "devices": [
            {"name": "xArm 1S", "type": "robot_arm", "status": "simulated"},
            {"name": "Logitech C270", "type": "camera", "status": "simulated"},
        ],
        "simulated": True,
    }


if __name__ == "__main__":
    import uvicorn

    print(f"[simulator] NeuroLinux hardware simulator on port {PORT}")
    print(f"[simulator] Dashboard should point at http://localhost:{PORT}")
    uvicorn.run(app, host="0.0.0.0", port=PORT)
