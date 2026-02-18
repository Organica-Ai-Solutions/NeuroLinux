#!/usr/bin/env python3
import sys; sys.path.insert(0, "/home/pi/.local/lib/python3.13/site-packages")
"""
NeuroLinux Full Runner - Integrated Code Execution Environment
"""

import os
import asyncio
import time
import uuid
import json
import io
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime
from contextlib import redirect_stdout, redirect_stderr
import concurrent.futures

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import aiofiles
import psutil
import httpx

RESTRICTED_PYTHON_AVAILABLE = False
try:
    from RestrictedPython import compile_restricted
    RESTRICTED_PYTHON_AVAILABLE = True
except ImportError:
    pass

# Configuration
NEUROLINUX_CORE_URL = "http://localhost:8080"
WORKSPACE_DIR = Path("/opt/neurolinux/runner/workspace")
SCRIPTS_DIR = Path("/opt/neurolinux/runner/scripts")
MAX_EXECUTION_TIME = 60

app = FastAPI(title="NeuroLinux Full Runner", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

# NeuroLinux API Client - Using synchronous requests for sandbox compatibility
import requests as sync_requests

class Robot:
    """NeuroLinux Robot API for sandbox - synchronous"""
    
    @staticmethod
    def sensors():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/v4/sensors/all", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def imu():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/v4/sensors/imu", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def gps():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/v4/sensors/gps", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def motor(left: int, right: int):
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/robotics/motor", params={"left": left, "right": right}, timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def stop():
        return Robot.motor(0, 0)
    
    @staticmethod
    def arm(joint: str, angle: float):
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/robotics/arm", params={"joint": joint, "angle": angle}, timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def gripper(action: str):
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/robotics/gripper", params={"action": action}, timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def safety():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/v4/safety/status", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def estop(reason: str = "Runner"):
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/safety/emergency_stop", params={"reason": reason}, timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def heartbeat():
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/safety/heartbeat", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def chat(message: str):
        try: return sync_requests.post(f"{NEUROLINUX_CORE_URL}/v4/nis/chat", params={"message": message}, timeout=30).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def speak(text: str):
        try: return sync_requests.post("http://localhost:8003/speak", json={"text": text}, timeout=10).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def detect():
        try: return sync_requests.post("http://localhost:8004/detect", timeout=10).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def status():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/health", timeout=5).json()
        except Exception as e: return {"error": str(e)}
    
    @staticmethod
    def fleet():
        try: return sync_requests.get(f"{NEUROLINUX_CORE_URL}/v4/fleet/devices", timeout=5).json()
        except Exception as e: return {"error": str(e)}

def create_safe_globals():
    """Create safe execution environment with NeuroLinux access"""
    import math, random, json as json_mod, time as time_mod, datetime as dt_mod
    
    safe_globals = {
        '__builtins__': {
            'True': True, 'False': False, 'None': None,
            'int': int, 'float': float, 'str': str, 'bool': bool,
            'list': list, 'dict': dict, 'tuple': tuple, 'set': set,
            'abs': abs, 'round': round, 'pow': pow, 'sum': sum, 'min': min, 'max': max,
            'range': range, 'enumerate': enumerate, 'zip': zip, 'map': map, 'filter': filter,
            'sorted': sorted, 'reversed': reversed, 'len': len, 'all': all, 'any': any,
            'type': type, 'isinstance': isinstance, 'hasattr': hasattr, 'getattr': getattr,
            'repr': repr, 'format': format, 'ord': ord, 'chr': chr, 'print': print,
            'Exception': Exception, 'ValueError': ValueError, 'TypeError': TypeError,
            'KeyError': KeyError, 'IndexError': IndexError, 'StopIteration': StopIteration,
            'open': None,  # Blocked
        },
        'robot': Robot,
        'Robot': Robot,
        'math': math,
        'random': random,
        'json': json_mod,
        'time': time_mod,
        'datetime': dt_mod,
    }
    
    # Add numpy/pandas if available
    try:
        import numpy as np
        safe_globals['np'] = np
        safe_globals['numpy'] = np
    except: pass
    
    try:
        import pandas as pd
        safe_globals['pd'] = pd
        safe_globals['pandas'] = pd
    except: pass
    
    return safe_globals

# Models
class ExecuteRequest(BaseModel):
    code: str
    language: str = "python"
    timeout: int = 30
    safe_mode: bool = True

class ExecuteResponse(BaseModel):
    execution_id: str
    success: bool
    output: str
    error: str
    execution_time: float
    language: str

class ScriptModel(BaseModel):
    name: str
    code: str
    description: str = ""
    language: str = "python"

# Execution tracking
active_executions: Dict[str, Dict] = {}
saved_scripts: Dict[str, Dict] = {}

async def execute_python(code: str, timeout: int = 30, safe_mode: bool = True) -> ExecuteResponse:
    """Execute Python code"""
    execution_id = str(uuid.uuid4())[:8]
    start_time = time.time()
    
    active_executions[execution_id] = {"start": start_time, "status": "running"}
    
    try:
        # Use standard compile - RestrictedPython too restrictive for our use case
        # We provide our own safe globals instead
        compiled = compile(code, '<sandbox>', 'exec')
        
        safe_globals = create_safe_globals()
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        
        def run_code():
            with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
                exec(compiled, safe_globals, {})
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(run_code)
            try:
                future.result(timeout=timeout)
                output = stdout_capture.getvalue()
                error = stderr_capture.getvalue()
                success = True
            except concurrent.futures.TimeoutError:
                output = stdout_capture.getvalue()
                error = "Execution timeout"
                success = False
            except Exception as e:
                output = stdout_capture.getvalue()
                error = str(e)
                success = False
        
        return ExecuteResponse(
            execution_id=execution_id,
            success=success,
            output=output[:100000],
            error=error,
            execution_time=time.time() - start_time,
            language="python"
        )
    except Exception as e:
        return ExecuteResponse(
            execution_id=execution_id, success=False, output="",
            error=str(e), execution_time=time.time()-start_time, language="python"
        )
    finally:
        if execution_id in active_executions:
            del active_executions[execution_id]

async def execute_shell(code: str, timeout: int = 30) -> ExecuteResponse:
    """Execute shell commands (restricted)"""
    execution_id = str(uuid.uuid4())[:8]
    start_time = time.time()
    
    # Block dangerous commands
    dangerous = ['rm -rf', 'mkfs', 'dd if=', ':(){', 'fork', '> /dev', 'chmod 777', 'curl |', 'wget |']
    for d in dangerous:
        if d in code:
            return ExecuteResponse(execution_id=execution_id, success=False, output="",
                error=f"Blocked dangerous command: {d}", execution_time=0, language="shell")
    
    try:
        import subprocess
        result = subprocess.run(
            code, shell=True, capture_output=True, text=True,
            timeout=timeout, cwd=str(WORKSPACE_DIR)
        )
        return ExecuteResponse(
            execution_id=execution_id,
            success=result.returncode == 0,
            output=result.stdout[:100000],
            error=result.stderr,
            execution_time=time.time() - start_time,
            language="shell"
        )
    except subprocess.TimeoutExpired:
        return ExecuteResponse(execution_id=execution_id, success=False, output="",
            error="Timeout", execution_time=timeout, language="shell")
    except Exception as e:
        return ExecuteResponse(execution_id=execution_id, success=False, output="",
            error=str(e), execution_time=time.time()-start_time, language="shell")

# API Endpoints
@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "neurolinux-runner",
        "version": "1.0.0",
        "restricted_python": RESTRICTED_PYTHON_AVAILABLE,
        "active_executions": len(active_executions),
        "saved_scripts": len(saved_scripts),
        "memory_percent": psutil.virtual_memory().percent,
        "cpu_percent": psutil.cpu_percent()
    }

