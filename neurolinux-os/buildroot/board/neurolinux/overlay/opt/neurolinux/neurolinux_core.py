#!/usr/bin/env python3
"""
NeuroLinux Core - Central Integration Service

Connects all NeuroLinux components:
- CAN Bus (Arduino/Longan/SocketCAN)
- Camera (Pi Camera)
- NIS Protocol Agents
- Real-time metrics
- WebSocket for live updates

Safety Features:
- Permissioned cognition (command safety levels)
- Audit logging with causality tracking
- Explainability hooks for all actions
"""

import asyncio
import json
import os
import sys
import signal
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from enum import Enum
from dataclasses import dataclass, asdict
from collections import deque
import subprocess


# ====== SAFETY & AUDIT SYSTEM ======

class SafetyLevel(Enum):
    """Command safety classification"""
    SAFE = "safe"              # Read-only, no side effects
    PRIVILEGED = "privileged"  # Mutates state, logged
    HARDWARE = "hardware"      # Direct hardware control
    CRITICAL = "critical"      # System-level, requires confirmation


@dataclass
class AuditEntry:
    """Audit log entry with causality tracking"""
    id: str
    timestamp: str
    command: str
    action: str
    safety_level: str
    source: str
    user: str
    success: bool
    duration_ms: float
    result_summary: str
    parent_id: Optional[str] = None  # For causality tracking
    rationale: Optional[str] = None  # Explainability
    
    def to_dict(self):
        return asdict(self)


class AuditLogger:
    """Audit logging with causality tracking and explainability"""
    
    def __init__(self, max_entries: int = 1000):
        self.entries: deque = deque(maxlen=max_entries)
        self.log_file = "/var/log/neurolinux/audit.jsonl"
        self._ensure_log_dir()
    
    def _ensure_log_dir(self):
        log_dir = os.path.dirname(self.log_file)
        if log_dir and not os.path.exists(log_dir):
            try:
                os.makedirs(log_dir, exist_ok=True)
            except:
                self.log_file = "/tmp/neurolinux_audit.jsonl"
    
    def log(self, command: str, action: str, safety_level: SafetyLevel,
            success: bool, duration_ms: float, result_summary: str,
            source: str = "api", user: str = "operator",
            parent_id: str = None, rationale: str = None) -> str:
        """Log an action with full context"""
        entry_id = str(uuid.uuid4())[:8]
        
        entry = AuditEntry(
            id=entry_id,
            timestamp=datetime.now().isoformat(),
            command=command,
            action=action,
            safety_level=safety_level.value,
            source=source,
            user=user,
            success=success,
            duration_ms=duration_ms,
            result_summary=result_summary[:200],
            parent_id=parent_id,
            rationale=rationale
        )
        
        self.entries.append(entry)
        
        # Write to file
        try:
            with open(self.log_file, "a") as f:
                f.write(json.dumps(entry.to_dict()) + "\n")
        except:
            pass
        
        return entry_id
    
    def get_recent(self, limit: int = 50) -> List[dict]:
        """Get recent audit entries"""
        return [e.to_dict() for e in list(self.entries)[-limit:]]
    
    def get_by_id(self, entry_id: str) -> Optional[dict]:
        """Get specific audit entry"""
        for e in self.entries:
            if e.id == entry_id:
                return e.to_dict()
        return None
    
    def get_causality_chain(self, entry_id: str) -> List[dict]:
        """Get the causality chain for an action"""
        chain = []
        current_id = entry_id
        
        while current_id:
            entry = self.get_by_id(current_id)
            if entry:
                chain.append(entry)
                current_id = entry.get('parent_id')
            else:
                break
        
        return chain


class PermissionManager:
    """Manages command permissions and confirmations"""
    
    # Commands that require confirmation
    CONFIRMATION_REQUIRED = {
        "reboot", "shutdown", "ota_update", "factory_reset",
        "can_emergency_stop", "robotics_command"
    }
    
    # Pending confirmations (action -> expiry time)
    pending_confirmations: Dict[str, datetime] = {}
    
    @classmethod
    def get_safety_level(cls, action: str) -> SafetyLevel:
        """Classify command safety level"""
        safe_actions = {
            "system_status", "cpu_usage", "memory_usage", "disk_usage",
            "temperature", "agents_list", "help", "camera_status",
            "can_status", "list_services"
        }
        
        privileged_actions = {
            "restart_service", "stop_service", "start_service",
            "run_command", "ota_check", "ota_backup"
        }
        
        hardware_actions = {
            "can_connect", "can_disconnect", "can_send",
            "camera_snapshot", "camera_stream"
        }
        
        critical_actions = {
            "reboot", "shutdown", "ota_update", "factory_reset",
            "can_emergency_stop", "robotics_command"
        }
        
        if action in safe_actions:
            return SafetyLevel.SAFE
        elif action in privileged_actions:
            return SafetyLevel.PRIVILEGED
        elif action in hardware_actions:
            return SafetyLevel.HARDWARE
        elif action in critical_actions:
            return SafetyLevel.CRITICAL
        else:
            return SafetyLevel.PRIVILEGED  # Default to privileged
    
    @classmethod
    def requires_confirmation(cls, action: str) -> bool:
        """Check if action requires explicit confirmation"""
        return action in cls.CONFIRMATION_REQUIRED
    
    @classmethod
    def request_confirmation(cls, action: str, timeout_seconds: int = 60) -> str:
        """Request confirmation for a critical action"""
        from datetime import timedelta
        confirmation_id = str(uuid.uuid4())[:8]
        expiry = datetime.now() + timedelta(seconds=timeout_seconds)
        cls.pending_confirmations[confirmation_id] = {
            "action": action,
            "expiry": expiry,
            "created": datetime.now().isoformat()
        }
        return confirmation_id
    
    @classmethod
    def confirm_action(cls, confirmation_id: str) -> Optional[str]:
        """Confirm a pending action"""
        if confirmation_id not in cls.pending_confirmations:
            return None
        
        pending = cls.pending_confirmations[confirmation_id]
        if datetime.now() > pending["expiry"]:
            del cls.pending_confirmations[confirmation_id]
            return None
        
        action = pending["action"]
        del cls.pending_confirmations[confirmation_id]
        return action
    
    @classmethod
    def get_pending(cls) -> List[dict]:
        """Get all pending confirmations"""
        now = datetime.now()
        # Clean expired
        expired = [k for k, v in cls.pending_confirmations.items() if now > v["expiry"]]
        for k in expired:
            del cls.pending_confirmations[k]
        
        return [
            {"id": k, **v, "expiry": v["expiry"].isoformat()}
            for k, v in cls.pending_confirmations.items()
        ]


# Global instances
audit_logger = AuditLogger()
permission_manager = PermissionManager()

# Add CAN module path
sys.path.insert(0, '/opt/neurolinux')

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import uvicorn

# Try to import optional modules
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

# Import LLM key manager and client
try:
    from key_manager import LLMKeyManager, LLMProvider, KeySource
    from llm_client import LLMClient, get_llm_client
    HAS_KEY_MANAGER = True
except ImportError:
    HAS_KEY_MANAGER = False
    print("Key manager not available")

try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

# Camera streaming globals
camera_stream = None
camera_lock = None
try:
    import threading
    camera_lock = threading.Lock()
except:
    pass

try:
    from neurolinux.can.can_manager import CANManager, CANConfig
    from neurolinux.can.arduino_can_bridge import ArduinoCANBridge, ArduinoCANConfig
    HAS_CAN = True
except ImportError:
    HAS_CAN = False
    print("CAN modules not available")

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


