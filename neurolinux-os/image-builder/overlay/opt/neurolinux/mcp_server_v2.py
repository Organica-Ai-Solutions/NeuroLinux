#!/usr/bin/env python3
import sys; sys.path.insert(0, "/home/pi/.local/lib/python3.13/site-packages")
"""NeuroLinux MCP Server v2.0 - PyFluff-inspired MCP implementation"""

import os, json, asyncio, subprocess, time, requests
from datetime import datetime
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

CORE_URL = "http://localhost:8080"
VERSION = "2.0.0"

# MCP Tools with proper schemas
MCP_TOOLS = {
    "get_status": {"name": "get_status", "description": "Get robot status", "inputSchema": {"type": "object", "properties": {}}},
    "get_imu": {"name": "get_imu", "description": "Get IMU sensor data", "inputSchema": {"type": "object", "properties": {}}},
    "get_gps": {"name": "get_gps", "description": "Get GPS location", "inputSchema": {"type": "object", "properties": {}}},
    "get_all_sensors": {"name": "get_all_sensors", "description": "Get all sensors", "inputSchema": {"type": "object", "properties": {}}},
    "set_motors": {"name": "set_motors", "description": "Control motors", "inputSchema": {"type": "object", "properties": {"left": {"type": "integer"}, "right": {"type": "integer"}}, "required": ["left", "right"]}},
    "stop_motors": {"name": "stop_motors", "description": "Stop all motors", "inputSchema": {"type": "object", "properties": {}}},
    "move_arm": {"name": "move_arm", "description": "Move arm joint", "inputSchema": {"type": "object", "properties": {"joint": {"type": "string"}, "angle": {"type": "number"}}, "required": ["joint", "angle"]}},
    "set_gripper": {"name": "set_gripper", "description": "Control gripper", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["open", "close"]}}, "required": ["action"]}},
    "emergency_stop": {"name": "emergency_stop", "description": "Emergency stop", "inputSchema": {"type": "object", "properties": {"reason": {"type": "string"}}}},
    "reset_estop": {"name": "reset_estop", "description": "Reset emergency stop", "inputSchema": {"type": "object", "properties": {}}},
    "chat": {"name": "chat", "description": "Chat with AI", "inputSchema": {"type": "object", "properties": {"message": {"type": "string"}}, "required": ["message"]}},
    "speak": {"name": "speak", "description": "Text to speech", "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    "detect_objects": {"name": "detect_objects", "description": "Vision detection", "inputSchema": {"type": "object", "properties": {}}},
    "execute_action": {"name": "execute_action", "description": "Run predefined action", "inputSchema": {"type": "object", "properties": {"action": {"type": "string", "enum": ["wave", "nod", "dance"]}}, "required": ["action"]}},
}

ACTIONS = {
    "wave": [("arm", {"joint": "shoulder", "angle": 90}), ("delay", 0.3), ("arm", {"joint": "wrist", "angle": 0}), ("delay", 0.2), ("arm", {"joint": "wrist", "angle": 180})],
    "nod": [("arm", {"joint": "shoulder", "angle": 45}), ("delay", 0.3), ("arm", {"joint": "shoulder", "angle": 90})],
    "dance": [("motor", {"left": 100, "right": -100}), ("delay", 0.5), ("motor", {"left": -100, "right": 100}), ("delay", 0.5), ("motor", {"left": 0, "right": 0})],
}

app = FastAPI(title="NeuroLinux MCP Server", version=VERSION)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class ToolRequest(BaseModel):
    tool: str
    arguments: Dict[str, Any] = {}

async def run_tool(name: str, args: Dict) -> Dict:
    try:
        if name == "get_status": return requests.get(f"{CORE_URL}/health", timeout=5).json()
        if name == "get_imu": return requests.get(f"{CORE_URL}/v4/sensors/imu", timeout=5).json()
        if name == "get_gps": return requests.get(f"{CORE_URL}/v4/sensors/gps", timeout=5).json()
        if name == "get_all_sensors": return requests.get(f"{CORE_URL}/v4/sensors/all", timeout=5).json()
        if name == "set_motors": return requests.post(f"{CORE_URL}/v4/robotics/motor", params=args, timeout=5).json()
        if name == "stop_motors": return requests.post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0}, timeout=5).json()
        if name == "move_arm": return requests.post(f"{CORE_URL}/v4/robotics/arm", params=args, timeout=5).json()
        if name == "set_gripper": return requests.post(f"{CORE_URL}/v4/robotics/gripper", params=args, timeout=5).json()
        if name == "emergency_stop": return requests.post(f"{CORE_URL}/v4/safety/emergency_stop", params=args, timeout=5).json()
        if name == "reset_estop": return requests.post(f"{CORE_URL}/v4/safety/reset", timeout=5).json()
        if name == "chat": return requests.post(f"{CORE_URL}/v4/nis/chat", params=args, timeout=30).json()
        if name == "speak": return requests.post("http://localhost:8003/speak", json=args, timeout=10).json()
        if name == "detect_objects": return requests.post("http://localhost:8004/detect", timeout=10).json()
        if name == "execute_action":
            action = args.get("action", "")
            if action not in ACTIONS: return {"error": f"Unknown action: {action}"}
            for step in ACTIONS[action]:
                if step[0] == "delay": await asyncio.sleep(step[1])
                elif step[0] == "motor": requests.post(f"{CORE_URL}/v4/robotics/motor", params=step[1], timeout=5)
                elif step[0] == "arm": requests.post(f"{CORE_URL}/v4/robotics/arm", params=step[1], timeout=5)
            return {"action": action, "executed": True}
        return {"error": f"Unknown tool: {name}"}
    except Exception as e: return {"error": str(e)}

@app.get("/health")
async def health(): return {"status": "healthy", "server": "neurolinux-mcp", "version": VERSION, "tools": len(MCP_TOOLS)}

@app.post("/mcp/initialize")
async def init(): return {"protocol_version": "1.0", "server_info": {"name": "neurolinux-mcp", "version": VERSION}, "capabilities": {"tools": True}}

@app.get("/mcp/tools")
async def tools(): return {"tools": list(MCP_TOOLS.values())}

@app.post("/mcp/tools/call")
async def call_tool(req: ToolRequest):
    if req.tool not in MCP_TOOLS: raise HTTPException(404, f"Tool not found: {req.tool}")
    return {"success": True, "result": await run_tool(req.tool, req.arguments)}

@app.post("/mcp/invoke")
async def invoke(req: ToolRequest): return await call_tool(req)

@app.websocket("/ws/sensors")
async def ws_sensors(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            data = requests.get(f"{CORE_URL}/v4/sensors/all", timeout=2).json()
            data["timestamp"] = datetime.now().isoformat()
            await ws.send_json(data)
            await asyncio.sleep(0.1)
    except: pass

@app.get("/actions")
async def list_actions(): return {"actions": list(ACTIONS.keys())}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8090)