@app.post("/execute", response_model=ExecuteResponse)
async def execute(request: ExecuteRequest):
    """Execute code in sandbox"""
    if len(active_executions) >= 5:
        raise HTTPException(429, "Too many active executions")
    
    if request.language == "python":
        return await execute_python(request.code, request.timeout, request.safe_mode)
    elif request.language == "shell":
        return await execute_shell(request.code, request.timeout)
    else:
        raise HTTPException(400, f"Unsupported language: {request.language}")

@app.get("/executions")
async def list_executions():
    return {"active": active_executions, "count": len(active_executions)}

@app.post("/scripts")
async def save_script(script: ScriptModel):
    """Save a script"""
    saved_scripts[script.name] = {
        "code": script.code,
        "description": script.description,
        "language": script.language,
        "created": datetime.now().isoformat()
    }
    # Save to disk
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    async with aiofiles.open(SCRIPTS_DIR / f"{script.name}.json", 'w') as f:
        await f.write(json.dumps(saved_scripts[script.name]))
    return {"success": True, "name": script.name}

@app.get("/scripts")
async def list_scripts():
    return {"scripts": list(saved_scripts.keys()), "count": len(saved_scripts)}

@app.get("/scripts/{name}")
async def get_script(name: str):
    if name not in saved_scripts:
        raise HTTPException(404, "Script not found")
    return saved_scripts[name]