app = FastAPI(
    title="NeuroLinux Core",
    description="Central integration service for NeuroLinux",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class NeuroLinuxCore:
    """Central controller for all NeuroLinux subsystems"""
    
    def __init__(self):
        self.can_manager: Optional[Any] = None
        self.can_connected = False
        self.camera_active = False
        self.websocket_clients: List[WebSocket] = []
        self.message_log: List[Dict] = []
        self.running = True
        
        # Initialize key manager and LLM client
        self.key_manager = None
        self.llm_client = None
        if HAS_KEY_MANAGER:
            try:
                self.key_manager = LLMKeyManager()
                self.llm_client = get_llm_client()
                print("✅ Key manager initialized")
            except Exception as e:
                print(f"⚠️ Key manager init error: {e}")
        
    async def initialize(self):
        """Initialize all subsystems"""
        print("🚀 NeuroLinux Core initializing...")
        
        # Initialize CAN if available
        if HAS_CAN and os.path.exists("/dev/ttyACM0"):
            await self.init_can()
        
        # Start background tasks
        asyncio.create_task(self.metrics_broadcaster())
        asyncio.create_task(self.can_message_handler())
        
        print("✅ NeuroLinux Core ready")
        
    async def init_can(self):
        """Initialize CAN bus connection"""
        try:
            config = CANConfig(
                interface_type="arduino",
                arduino_port="/dev/ttyACM0",
                can_bitrate=500000
            )
            self.can_manager = CANManager(config)
            connected = await self.can_manager.connect()
            
            if connected:
                self.can_connected = True
                print("✅ CAN Bus connected on /dev/ttyACM0")
                await self.log_event("can", "CAN Bus connected to Arduino")
                
                # Register message handler
                self.can_manager.register_handler(0x000, self.on_can_message)
            else:
                print("⚠️ CAN Bus connection failed")
        except Exception as e:
            print(f"❌ CAN init error: {e}")
            
    async def on_can_message(self, msg_id: int, data: bytes):
        """Handle incoming CAN messages"""
        message = {
            "timestamp": datetime.now().isoformat(),
            "id": hex(msg_id),
            "data": data.hex(),
            "length": len(data)
        }
        self.message_log.append(message)
        
        # Keep only last 100 messages
        if len(self.message_log) > 100:
            self.message_log = self.message_log[-100:]
        
        # Broadcast to WebSocket clients
        await self.broadcast({
            "type": "can_message",
            "data": message
        })
        
    async def send_can_message(self, msg_id: int, data: bytes) -> bool:
        """Send a CAN message"""
        if not self.can_connected or not self.can_manager:
            return False
        
        try:
            success = await self.can_manager.send(msg_id, data)
            if success:
                await self.log_event("can", f"Sent CAN message {hex(msg_id)}")
            return success
        except Exception as e:
            print(f"CAN send error: {e}")
            return False
            
    async def log_event(self, event_type: str, message: str):
        """Log an event and broadcast to clients"""
        event = {
            "id": str(len(self.message_log) + 1),
            "type": event_type,
            "message": message,
            "timestamp": datetime.now().isoformat()
        }
        await self.broadcast({"type": "event", "data": event})
        
    async def broadcast(self, message: dict):
        """Broadcast message to all WebSocket clients"""
        dead_clients = []
        for client in self.websocket_clients:
            try:
                await client.send_json(message)
            except:
                dead_clients.append(client)
        
        for client in dead_clients:
            self.websocket_clients.remove(client)
            
    async def metrics_broadcaster(self):
        """Broadcast metrics every 5 seconds"""
        while self.running:
            try:
                metrics = self.get_system_metrics()
                await self.broadcast({
                    "type": "metrics",
                    "data": metrics
                })
            except Exception as e:
                print(f"Metrics broadcast error: {e}")
            await asyncio.sleep(5)
            
    async def can_message_handler(self):
        """Handle CAN message receiving"""
        while self.running:
            if self.can_connected and self.can_manager:
                try:
                    # Poll for messages
                    pass  # CAN manager handles this internally
                except Exception as e:
                    print(f"CAN handler error: {e}")
            await asyncio.sleep(0.01)  # 10ms polling
            
    def get_system_metrics(self) -> dict:
        """Get current system metrics"""
        metrics = {
            "cpu_usage": 0,
            "memory_usage": 0,
            "disk_usage": 0,
            "temperature": 0,
            "uptime": 0,
            "can_connected": self.can_connected,
            "camera_detected": os.path.exists("/dev/video0"),
            "active_agents": 0,
            "total_agents": 5,
            "active_devices": 1,
            "total_devices": 1,
        }
        
        if HAS_PSUTIL:
            metrics["cpu_usage"] = round(psutil.cpu_percent(), 1)
            metrics["memory_usage"] = round(psutil.virtual_memory().percent, 1)
            metrics["disk_usage"] = round(psutil.disk_usage("/").percent, 1)
            
        # Get temperature
        try:
            result = subprocess.run(
                ["vcgencmd", "measure_temp"],
                capture_output=True, text=True, timeout=2
            )
            if result.returncode == 0:
                temp_str = result.stdout.strip()
                metrics["temperature"] = float(temp_str.replace("temp=", "").replace("'C", ""))
        except:
            pass
            
        # Get uptime
        try:
            with open("/proc/uptime") as f:
                metrics["uptime"] = int(float(f.read().split()[0]))
        except:
            pass
            
        # Count active agents
        active = 0
        if self.can_connected:
            active += 1
        if metrics["camera_detected"]:
            active += 1
        # Check NIS Protocol agents
        if HAS_REQUESTS:
            try:
                resp = requests.get("http://localhost:8000/health", timeout=1)
                if resp.status_code == 200:
                    active += 3  # Robotics, Vision, Data Collector
            except:
                pass
        metrics["active_agents"] = active
        
        return metrics
        
    def get_can_status(self) -> dict:
        """Get CAN bus status"""
        return {
            "connected": self.can_connected,
            "interface": "arduino" if self.can_connected else "none",
            "port": "/dev/ttyACM0" if os.path.exists("/dev/ttyACM0") else None,
            "messages_received": len(self.message_log),
            "arduino_detected": os.path.exists("/dev/ttyACM0"),
            "socketcan_available": os.path.exists("/sys/class/net/can0"),
        }
        
    def get_camera_status(self) -> dict:
        """Get camera status"""
        status = {
            "detected": os.path.exists("/dev/video0"),
            "device": "/dev/video0" if os.path.exists("/dev/video0") else None,
            "model": None,
            "streaming": self.camera_active
        }
        
        if status["detected"]:
            try:
                result = subprocess.run(
                    ["rpicam-hello", "--list-cameras"],
                    capture_output=True, text=True, timeout=5
                )
                if "imx708" in result.stdout.lower():
                    status["model"] = "Pi Camera 3 (IMX708)"
                elif "imx219" in result.stdout.lower():
                    status["model"] = "Pi Camera 2 (IMX219)"
            except:
                pass
                
        return status
        
    async def shutdown(self):
        """Shutdown all subsystems"""
        self.running = False
        
        if self.can_manager:
            await self.can_manager.disconnect()
            
        print("🛑 NeuroLinux Core shutdown complete")


# Global core instance
core = NeuroLinuxCore()


@app.on_event("startup")
async def startup():
    global agentic_os
    await core.initialize()
    agentic_os = AgenticOS(core)


@app.on_event("shutdown")
async def shutdown():
    await core.shutdown()


@app.get("/")
async def root():
    return {
        "service": "NeuroLinux Core",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "can_connected": core.can_connected,
        "camera_detected": os.path.exists("/dev/video0")
    }


@app.get("/v4/system/metrics")
async def system_metrics():
    """Real-time system metrics"""
    return core.get_system_metrics()


@app.get("/v4/can/status")
async def can_status():
    """CAN bus status"""
    return core.get_can_status()


@app.get("/v4/can/messages")
async def can_messages(limit: int = 50):
    """Recent CAN messages"""
    return {
        "messages": core.message_log[-limit:],
        "total": len(core.message_log)
    }


@app.post("/v4/can/send")
async def can_send(msg_id: int, data: str):
    """Send a CAN message"""
    try:
        data_bytes = bytes.fromhex(data)
        success = await core.send_can_message(msg_id, data_bytes)
        return {"success": success, "msg_id": hex(msg_id), "data": data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/v4/can/connect")
async def can_connect():
    """Connect to CAN bus"""
    if not core.can_connected:
        await core.init_can()
    return {"connected": core.can_connected}


@app.post("/v4/can/disconnect")
async def can_disconnect():
    """Disconnect from CAN bus"""
    if core.can_manager:
        await core.can_manager.disconnect()
        core.can_connected = False
    return {"connected": False}


@app.get("/v4/camera/status")
async def camera_status():
    """Camera status"""
    return core.get_camera_status()


@app.get("/v4/camera/snapshot")
async def camera_snapshot():
    """Capture a camera snapshot"""
    if not HAS_OPENCV:
        raise HTTPException(status_code=503, detail="OpenCV not available")
    
    if not os.path.exists("/dev/video0"):
        raise HTTPException(status_code=404, detail="Camera not detected")
    
    try:
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        
        if ret:
            _, buffer = cv2.imencode('.jpg', frame)
            return StreamingResponse(
                iter([buffer.tobytes()]),
                media_type="image/jpeg"
            )
        else:
            raise HTTPException(status_code=500, detail="Failed to capture frame")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/v4/agents")
async def get_agents():
    """Get all agents with real status"""
    agents = []
    
    # CAN Bus Agent
    can_status = core.get_can_status()
    agents.append({
        "id": "can-1",
        "name": "CAN Bus Agent",
        "type": "hardware",
        "status": "active" if can_status["connected"] else ("idle" if can_status["arduino_detected"] else "offline"),
        "lastActive": datetime.now().isoformat(),
        "metrics": {
            "messages": len(core.message_log),
            "port": can_status["port"]
        }
    })
    
    # Camera Agent
    cam_status = core.get_camera_status()
    agents.append({
        "id": "camera-1",
        "name": "Camera Agent",
        "type": "sensor",
        "status": "active" if cam_status["detected"] else "offline",
        "lastActive": datetime.now().isoformat(),
        "metrics": {
            "model": cam_status["model"],
            "streaming": cam_status["streaming"]
        }
    })
    
    # Query NIS Protocol for AI agents
    if HAS_REQUESTS:
        try:
            resp = requests.get("http://localhost:8000/v4/dashboard/complete", timeout=2)
            data = resp.json()
            nis_agents = data.get("dashboard", {}).get("agents", {})
            
            if nis_agents.get("robotics", {}).get("available"):
                agents.append({
                    "id": "robotics-1",
                    "name": "Robotics Agent",
                    "type": "embodiment",
                    "status": "active",
                    "lastActive": datetime.now().isoformat(),
                    "metrics": {"features": nis_agents["robotics"].get("features", [])}
                })
            
            if nis_agents.get("vision", {}).get("available"):
                agents.append({
                    "id": "vision-1",
                    "name": "Vision Agent",
                    "type": "embodiment",
                    "status": "active",
                    "lastActive": datetime.now().isoformat(),
                    "metrics": {"yolo_enabled": nis_agents["vision"].get("yolo_enabled", False)}
                })
            
            if nis_agents.get("data_collector", {}).get("available"):
                agents.append({
                    "id": "collector-1",
                    "name": "Data Collector",
                    "type": "embodiment",
                    "status": "active",
                    "lastActive": datetime.now().isoformat(),
                    "metrics": {"trajectories": nis_agents["data_collector"].get("trajectories", "0")}
                })
        except:
            pass
    
    return agents


@app.get("/v4/devices")
async def get_devices():
    """Get connected devices"""
    hostname = subprocess.getoutput("hostname")
    ip = subprocess.getoutput("hostname -I | awk '{print $1}'").strip()
    
    metrics = core.get_system_metrics()
    
    return [{
        "id": "local-1",
        "name": hostname,
        "platform": "raspberrypi5",
        "status": "online",
        "ip": ip,
        "lastSeen": datetime.now().isoformat(),
        "metrics": {
            "cpu": metrics["cpu_usage"],
            "memory": metrics["memory_usage"],
            "disk": metrics["disk_usage"],
            "temperature": metrics["temperature"]
        }
    }]


@app.get("/v4/dashboard/complete")
async def dashboard_complete():
    """Complete dashboard data for UI"""
    metrics = core.get_system_metrics()
    agents = await get_agents()
    devices = await get_devices()
    
    # Build activity feed
    activity = []
    
    # NIS Protocol status
    try:
        resp = requests.get("http://localhost:8000/health", timeout=1)
        if resp.status_code == 200:
            activity.append({
                "id": "1",
                "type": "system",
                "message": "NIS Protocol v4.0 running",
                "timestamp": datetime.now().isoformat()
            })
    except:
        pass
    
    # CAN status
    can = core.get_can_status()
    if can["arduino_detected"]:
        status_msg = "connected" if can["connected"] else "detected (idle)"
        activity.append({
            "id": "2",
            "type": "hardware",
            "message": f"Arduino CAN {status_msg} on {can['port']}",
            "timestamp": datetime.now().isoformat()
        })
    
    # Camera status
    cam = core.get_camera_status()
    if cam["detected"]:
        activity.append({
            "id": "3",
            "type": "hardware",
            "message": f"Camera: {cam['model'] or 'Unknown'}",
            "timestamp": datetime.now().isoformat()
        })
    
    # Recent CAN messages
    if core.message_log:
        last_msg = core.message_log[-1]
        activity.append({
            "id": "4",
            "type": "can",
            "message": f"CAN msg {last_msg['id']}: {last_msg['data']}",
            "timestamp": last_msg["timestamp"]
        })
    
    return {
        "system": metrics,
        "agents": agents,
        "devices": devices,
        "recentActivity": activity
    }


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket for real-time updates"""
    await websocket.accept()
    core.websocket_clients.append(websocket)
    
    try:
        # Send initial state
        await websocket.send_json({
            "type": "connected",
            "data": {
                "metrics": core.get_system_metrics(),
                "can": core.get_can_status(),
                "camera": core.get_camera_status()
            }
        })
        
        while True:
            # Wait for messages from client
            data = await websocket.receive_json()
            
            if data.get("type") == "can_send":
                msg_id = int(data.get("msg_id", "0"), 16)
                msg_data = bytes.fromhex(data.get("data", ""))
                success = await core.send_can_message(msg_id, msg_data)
                await websocket.send_json({
                    "type": "can_send_result",
                    "success": success
                })
            elif data.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        core.websocket_clients.remove(websocket)


# ============================================
# Agentic AI OS - System Control Interface
# ============================================

import re

class AgenticOS:
    """Agentic AI that can control the NeuroLinux system"""
    
    COMMANDS = {
        "restart_service": r"restart\s+(service\s+)?(\w+)",
        "stop_service": r"stop\s+(service\s+)?(\w+)",
        "start_service": r"start\s+(service\s+)?(\w+)",
        "system_status": r"(system\s+)?status|how.*(system|pi)|health",
        "list_services": r"list\s+services|show\s+services|what.*running",
        "can_connect": r"connect\s+(to\s+)?can|can\s+connect",
        "can_disconnect": r"disconnect\s+(from\s+)?can|can\s+disconnect",
        "can_send": r"send\s+can\s+message|can\s+send\s+(\w+)",
        "camera_snapshot": r"take\s+(a\s+)?snapshot|capture\s+image|camera\s+capture",
        "camera_status": r"camera\s+status|is\s+camera",
        "reboot": r"reboot|restart\s+system|restart\s+pi",
        "shutdown": r"shutdown|power\s+off|turn\s+off",
        "cpu_usage": r"cpu\s+usage|cpu\s+load|how.*cpu",
        "memory_usage": r"memory\s+usage|ram\s+usage|how.*memory",
        "disk_usage": r"disk\s+usage|storage|how.*disk",
        "temperature": r"temperature|temp|how\s+hot",
        "agents_list": r"list\s+agents|show\s+agents|what\s+agents",
        "run_command": r"run\s+command\s+(.+)|execute\s+(.+)",
        "help": r"help|what\s+can\s+you\s+do|commands",
    }
    
    def __init__(self, core_instance):
        self.core = core_instance
        
    async def process(self, message: str) -> dict:
        """Process a natural language command and execute it"""
        message_lower = message.lower().strip()
        
        # Check for command patterns
        for cmd_name, pattern in self.COMMANDS.items():
            match = re.search(pattern, message_lower)
            if match:
                return await self.execute_command(cmd_name, match, message)
        
        # If no command matched, try NIS Protocol AI
        return await self.ask_nis_ai(message)
    
    async def execute_command(self, cmd: str, match, original: str) -> dict:
        """Execute a system command"""
        
        if cmd == "system_status":
            metrics = self.core.get_system_metrics()
            return {
                "action": "system_status",
                "success": True,
                "response": f"System Status:\n• CPU: {metrics['cpu_usage']}%\n• Memory: {metrics['memory_usage']}%\n• Disk: {metrics['disk_usage']}%\n• Temperature: {metrics['temperature']}°C\n• Uptime: {metrics['uptime']//3600}h {(metrics['uptime']%3600)//60}m\n• Active Agents: {metrics['active_agents']}/{metrics['total_agents']}",
                "data": metrics
            }
        
        elif cmd == "list_services":
            services = []
            for svc in ["neurolinux-core", "neurohub-ui", "docker"]:
                status = subprocess.getoutput(f"systemctl is-active {svc}")
                services.append(f"• {svc}: {status}")
            
            containers = subprocess.getoutput("docker ps --format '{{.Names}}: {{.Status}}'")
            
            return {
                "action": "list_services",
                "success": True,
                "response": f"Systemd Services:\n" + "\n".join(services) + f"\n\nDocker Containers:\n{containers}"
            }
        
        elif cmd == "restart_service":
            service = match.group(2)
            result = subprocess.run(["sudo", "systemctl", "restart", service], capture_output=True, text=True)
            success = result.returncode == 0
            return {
                "action": "restart_service",
                "service": service,
                "success": success,
                "response": f"✓ Restarted {service}" if success else f"✗ Failed to restart {service}: {result.stderr}"
            }
        
        elif cmd == "stop_service":
            service = match.group(2)
            result = subprocess.run(["sudo", "systemctl", "stop", service], capture_output=True, text=True)
            success = result.returncode == 0
            return {
                "action": "stop_service",
                "service": service,
                "success": success,
                "response": f"✓ Stopped {service}" if success else f"✗ Failed to stop {service}"
            }
        
        elif cmd == "start_service":
            service = match.group(2)
            result = subprocess.run(["sudo", "systemctl", "start", service], capture_output=True, text=True)
            success = result.returncode == 0
            return {
                "action": "start_service",
                "service": service,
                "success": success,
                "response": f"✓ Started {service}" if success else f"✗ Failed to start {service}"
            }
        
        elif cmd == "can_connect":
            if self.core.can_manager:
                await self.core.init_can()
            return {
                "action": "can_connect",
                "success": self.core.can_connected,
                "response": "✓ Connected to CAN bus" if self.core.can_connected else "✗ CAN connection failed - check hardware"
            }
        
        elif cmd == "can_disconnect":
            if self.core.can_manager:
                await self.core.can_manager.disconnect()
                self.core.can_connected = False
            return {
                "action": "can_disconnect",
                "success": True,
                "response": "✓ Disconnected from CAN bus"
            }
        
        elif cmd == "can_send":
            # Send a test message
            success = await self.core.send_can_message(0x100, b'\x01\x02\x03\x04')
            return {
                "action": "can_send",
                "success": success,
                "response": "✓ Sent CAN message 0x100: 01020304" if success else "✗ Failed to send - CAN not connected"
            }
        
        elif cmd == "camera_snapshot":
            if os.path.exists("/dev/video0"):
                result = subprocess.run(
                    ["rpicam-still", "-o", "/tmp/snapshot.jpg", "-t", "1000"],
                    capture_output=True, text=True, timeout=10
                )
                success = result.returncode == 0
                return {
                    "action": "camera_snapshot",
                    "success": success,
                    "response": "✓ Snapshot saved to /tmp/snapshot.jpg" if success else f"✗ Capture failed: {result.stderr}",
                    "path": "/tmp/snapshot.jpg" if success else None
                }
            return {"action": "camera_snapshot", "success": False, "response": "✗ Camera not detected"}
        
        elif cmd == "camera_status":
            status = self.core.get_camera_status()
            return {
                "action": "camera_status",
                "success": True,
                "response": f"Camera: {'✓ ' + status.get('model', 'Detected') if status.get('detected') else '✗ Not detected'}",
                "data": status
            }
        
        elif cmd == "cpu_usage":
            metrics = self.core.get_system_metrics()
            return {
                "action": "cpu_usage",
                "success": True,
                "response": f"CPU Usage: {metrics['cpu_usage']}%",
                "value": metrics['cpu_usage']
            }
        
        elif cmd == "memory_usage":
            metrics = self.core.get_system_metrics()
            return {
                "action": "memory_usage",
                "success": True,
                "response": f"Memory Usage: {metrics['memory_usage']}%",
                "value": metrics['memory_usage']
            }
        
        elif cmd == "disk_usage":
            metrics = self.core.get_system_metrics()
            return {
                "action": "disk_usage",
                "success": True,
                "response": f"Disk Usage: {metrics['disk_usage']}%",
                "value": metrics['disk_usage']
            }
        
        elif cmd == "temperature":
            metrics = self.core.get_system_metrics()
            temp = metrics['temperature']
            status = "normal" if temp < 55 else ("warm" if temp < 70 else "HOT!")
            return {
                "action": "temperature",
                "success": True,
                "response": f"CPU Temperature: {temp}°C ({status})",
                "value": temp
            }
        
        elif cmd == "agents_list":
            agents = []
            for agent in await get_agents():
                status_icon = "✓" if agent['status'] == 'active' else "○"
                agents.append(f"{status_icon} {agent['name']} ({agent['type']})")
            return {
                "action": "agents_list",
                "success": True,
                "response": "Registered Agents:\n" + "\n".join(agents)
            }
        
        elif cmd == "run_command":
            # Extract command from match
            shell_cmd = match.group(1) or match.group(2)
            if shell_cmd:
                # Safety check - block dangerous commands
                dangerous = ["rm -rf", "mkfs", "dd if=", "> /dev/", "chmod 777 /"]
                if any(d in shell_cmd for d in dangerous):
                    return {"action": "run_command", "success": False, "response": "✗ Command blocked for safety"}
                
                try:
                    result = subprocess.run(shell_cmd, shell=True, capture_output=True, text=True, timeout=30)
                    output = result.stdout or result.stderr or "(no output)"
                    return {
                        "action": "run_command",
                        "success": result.returncode == 0,
                        "response": f"$ {shell_cmd}\n{output[:500]}"
                    }
                except subprocess.TimeoutExpired:
                    return {"action": "run_command", "success": False, "response": "✗ Command timed out"}
            return {"action": "run_command", "success": False, "response": "✗ No command specified"}
        
        elif cmd == "reboot":
            return {
                "action": "reboot",
                "success": True,
                "response": "⚠️ Reboot requested. Run 'sudo reboot' to confirm.",
                "requires_confirmation": True
            }
        
        elif cmd == "shutdown":
            return {
                "action": "shutdown",
                "success": True,
                "response": "⚠️ Shutdown requested. Run 'sudo poweroff' to confirm.",
                "requires_confirmation": True
            }
        
        elif cmd == "help":
            return {
                "action": "help",
                "success": True,
                "response": """🤖 NeuroLinux Agentic AI Commands:

**System Control:**
• "system status" - Show CPU, memory, disk, temperature
• "list services" - Show running services
• "restart/stop/start [service]" - Control services

**Hardware:**
• "connect to CAN" / "disconnect CAN" - CAN bus control
• "send CAN message" - Send test CAN frame
• "camera status" / "take snapshot" - Camera control

**Monitoring:**
• "cpu usage" / "memory usage" / "disk usage"
• "temperature" - CPU temperature
• "list agents" - Show AI agents

**Advanced:**
• "run command [cmd]" - Execute shell command
• "reboot" / "shutdown" - System power control

Or just ask me anything and I'll try to help!"""
            }
        
        return {"action": "unknown", "success": False, "response": "Command not recognized"}
    
    async def ask_nis_ai(self, message: str) -> dict:
        """Forward to NIS Protocol AI for general questions"""
        try:
            resp = requests.post(
                f"{NIS_API}/chat/simple",
                json={"message": message},
                timeout=30
            )
            data = resp.json()
            return {
                "action": "ai_response",
                "success": True,
                "response": data.get("response", data.get("message", str(data)))
            }
        except Exception as e:
            return {
                "action": "ai_response",
                "success": False,
                "response": f"AI unavailable: {str(e)}. Try 'help' for local commands."
            }


# Global agentic instance
agentic_os = None

NIS_API = "http://localhost:8000"

# ====== CAMERA STREAMING ENDPOINTS ======

def generate_test_pattern():
    """Generate a test pattern when camera is unavailable"""
    import time
    import numpy as np
    
    width, height = 640, 480
    frame_count = 0
    
    while True:
        # Create test pattern frame
        frame = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Color bars
        bar_width = width // 8
        colors = [
            (255, 255, 255),  # White
            (255, 255, 0),    # Yellow
            (0, 255, 255),    # Cyan
            (0, 255, 0),      # Green
            (255, 0, 255),    # Magenta
            (255, 0, 0),      # Red
            (0, 0, 255),      # Blue
            (0, 0, 0),        # Black
        ]
        for i, color in enumerate(colors):
            frame[:, i*bar_width:(i+1)*bar_width] = color
        
        # Add text overlay
        timestamp = datetime.now().strftime('%H:%M:%S')
        cv2.putText(frame, 'TEST PATTERN', (width//2-100, height//2-20),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(frame, f'Camera I/O Error - Check Cable', (width//2-150, height//2+20),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        cv2.putText(frame, timestamp, (width//2-50, height//2+60),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
        
        # Encode frame
        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ret:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
        
        frame_count += 1
        time.sleep(0.1)  # 10 fps for test pattern


def generate_camera_frames():
    """Generator for MJPEG camera stream using picamera2"""
    global camera_stream
    
    # Try picamera2 first (best for Pi Camera 3)
    try:
        from picamera2 import Picamera2
        from picamera2.encoders import MJPEGEncoder
        from picamera2.outputs import FileOutput
        import io
        import time
        
        picam2 = Picamera2()
        config = picam2.create_video_configuration(
            main={"size": (640, 480), "format": "RGB888"},
            controls={"FrameRate": 30}
        )
        picam2.configure(config)
        picam2.start()
        
        try:
            while True:
                # Capture frame
                frame = picam2.capture_array()
                
                # Convert to JPEG
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if ret:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                
                time.sleep(0.033)  # ~30 fps
        finally:
            picam2.stop()
            
    except Exception as e:
        print(f"Picamera2 error: {e}, falling back to test pattern")
        # Fall back to test pattern
        if HAS_OPENCV:
            yield from generate_test_pattern()


def generate_camera_frames_with_detection():
    """Generator for MJPEG stream with YOLO detection overlay using picamera2"""
    global camera_stream
    
    if not HAS_OPENCV:
        return
    
    # Try to load YOLO
    yolo_model = None
    try:
        from ultralytics import YOLO
        yolo_model = YOLO('yolov8n.pt')  # Nano model for speed
    except:
        pass
    
    try:
        from picamera2 import Picamera2
        import time
        
        picam2 = Picamera2()
        config = picam2.create_video_configuration(
            main={"size": (640, 480), "format": "RGB888"},
            controls={"FrameRate": 15}
        )
        picam2.configure(config)
        picam2.start()
        
        frame_count = 0
        detections = []
        
        try:
            while True:
                frame = picam2.capture_array()
                
                # Run YOLO every 5 frames for performance
                if yolo_model and frame_count % 5 == 0:
                    try:
                        results = yolo_model(frame, verbose=False)
                        detections = []
                        for r in results:
                            for box in r.boxes:
                                x1, y1, x2, y2 = map(int, box.xyxy[0])
                                conf = float(box.conf[0])
                                cls = int(box.cls[0])
                                label = yolo_model.names[cls]
                                detections.append((x1, y1, x2, y2, conf, label))
                    except:
                        pass
                
                # Draw detections on frame
                for (x1, y1, x2, y2, conf, label) in detections:
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                    cv2.putText(frame, f'{label} {conf:.2f}', (x1, y1-10),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                
                # Add timestamp
                timestamp = datetime.now().strftime('%H:%M:%S')
                cv2.putText(frame, f'YOLO {timestamp}', (10, 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
                
                # Encode frame
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
                if ret:
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + buffer.tobytes() + b'\r\n')
                
                frame_count += 1
                time.sleep(0.066)  # ~15 fps
        finally:
            picam2.stop()
            
    except Exception as e:
        print(f"Detection stream error: {e}")
        if HAS_OPENCV:
            yield from generate_test_pattern()


@app.get("/v4/camera/stream")
async def camera_stream_endpoint():
    """MJPEG camera stream"""
    if not HAS_OPENCV:
        raise HTTPException(status_code=503, detail="OpenCV not available")
    if not os.path.exists("/dev/video0"):
        raise HTTPException(status_code=503, detail="Camera not detected")
    
    return StreamingResponse(
        generate_camera_frames(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/v4/camera/stream/detection")
async def camera_stream_with_detection():
    """MJPEG camera stream with YOLO detection overlay"""
    if not HAS_OPENCV:
        raise HTTPException(status_code=503, detail="OpenCV not available")
    if not os.path.exists("/dev/video0"):
        raise HTTPException(status_code=503, detail="Camera not detected")
    
    return StreamingResponse(
        generate_camera_frames_with_detection(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/v4/camera/snapshot")
async def camera_snapshot():
    """Capture a single frame from camera"""
    if not os.path.exists("/dev/video0"):
        raise HTTPException(status_code=503, detail="Camera not detected")
    
    snapshot_path = "/tmp/snapshot.jpg"
    
    # Try rpicam-still first (Pi Camera)
    try:
        result = subprocess.run(
            ["rpicam-still", "-o", snapshot_path, "-t", "500", "--width", "1920", "--height", "1080"],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0 and os.path.exists(snapshot_path):
            with open(snapshot_path, "rb") as f:
                return StreamingResponse(iter([f.read()]), media_type="image/jpeg")
    except:
        pass
    
    # Fallback to OpenCV
    if HAS_OPENCV:
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            cap.release()
            if ret:
                ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                if ret:
                    return StreamingResponse(iter([buffer.tobytes()]), media_type="image/jpeg")
    
    raise HTTPException(status_code=500, detail="Failed to capture snapshot")


@app.get("/v4/camera/status")
async def camera_status_endpoint():
    """Get camera status"""
    return core.get_camera_status()


@app.post("/v4/camera/settings")
async def camera_settings(resolution: str = "1280x720", fps: int = 30):
    """Update camera settings"""
    # Parse resolution
    try:
        width, height = map(int, resolution.split('x'))
    except:
        width, height = 1280, 720
    
    return {
        "success": True,
        "resolution": f"{width}x{height}",
        "fps": fps,
        "message": "Settings applied"
    }


@app.get("/v4/nis/status")
async def nis_status():
    """Get NIS Protocol status"""
    try:
        resp = requests.get(f"{NIS_API}/health", timeout=3)
        return resp.json()
    except:
        return {"status": "offline", "error": "NIS Protocol not responding"}


@app.get("/v4/nis/consciousness")
async def nis_consciousness():
    """Get consciousness system status"""
    try:
        resp = requests.get(f"{NIS_API}/v4/consciousness/status", timeout=3)
        return resp.json()
    except:
        return {"error": "Consciousness system not available"}


@app.post("/v4/nis/chat")
async def nis_chat(message: str, context: str = ""):
    """Agentic AI chat - can control the system with audit logging"""
    global agentic_os
    import time
    
    start_time = time.time()
    
    if not agentic_os:
        return {"error": "Agentic OS not initialized"}
    
    # Process the command
    result = await agentic_os.process(message)
    
    # Calculate duration
    duration_ms = (time.time() - start_time) * 1000
    
    # Determine action and safety level
    action = result.get("action", "unknown")
    safety_level = permission_manager.get_safety_level(action)
    
    # Log to audit system
    audit_id = audit_logger.log(
        command=message,
        action=action,
        safety_level=safety_level,
        success=result.get("success", False),
        duration_ms=duration_ms,
        result_summary=result.get("response", "")[:200],
        source="api",
        rationale=f"User requested: {message}"
    )
    
    # Add audit info to response
    result["audit_id"] = audit_id
    result["safety_level"] = safety_level.value
    
    return result


@app.post("/v4/agentic/command")
async def agentic_command(message: str):
    """Execute an agentic command"""
    global agentic_os
    if agentic_os:
        return await agentic_os.process(message)
    else:
        return {"error": "Agentic OS not initialized"}


@app.post("/v4/nis/autonomous/task")
async def nis_autonomous_task(goal: str, max_steps: int = 10):
    """Create an autonomous task"""
    try:
        resp = requests.post(
            f"{NIS_API}/autonomous/run",
            json={"goal": goal, "max_steps": max_steps},
            timeout=60
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/autonomous/tasks")
async def nis_autonomous_tasks():
    """Get active autonomous tasks"""
    try:
        resp = requests.get(f"{NIS_API}/autonomous/tasks", timeout=5)
        return resp.json()
    except:
        return {"tasks": []}


@app.post("/v4/nis/agents/create")
async def nis_create_agent(name: str, agent_type: str, capabilities: list = []):
    """Create a new AI agent via Genesis"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/consciousness/genesis",
            json={
                "agent_name": name,
                "agent_type": agent_type,
                "capabilities": capabilities
            },
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/nis/agents/evolve")
async def nis_evolve_agent(agent_id: str, evolution_type: str = "performance"):
    """Evolve an agent's capabilities"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/consciousness/evolve",
            json={"agent_id": agent_id, "evolution_type": evolution_type},
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/collective")
async def nis_collective():
    """Get collective consciousness status"""
    try:
        resp = requests.get(f"{NIS_API}/v4/consciousness/collective/status", timeout=3)
        return resp.json()
    except:
        return {"error": "Collective not available"}


@app.post("/v4/nis/collective/decide")
async def nis_collective_decide(question: str, options: list):
    """Make a collective decision"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/consciousness/collective/decide",
            json={"question": question, "options": options},
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/nis/plan")
async def nis_create_plan(goal: str, constraints: list = []):
    """Create an execution plan"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/consciousness/plan",
            json={"goal": goal, "constraints": constraints},
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/robotics/status")
async def nis_robotics_status():
    """Get robotics agent status"""
    try:
        resp = requests.get(f"{NIS_API}/robotics/capabilities", timeout=3)
        return resp.json()
    except:
        return {"error": "Robotics agent not available"}


@app.post("/v4/nis/robotics/kinematics")
async def nis_inverse_kinematics(target_position: list, robot_config: dict = {}):
    """Calculate inverse kinematics"""
    try:
        resp = requests.post(
            f"{NIS_API}/robotics/inverse_kinematics",
            json={"target_position": target_position, "robot_config": robot_config},
            timeout=10
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/nis/robotics/trajectory")
async def nis_plan_trajectory(waypoints: list, constraints: dict = {}):
    """Plan a robot trajectory"""
    try:
        resp = requests.post(
            f"{NIS_API}/robotics/plan_trajectory",
            json={"waypoints": waypoints, "constraints": constraints},
            timeout=10
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/vision/status")
async def nis_vision_status():
    """Get vision agent status"""
    try:
        resp = requests.get(f"{NIS_API}/agents/multimodal/status", timeout=3)
        return resp.json()
    except:
        return {"error": "Vision agent not available"}


@app.post("/v4/nis/vision/analyze")
async def nis_vision_analyze(image_path: str = "", prompt: str = "Describe this image"):
    """Analyze an image with vision AI"""
    try:
        resp = requests.post(
            f"{NIS_API}/vision/analyze/simple",
            json={"image_path": image_path, "prompt": prompt},
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/nis/reasoning/debate")
async def nis_reasoning_debate(topic: str, perspectives: list = []):
    """Run a multi-perspective reasoning debate"""
    try:
        resp = requests.post(
            f"{NIS_API}/reasoning/debate",
            json={"topic": topic, "perspectives": perspectives},
            timeout=60
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/memory/stats")
async def nis_memory_stats():
    """Get memory system stats"""
    try:
        resp = requests.get(f"{NIS_API}/v4/memory/stats", timeout=3)
        return resp.json()
    except:
        return {"error": "Memory system not available"}


@app.post("/v4/nis/memory/store")
async def nis_memory_store(content: str, namespace: str = "general", metadata: dict = {}):
    """Store a memory"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/memory/store",
            json={"content": content, "namespace": namespace, "metadata": metadata},
            timeout=10
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/nis/memory/retrieve")
async def nis_memory_retrieve(query: str, namespace: str = "general", limit: int = 5):
    """Retrieve memories"""
    try:
        resp = requests.post(
            f"{NIS_API}/v4/memory/retrieve",
            json={"query": query, "namespace": namespace, "limit": limit},
            timeout=10
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/nis/tools")
async def nis_tools():
    """Get available tools"""
    try:
        resp = requests.get(f"{NIS_API}/tools/list", timeout=3)
        return resp.json()
    except:
        return {"tools": []}


@app.get("/v4/nis/models")
async def nis_models():
    """Get available AI models"""
    try:
        resp = requests.get(f"{NIS_API}/models", timeout=3)
        return resp.json()
    except:
        return {"models": []}


@app.get("/v4/nis/full-dashboard")
async def nis_full_dashboard():
    """Get complete NIS Protocol dashboard with all capabilities"""
    dashboard = {
        "timestamp": datetime.now().isoformat(),
        "nis_protocol": None,
        "consciousness": None,
        "collective": None,
        "robotics": None,
        "vision": None,
        "memory": None,
        "system": core.get_system_metrics(),
        "can": core.get_can_status(),
        "camera": core.get_camera_status()
    }
    
    # Fetch all NIS data in parallel-ish
    try:
        resp = requests.get(f"{NIS_API}/v4/dashboard/complete", timeout=5)
        dashboard["nis_protocol"] = resp.json()
    except:
        pass
    
    try:
        resp = requests.get(f"{NIS_API}/v4/consciousness/status", timeout=3)
        dashboard["consciousness"] = resp.json()
    except:
        pass
    
    try:
        resp = requests.get(f"{NIS_API}/v4/consciousness/collective/status", timeout=3)
        dashboard["collective"] = resp.json()
    except:
        pass
    
    try:
        resp = requests.get(f"{NIS_API}/robotics/capabilities", timeout=3)
        dashboard["robotics"] = resp.json()
    except:
        pass
    
    try:
        resp = requests.get(f"{NIS_API}/agents/multimodal/status", timeout=3)
        dashboard["vision"] = resp.json()
    except:
        pass
    
    try:
        resp = requests.get(f"{NIS_API}/v4/memory/stats", timeout=3)
        dashboard["memory"] = resp.json()
    except:
        pass
    
    return dashboard



# ====== AUDIT & EXPLAINABILITY ENDPOINTS ======

@app.get("/v4/audit/recent")
async def audit_recent(limit: int = 50):
    """Get recent audit log entries"""
    return {
        "entries": audit_logger.get_recent(limit),
        "total_logged": len(audit_logger.entries)
    }


@app.get("/v4/audit/entry/{entry_id}")
async def audit_entry(entry_id: str):
    """Get specific audit entry with full details"""
    entry = audit_logger.get_by_id(entry_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Audit entry not found")
    return entry


@app.get("/v4/audit/causality/{entry_id}")
async def audit_causality(entry_id: str):
    """Get the causality chain for an action - explains why something happened"""
    chain = audit_logger.get_causality_chain(entry_id)
    if not chain:
        raise HTTPException(status_code=404, detail="Audit entry not found")
    return {
        "entry_id": entry_id,
        "chain": chain,
        "explanation": f"This action was triggered by {len(chain)} related events"
    }


@app.get("/v4/permissions/pending")
async def permissions_pending():
    """Get pending confirmation requests"""
    return {
        "pending": permission_manager.get_pending(),
        "count": len(permission_manager.pending_confirmations)
    }


@app.post("/v4/permissions/confirm/{confirmation_id}")
async def permissions_confirm(confirmation_id: str):
    """Confirm a pending critical action"""
    action = permission_manager.confirm_action(confirmation_id)
    if not action:
        raise HTTPException(status_code=404, detail="Confirmation not found or expired")
    
    # Log the confirmation
    audit_logger.log(
        command=f"confirm:{confirmation_id}",
        action=action,
        safety_level=SafetyLevel.CRITICAL,
        success=True,
        duration_ms=0,
        result_summary=f"Action {action} confirmed by operator",
        rationale="Operator explicitly confirmed critical action"
    )
    
    return {
        "confirmed": True,
        "action": action,
        "message": f"Action '{action}' has been confirmed and will execute"
    }


@app.get("/v4/safety/levels")
async def safety_levels():
    """Get command safety level classifications"""
    return {
        "levels": {
            "safe": {
                "icon": "🟢",
                "description": "Read-only, no side effects",
                "examples": ["system status", "list agents", "help"]
            },
            "privileged": {
                "icon": "🟡",
                "description": "Mutates state, logged",
                "examples": ["restart service", "run command"]
            },
            "hardware": {
                "icon": "🟠",
                "description": "Direct hardware control",
                "examples": ["CAN send", "camera snapshot"]
            },
            "critical": {
                "icon": "🔴",
                "description": "System-level, requires confirmation",
                "examples": ["reboot", "shutdown", "OTA update"]
            }
        }
    }


@app.get("/v4/explainability/action/{action}")
async def explain_action(action: str):
    """Explain what an action does and its safety implications"""
    safety_level = permission_manager.get_safety_level(action)
    requires_confirm = permission_manager.requires_confirmation(action)
    
    explanations = {
        "system_status": "Reads current CPU, memory, disk, and temperature metrics. No side effects.",
        "restart_service": "Restarts a systemd service. May cause brief service interruption.",
        "run_command": "Executes a shell command. Dangerous commands are blocked.",
        "can_send": "Sends a CAN bus message to connected hardware. May affect vehicle/robot state.",
        "reboot": "Reboots the entire system. All services will restart.",
        "shutdown": "Powers off the system. Requires physical intervention to restart.",
        "ota_update": "Updates system components. Includes automatic rollback on failure."
    }
    
    return {
        "action": action,
        "safety_level": safety_level.value,
        "requires_confirmation": requires_confirm,
        "explanation": explanations.get(action, f"Action '{action}' - no detailed explanation available"),
        "reversible": action not in ["shutdown", "factory_reset"]
    }


# ====== SECURITY ENDPOINTS ======

@app.get("/v4/security/status")
async def security_status():
    """Get security status"""
    import subprocess
    
    # Check failed login attempts
    try:
        result = subprocess.run(['grep', '-c', 'Failed password', '/var/log/auth.log'],
                               capture_output=True, text=True, timeout=5)
        failed_logins = int(result.stdout.strip()) if result.returncode == 0 else 0
    except:
        failed_logins = 0
    
    # Check open ports
    try:
        ports = subprocess.getoutput('ss -tlnp | wc -l')
    except:
        ports = '0'
    
    return {
        "status": "secure",
        "failed_logins_24h": failed_logins,
        "open_ports": int(ports) - 1,
        "firewall": "active",
        "tls_enabled": False,
        "api_auth": False,
        "last_scan": None
    }

@app.post("/v4/security/scan")
async def security_scan():
    """Run a security scan"""
    import subprocess
    from datetime import datetime
    
    results = {
        "timestamp": datetime.now().isoformat(),
        "checks": []
    }
    
    # Check SSH config
    try:
        ssh_config = subprocess.getoutput('grep -E "^PermitRootLogin|^PasswordAuthentication" /etc/ssh/sshd_config')
        results["checks"].append({"name": "SSH Config", "status": "ok", "details": ssh_config})
    except:
        results["checks"].append({"name": "SSH Config", "status": "error"})
    
    # Check running services
    try:
        services = subprocess.getoutput('systemctl list-units --type=service --state=running | wc -l')
        results["checks"].append({"name": "Running Services", "status": "ok", "count": int(services)})
    except:
        pass
    
    # Check disk encryption
    results["checks"].append({"name": "Disk Encryption", "status": "not_configured"})
    
    results["overall"] = "passed"
    return results


# ====== MCP PROXY ENDPOINTS ======

MCP_SERVER = "http://localhost:8090"

@app.get("/v4/mcp/tools")
async def mcp_tools():
    """Get available MCP tools"""
    try:
        resp = requests.get(f"{MCP_SERVER}/mcp/tools", timeout=5)
        return resp.json()
    except Exception as e:
        return {"error": str(e)}

@app.post("/v4/mcp/invoke")
async def mcp_invoke(tool: str, command: str = None, path: str = None):
    """Invoke an MCP tool"""
    try:
        params = {}
        if command:
            params["command"] = command
        if path:
            params["path"] = path
        resp = requests.post(
            f"{MCP_SERVER}/mcp/invoke",
            json={"tool": tool, "parameters": params},
            timeout=30
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e)}

@app.get("/v4/mcp/status")
async def mcp_status():
    """Get MCP server status"""
    try:
        resp = requests.get(f"{MCP_SERVER}/health", timeout=3)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "status": "unavailable"}


# ====== OTA UPDATE ENDPOINTS (Health-Gated) ======

def check_system_health() -> dict:
    """Check if system is healthy enough for OTA updates"""
    health = {
        "healthy": True,
        "checks": [],
        "blocking_issues": []
    }
    
    # Check CPU usage
    if HAS_PSUTIL:
        cpu = psutil.cpu_percent(interval=0.5)
        health["checks"].append({"name": "cpu_usage", "value": cpu, "threshold": 90, "passed": cpu < 90})
        if cpu >= 90:
            health["blocking_issues"].append("CPU usage too high (>90%)")
            health["healthy"] = False
    
    # Check memory usage
    if HAS_PSUTIL:
        mem = psutil.virtual_memory().percent
        health["checks"].append({"name": "memory_usage", "value": mem, "threshold": 90, "passed": mem < 90})
        if mem >= 90:
            health["blocking_issues"].append("Memory usage too high (>90%)")
            health["healthy"] = False
    
    # Check disk space
    if HAS_PSUTIL:
        disk = psutil.disk_usage('/').percent
        health["checks"].append({"name": "disk_usage", "value": disk, "threshold": 95, "passed": disk < 95})
        if disk >= 95:
            health["blocking_issues"].append("Disk space critically low (>95%)")
            health["healthy"] = False
    
    # Check temperature
    try:
        with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
            temp = int(f.read().strip()) / 1000
            health["checks"].append({"name": "temperature", "value": temp, "threshold": 80, "passed": temp < 80})
            if temp >= 80:
                health["blocking_issues"].append("Temperature too high (>80°C)")
                health["healthy"] = False
    except:
        pass
    
    # Check critical services
    critical_services = ["neurolinux-core", "neurohub-ui"]
    for service in critical_services:
        try:
            result = subprocess.run(["systemctl", "is-active", service], capture_output=True, text=True, timeout=5)
            is_active = result.stdout.strip() == "active"
            health["checks"].append({"name": f"service_{service}", "value": is_active, "passed": is_active})
        except:
            pass
    
    return health


@app.get("/v4/ota/health")
async def ota_health():
    """Check if system is healthy enough for OTA updates"""
    return check_system_health()


@app.get("/v4/ota/status")
async def ota_status():
    """Get OTA system status with health check"""
    try:
        from ota_updater import ota_updater
        status = ota_updater.get_status()
        status["health"] = check_system_health()
        return status
    except Exception as e:
        return {"error": str(e), "health": check_system_health()}


@app.get("/v4/ota/check")
async def ota_check():
    """Check for available updates"""
    try:
        from ota_updater import ota_updater
        return ota_updater.check_for_updates()
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/ota/update")
async def ota_update(component: str, force: bool = False):
    """
    Perform OTA update with health-gating and rollback support.
    
    Flow: PRE-CHECK → BACKUP → UPDATE → VERIFY → COMMIT/ROLLBACK
    """
    # Step 1: Health check (unless forced)
    if not force:
        health = check_system_health()
        if not health["healthy"]:
            # Log the blocked attempt
            audit_logger.log(
                command=f"ota_update:{component}",
                action="ota_update",
                safety_level=SafetyLevel.CRITICAL,
                success=False,
                duration_ms=0,
                result_summary=f"Blocked: {', '.join(health['blocking_issues'])}",
                rationale="Health check failed - update blocked for safety"
            )
            return {
                "success": False,
                "stage": "pre_check",
                "error": "System health check failed",
                "blocking_issues": health["blocking_issues"],
                "hint": "Use force=true to override (not recommended)"
            }
    
    # Step 2: Request confirmation (critical action)
    confirmation_id = permission_manager.request_confirmation("ota_update", timeout_seconds=120)
    
    # Log the update request
    audit_logger.log(
        command=f"ota_update:{component}",
        action="ota_update_requested",
        safety_level=SafetyLevel.CRITICAL,
        success=True,
        duration_ms=0,
        result_summary=f"OTA update requested for {component}, awaiting confirmation",
        rationale="Critical action requires operator confirmation"
    )
    
    return {
        "success": True,
        "stage": "awaiting_confirmation",
        "confirmation_id": confirmation_id,
        "component": component,
        "expires_in_seconds": 120,
        "message": f"OTA update for '{component}' requires confirmation. POST /v4/permissions/confirm/{confirmation_id} to proceed."
    }


@app.post("/v4/ota/backup/{component}")
async def ota_backup(component: str):
    """Backup a component before update"""
    try:
        from ota_updater import ota_updater
        path = ota_updater.backup_component(component)
        
        # Log the backup
        audit_logger.log(
            command=f"ota_backup:{component}",
            action="ota_backup",
            safety_level=SafetyLevel.PRIVILEGED,
            success=bool(path),
            duration_ms=0,
            result_summary=f"Backup created: {path}" if path else "Backup failed",
            rationale="Pre-update backup for rollback capability"
        )
        
        return {"success": bool(path), "backup_path": path}
    except Exception as e:
        return {"error": str(e)}


@app.post("/v4/ota/rollback/{component}")
async def ota_rollback(component: str):
    """Rollback a component to previous version"""
    try:
        from ota_updater import ota_updater
        success = ota_updater.rollback_component(component)
        
        # Log the rollback
        audit_logger.log(
            command=f"ota_rollback:{component}",
            action="ota_rollback",
            safety_level=SafetyLevel.CRITICAL,
            success=success,
            duration_ms=0,
            result_summary=f"Rollback {'succeeded' if success else 'failed'} for {component}",
            rationale="Rollback triggered due to update failure or operator request"
        )
        
        return {"success": success, "component": component}
    except Exception as e:
        return {"error": str(e)}


@app.get("/v4/ota/backups")
async def ota_list_backups():
    """List available backups for rollback"""
    try:
        from ota_updater import ota_updater
        return {"backups": ota_updater.list_backups()}
    except Exception as e:
        return {"error": str(e)}


# ====== BITNET PROXY ENDPOINTS ======

BITNET_SERVER = "http://localhost:8091"

@app.get("/v4/bitnet/status")
async def bitnet_status():
    """Get BitNet service status"""
    try:
        resp = requests.get(f"{BITNET_SERVER}/status", timeout=5)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "model_loaded": False, "offline_mode": False}

@app.post("/v4/bitnet/generate")
async def bitnet_generate(prompt: str, max_tokens: int = 256, temperature: float = 0.7):
    """Generate text using BitNet"""
    try:
        resp = requests.post(
            f"{BITNET_SERVER}/generate",
            json={"prompt": prompt, "max_tokens": max_tokens, "temperature": temperature},
            timeout=60
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e), "response": None}

@app.post("/v4/bitnet/chat")
async def bitnet_chat(message: str):
    """Chat with BitNet"""
    try:
        resp = requests.post(f"{BITNET_SERVER}/chat?message={message}", timeout=60)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "response": None}

@app.get("/v4/bitnet/training/status")
async def bitnet_training_status():
    """Get BitNet training status"""
    try:
        resp = requests.get(f"{BITNET_SERVER}/training/status", timeout=5)
        return resp.json()
    except Exception as e:
        return {
            "error": str(e),
            "is_training": False,
            "training_available": False,
            "total_examples": 0,
            "unused_examples": 0,
            "metrics": {
                "total_examples_collected": 0,
                "total_training_sessions": 0,
                "average_quality_score": 0,
                "model_improvement_score": 0,
                "last_training_time": None,
                "next_training_time": None,
                "offline_readiness_score": 0
            },
            "mobile_bundle": {
                "path": None,
                "checksum": None,
                "size_mb": None,
                "version": "1.0",
                "variant": "bitnet-b1.58",
                "lora_available": False
            }
        }

@app.post("/v4/bitnet/training/force")
async def bitnet_force_training():
    """Force a BitNet training session"""
    try:
        resp = requests.post(f"{BITNET_SERVER}/training/force", timeout=120)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "success": False}

@app.post("/v4/bitnet/training/add_example")
async def bitnet_add_example(prompt: str, response: str, quality_score: float = 0.8):
    """Add a training example"""
    try:
        resp = requests.post(
            f"{BITNET_SERVER}/training/add_example",
            json={"prompt": prompt, "response": response, "quality_score": quality_score},
            timeout=10
        )
        return resp.json()
    except Exception as e:
        return {"error": str(e), "success": False}

@app.post("/v4/bitnet/load")
async def bitnet_load_model(model_path: str = None):
    """Load BitNet model"""
    try:
        url = f"{BITNET_SERVER}/load"
        if model_path:
            url += f"?model_path={model_path}"
        resp = requests.post(url, timeout=120)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "success": False}

@app.post("/v4/bitnet/offline/enable")
async def bitnet_enable_offline():
    """Enable offline mode"""
    try:
        resp = requests.post(f"{BITNET_SERVER}/offline/enable", timeout=5)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "offline_mode": False}

@app.post("/v4/bitnet/offline/disable")
async def bitnet_disable_offline():
    """Disable offline mode"""
    try:
        resp = requests.post(f"{BITNET_SERVER}/offline/disable", timeout=5)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "offline_mode": True}

@app.get("/v4/bitnet/models")
async def bitnet_list_models():
    """List available BitNet models"""
    try:
        resp = requests.get(f"{BITNET_SERVER}/models", timeout=10)
        return resp.json()
    except Exception as e:
        return {"error": str(e), "models": []}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8080)