@app.post("/scripts/{name}/run")
async def run_script(name: str, timeout: int = 30):
    """Run a saved script"""
    if name not in saved_scripts:
        raise HTTPException(404, "Script not found")
    script = saved_scripts[name]
    request = ExecuteRequest(code=script["code"], language=script["language"], timeout=timeout)
    return await execute(request)

@app.delete("/scripts/{name}")
async def delete_script(name: str):
    if name not in saved_scripts:
        raise HTTPException(404, "Script not found")
    del saved_scripts[name]
    script_file = SCRIPTS_DIR / f"{name}.json"
    if script_file.exists():
        script_file.unlink()
    return {"success": True}

@app.get("/api/robot")
async def robot_api_docs():
    """Get Robot API documentation"""
    return {
        "description": "NeuroLinux Robot API available in sandbox",
        "usage": "Use 'robot' or 'Robot' in your code",
        "methods": {
            "robot.sensors()": "Get all sensor data",
            "robot.imu()": "Get IMU (accelerometer/gyro) data",
            "robot.gps()": "Get GPS location",
            "robot.motor(left, right)": "Control motors (-255 to 255)",
            "robot.stop()": "Stop all motors",
            "robot.arm(joint, angle)": "Move robot arm",
            "robot.gripper('open'|'close')": "Control gripper",
            "robot.safety()": "Get safety status",
            "robot.estop(reason)": "Emergency stop",
            "robot.heartbeat()": "Send safety heartbeat",
            "robot.chat(message)": "Chat with AI",
            "robot.speak(text)": "Text to speech",
            "robot.detect()": "Detect objects (vision)",
            "robot.status()": "Get system status"
        },
        "example": """
# Example: Read sensors and move robot
sensors = robot.sensors()
print(f"IMU: {sensors.get('imu')}")

# Move forward
robot.motor(100, 100)
time.sleep(1)
robot.stop()

# Speak
robot.speak("Hello from NeuroLinux!")
"""
    }

@app.websocket("/ws/execute")
async def websocket_execute(websocket: WebSocket):
    """WebSocket for interactive execution"""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            code = data.get("code", "")
            language = data.get("language", "python")
            timeout = data.get("timeout", 30)
            
            if language == "python":
                result = await execute_python(code, timeout)
            else:
                result = await execute_shell(code, timeout)
            
            await websocket.send_json(result.dict())
    except WebSocketDisconnect:
        pass

# Load saved scripts on startup
@app.on_event("startup")
async def load_scripts():
    SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    for script_file in SCRIPTS_DIR.glob("*.json"):
        try:
            async with aiofiles.open(script_file, 'r') as f:
                content = await f.read()
                saved_scripts[script_file.stem] = json.loads(content)
        except:
            pass

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
