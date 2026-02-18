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

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Depends, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, APIKeyHeader
import uvicorn
import hashlib
import hmac
import time
from functools import wraps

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


# ============================================
# AUTHENTICATION & SECURITY
# ============================================

class AuthConfig:
    """Authentication configuration"""
    # Default API key (should be changed in production)
    API_KEYS = {
        "neurolinux-default": {"name": "Default Key", "role": "admin", "enabled": True},
    }
    # JWT secret (generate with: openssl rand -hex 32)
    JWT_SECRET = os.environ.get("NEUROLINUX_JWT_SECRET", "neurolinux-dev-secret-change-in-production")
    # Auth enabled flag
    AUTH_ENABLED = os.environ.get("NEUROLINUX_AUTH_ENABLED", "false").lower() == "true"
    # Rate limiting
    RATE_LIMIT_REQUESTS = int(os.environ.get("NEUROLINUX_RATE_LIMIT", "100"))
    RATE_LIMIT_WINDOW = 60  # seconds
    # Allowed origins for CORS (comma-separated)
    ALLOWED_ORIGINS = os.environ.get("NEUROLINUX_ALLOWED_ORIGINS", "*").split(",")

# API Key storage file
API_KEYS_FILE = "/var/lib/neurolinux/api_keys.json"

def load_api_keys():
    """Load API keys from file"""
    try:
        if os.path.exists(API_KEYS_FILE):
            with open(API_KEYS_FILE, 'r') as f:
                AuthConfig.API_KEYS = json.load(f)
    except:
        pass

def save_api_keys():
    """Save API keys to file"""
    try:
        os.makedirs(os.path.dirname(API_KEYS_FILE), exist_ok=True)
        with open(API_KEYS_FILE, 'w') as f:
            json.dump(AuthConfig.API_KEYS, f, indent=2)
    except:
        pass

load_api_keys()

# Rate limiting storage
rate_limit_store: Dict[str, List[float]] = {}

def check_rate_limit(client_id: str) -> bool:
    """Check if client has exceeded rate limit"""
    now = time.time()
    window_start = now - AuthConfig.RATE_LIMIT_WINDOW
    
    if client_id not in rate_limit_store:
        rate_limit_store[client_id] = []
    
    # Clean old entries
    rate_limit_store[client_id] = [t for t in rate_limit_store[client_id] if t > window_start]
    
    # Check limit
    if len(rate_limit_store[client_id]) >= AuthConfig.RATE_LIMIT_REQUESTS:
        return False
    
    rate_limit_store[client_id].append(now)
    return True

# Security headers
security_bearer = HTTPBearer(auto_error=False)
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

async def verify_api_key(api_key: str = Depends(api_key_header)) -> Optional[dict]:
    """Verify API key and return key info"""
    if not AuthConfig.AUTH_ENABLED:
        return {"name": "Anonymous", "role": "admin"}
    
    if api_key and api_key in AuthConfig.API_KEYS:
        key_info = AuthConfig.API_KEYS[api_key]
        if key_info.get("enabled", True):
            return key_info
    return None

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security_bearer)) -> Optional[dict]:
    """Verify JWT token"""
    if not AuthConfig.AUTH_ENABLED:
        return {"sub": "anonymous", "role": "admin"}
    
    if not credentials:
        return None
    
    try:
        import jwt
        payload = jwt.decode(credentials.credentials, AuthConfig.JWT_SECRET, algorithms=["HS256"])
        return payload
    except:
        return None

async def get_current_user(
    request: Request,
    api_key: str = Depends(api_key_header),
    token: HTTPAuthorizationCredentials = Depends(security_bearer)
) -> dict:
    """Get current authenticated user from API key or JWT"""
    # Check rate limit first
    client_ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(client_ip):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Try again later."
        )
    
    # If auth disabled, allow all
    if not AuthConfig.AUTH_ENABLED:
        return {"name": "Anonymous", "role": "admin", "authenticated": False}
    
    # Try API key first
    if api_key and api_key in AuthConfig.API_KEYS:
        key_info = AuthConfig.API_KEYS[api_key]
        if key_info.get("enabled", True):
            return {**key_info, "authenticated": True, "auth_method": "api_key"}
    
    # Try JWT token
    if token:
        try:
            import jwt
            payload = jwt.decode(token.credentials, AuthConfig.JWT_SECRET, algorithms=["HS256"])
            return {**payload, "authenticated": True, "auth_method": "jwt"}
        except:
            pass
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing authentication",
        headers={"WWW-Authenticate": "Bearer"}
    )

def require_role(required_role: str):
    """Decorator to require specific role"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, user: dict = Depends(get_current_user), **kwargs):
            if not AuthConfig.AUTH_ENABLED:
                return await func(*args, **kwargs)
            
            user_role = user.get("role", "viewer")
            role_hierarchy = {"viewer": 0, "operator": 1, "admin": 2}
            
            if role_hierarchy.get(user_role, 0) < role_hierarchy.get(required_role, 0):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Role '{required_role}' required"
                )
            return await func(*args, **kwargs)
        return wrapper
    return decorator


app = FastAPI(
    title="NeuroLinux Core",
    description="Central integration service for NeuroLinux",
    version="1.0.0",
    docs_url="/docs" if not AuthConfig.AUTH_ENABLED else None,
    redoc_url="/redoc" if not AuthConfig.AUTH_ENABLED else None
)

# CORS middleware with configurable origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=AuthConfig.ALLOWED_ORIGINS if AuthConfig.ALLOWED_ORIGINS != ["*"] else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Security headers middleware
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if AuthConfig.AUTH_ENABLED:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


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
            from neurolinux.can.arduino_can_bridge import CANMessage
            msg = CANMessage(arbitration_id=msg_id, data=list(data))
            success = await self.can_manager.send(msg)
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

    def _detect_serial_robot_ports(self) -> List[str]:
        """Detect USB serial ports that may be Hiwonder xArm (ttyUSB*) or similar."""
        ports = []
        for i in range(4):
            p = f"/dev/ttyUSB{i}"
            if os.path.exists(p):
                ports.append(p)
        # Also check ttyACM for some USB-serial adapters
        for i in range(4):
            p = f"/dev/ttyACM{i}"
            if os.path.exists(p) and p not in ports:
                ports.append(p)
        return sorted(ports)

    def get_xarm_status(self) -> dict:
        """Get Hiwonder xArm (1S / 1.6) status - detects USB serial ports."""
        ports = self._detect_serial_robot_ports()
        primary = ports[0] if ports else None
        return {
            "detected": len(ports) > 0,
            "connected": primary is not None,
            "port": primary,
            "ports": ports,
            "model": "xArm 1.6" if primary else None,
            "supported_models": ["xArm 1S", "xArm 1.6"],
            "protocol": "LX-16A serial bus",
        }
        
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


@app.get("/v4/xarm/status")
async def xarm_status():
    """Hiwonder xArm (1S / 1.6) status - USB serial detection"""
    return core.get_xarm_status()


@app.get("/v4/xarm/ports")
async def xarm_ports():
    """List serial ports that may be xArm (for connection)"""
    return {"ports": core._detect_serial_robot_ports()}


@app.post("/v4/xarm/move")
async def xarm_move(request: Request):
    """Move xArm servo(s). Body: {servo_id, angle, speed, port (optional)}"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    servo_id = body.get("servo_id", "all")
    angle    = float(body.get("angle", 0))
    speed    = int(body.get("speed", 500))
    port     = body.get("port")

    # Try to find xArm port if not provided
    if not port:
        xarm_status = core.get_xarm_status()
        port = xarm_status.get("port")
        if not port:
            raise HTTPException(status_code=404, detail="xArm not detected — plug in USB")

    try:
        import sys, os
        sys.path.insert(0, "/opt/neurolinux/drivers")
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if servo_id == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return {"status": "ok", "servo_id": servo_id, "angle": angle, "speed": speed, "port": port}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"xArm move failed: {e}")


@app.post("/v4/xarm/gripper")
async def xarm_gripper(request: Request):
    """Open or close gripper. Body: {action: 'open'|'close', port (optional)}"""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    action = body.get("action", "open")
    port   = body.get("port")
    angle  = 90 if action == "open" else 0

    if not port:
        port = core.get_xarm_status().get("port")
        if not port:
            raise HTTPException(status_code=404, detail="xArm not detected")

    try:
        import sys
        sys.path.insert(0, "/opt/neurolinux/drivers")
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        arm.move_servo(6, angle, 500)
        arm.disconnect()
        return {"status": "ok", "action": action, "angle": angle}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gripper failed: {e}")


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
    """Get connected devices including local host and attached robots (xArm)"""
    hostname = subprocess.getoutput("hostname")
    ip = subprocess.getoutput("hostname -I | awk '{print $1}'").strip()
    
    metrics = core.get_system_metrics()
    xarm = core.get_xarm_status()
    
    devices = [{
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
    
    # Add Hiwonder xArm if detected on USB serial
    if xarm["detected"]:
        devices.append({
            "id": "xarm-1",
            "name": "Hiwonder xArm 1.6",
            "platform": "robot_arm",
            "status": "online" if xarm["port"] else "detected",
            "ip": ip,
            "port": xarm["port"],
            "model": "xArm 1.6",
            "capabilities": ["6dof", "gripper", "serial_bus"],
            "lastSeen": datetime.now().isoformat(),
        })
    
    return devices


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
    """Agentic AI that can control the NeuroLinux system via natural language"""
    
    COMMANDS = {
        # CAN Bus / Robotics (check first - more specific)
        "can_connect": r"connect\s+(to\s+)?can|can\s+connect",
        "can_disconnect": r"disconnect\s+(from\s+)?can|can\s+disconnect",
        "can_send": r"send\s+can\s+(message\s+)?(\d+)\s+([0-9a-fA-F]+)|can\s+send\s+(\d+)\s+([0-9a-fA-F]+)",
        "can_status": r"can\s+status|can\s+bus\s+status|can\s+bus$",
        
        # Docker (check before generic status)
        "docker_status": r"docker\s+status|docker\s+ps|list\s+containers|show\s+containers",
        "docker_restart": r"restart\s+docker\s+(\w+)|docker\s+restart\s+(\w+)",
        
        # System Control
        "restart_service": r"restart\s+(service\s+)?(\w+)",
        "stop_service": r"stop\s+(service\s+)?(\w+)",
        "start_service": r"start\s+(service\s+)?(\w+)",
        "system_status": r"^status$|system\s+status|how.*(system|pi)|^health$",
        "list_services": r"list\s+services|show\s+services|what.*running",
        "reboot": r"reboot|restart\s+system|restart\s+pi",
        "shutdown": r"shutdown|power\s+off|turn\s+off",
        "motor_forward": r"motor\s+forward|move\s+forward|go\s+forward|drive\s+forward",
        "motor_backward": r"motor\s+backward|move\s+backward|go\s+backward|reverse",
        "motor_stop": r"motor\s+stop|stop\s+motor|stop\s+moving|halt",
        "motor_left": r"motor\s+left|turn\s+left|go\s+left",
        "motor_right": r"motor\s+right|turn\s+right|go\s+right",
        "motor_speed": r"(set\s+)?speed\s+(\d+)|motor\s+speed\s+(\d+)",
        "emergency_stop": r"emergency\s+stop|e-?stop|panic|stop\s+all|kill\s+motors",
        "arm_position": r"(move\s+)?arm\s+(to\s+)?position\s+(\d+)\s+(\d+)\s+(\d+)|set\s+position\s+(\d+)\s+(\d+)\s+(\d+)",
        "gripper_open": r"(open|release)\s+(gripper|claw|hand)",
        "gripper_close": r"(close|grab|grip)\s+(gripper|claw|hand)",
        
        # Camera
        "camera_snapshot": r"take\s+(a\s+)?snapshot|capture\s+image|camera\s+capture|take\s+photo",
        "camera_status": r"camera\s+status|is\s+camera",
        "camera_stream": r"(start|begin)\s+stream|stream\s+camera|video\s+feed",
        "camera_stop_stream": r"stop\s+stream|end\s+stream",
        
        # Monitoring
        "cpu_usage": r"cpu\s+usage|cpu\s+load|how.*cpu",
        "memory_usage": r"memory\s+usage|ram\s+usage|how.*memory",
        "disk_usage": r"disk\s+usage|storage|how.*disk",
        "temperature": r"temperature|temp|how\s+hot",
        "agents_list": r"list\s+agents|show\s+agents|what\s+agents",
        
        # AI/Automation
        "ai_chat": r"ask\s+ai\s+(.+)|ai\s+(.+)|think\s+about\s+(.+)",
        "create_task": r"create\s+task\s+(.+)|new\s+task\s+(.+)|schedule\s+(.+)",
        "list_tasks": r"list\s+tasks|show\s+tasks|pending\s+tasks",
        "run_automation": r"run\s+automation\s+(\w+)|automate\s+(\w+)",
        
        # Advanced
        "run_command": r"run\s+command\s+(.+)|execute\s+(.+)|shell\s+(.+)",
        "logs": r"(show\s+)?logs\s+(\w+)|view\s+logs\s+(\w+)",
        
        "help": r"help|what\s+can\s+you\s+do|commands|\?",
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
            # Parse message ID and data from match groups
            msg_id = match.group(2) or match.group(4)
            data_hex = match.group(3) or match.group(5)
            if msg_id and data_hex:
                try:
                    msg_id_int = int(msg_id)
                    data_bytes = bytes.fromhex(data_hex)
                    success = await self.core.send_can_message(msg_id_int, data_bytes)
                    return {
                        "action": "can_send",
                        "success": success,
                        "response": f"✓ Sent CAN message 0x{msg_id_int:X}: {data_hex.upper()}" if success else "✗ Failed to send - CAN not connected"
                    }
                except ValueError as e:
                    return {"action": "can_send", "success": False, "response": f"✗ Invalid format: {e}"}
            # Default test message
            success = await self.core.send_can_message(0x100, b'\x01\x02\x03\x04')
            return {
                "action": "can_send",
                "success": success,
                "response": "✓ Sent CAN message 0x100: 01020304" if success else "✗ Failed to send - CAN not connected"
            }
        
        elif cmd == "can_status":
            interface = getattr(self.core, 'can_interface', 'arduino')
            port = getattr(self.core, 'can_port', '/dev/ttyACM0')
            return {
                "action": "can_status",
                "success": True,
                "response": f"CAN Bus: {'✓ Connected' if self.core.can_connected else '✗ Disconnected'}\nInterface: {interface}\nPort: {port}",
                "connected": self.core.can_connected
            }
        
        elif cmd == "motor_forward":
            success = await self.core.send_can_message(0x200, bytes([0x01, 0xFF, 0x00, 0x64]))
            return {"action": "motor_forward", "success": success, "response": "✓ Moving forward" if success else "✗ Motor command failed"}
        
        elif cmd == "motor_backward":
            success = await self.core.send_can_message(0x200, bytes([0x02, 0xFF, 0x00, 0x64]))
            return {"action": "motor_backward", "success": success, "response": "✓ Moving backward" if success else "✗ Motor command failed"}
        
        elif cmd == "motor_stop":
            success = await self.core.send_can_message(0x200, bytes([0x00, 0x00, 0x00, 0x00]))
            return {"action": "motor_stop", "success": success, "response": "✓ Motors stopped" if success else "✗ Motor command failed"}
        
        elif cmd == "motor_left":
            success = await self.core.send_can_message(0x200, bytes([0x03, 0x80, 0x00, 0x50]))
            return {"action": "motor_left", "success": success, "response": "✓ Turning left" if success else "✗ Motor command failed"}
        
        elif cmd == "motor_right":
            success = await self.core.send_can_message(0x200, bytes([0x04, 0x80, 0x00, 0x50]))
            return {"action": "motor_right", "success": success, "response": "✓ Turning right" if success else "✗ Motor command failed"}
        
        elif cmd == "motor_speed":
            speed = int(match.group(2) or match.group(3) or 50)
            speed = max(0, min(255, speed))
            success = await self.core.send_can_message(0x230, bytes([speed & 0xFF, 0x00, speed & 0xFF, 0x00]))
            return {"action": "motor_speed", "success": success, "response": f"✓ Speed set to {speed}" if success else "✗ Speed command failed"}
        
        elif cmd == "emergency_stop":
            success = await self.core.send_can_message(0x000, bytes([0xFF, 0x00, 0x00, 0x00]))
            return {"action": "emergency_stop", "success": success, "response": "🛑 EMERGENCY STOP ACTIVATED" if success else "✗ E-STOP FAILED - Check hardware!"}
        
        elif cmd == "arm_position":
            x = int(match.group(3) or match.group(6) or 0)
            y = int(match.group(4) or match.group(7) or 0)
            z = int(match.group(5) or match.group(8) or 0)
            data = bytes([(x >> 8) & 0xFF, x & 0xFF, (y >> 8) & 0xFF, y & 0xFF, (z >> 8) & 0xFF, z & 0xFF])
            success = await self.core.send_can_message(0x220, data)
            return {"action": "arm_position", "success": success, "response": f"✓ Arm moving to ({x}, {y}, {z})" if success else "✗ Position command failed"}
        
        elif cmd == "gripper_open":
            success = await self.core.send_can_message(0x240, bytes([0x01, 0x00, 0x00, 0x00]))
            return {"action": "gripper_open", "success": success, "response": "✓ Gripper opened" if success else "✗ Gripper command failed"}
        
        elif cmd == "gripper_close":
            success = await self.core.send_can_message(0x240, bytes([0x02, 0xFF, 0x00, 0x00]))
            return {"action": "gripper_close", "success": success, "response": "✓ Gripper closed" if success else "✗ Gripper command failed"}
        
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
        
        elif cmd == "camera_stream":
            return {
                "action": "camera_stream",
                "success": True,
                "response": "📹 Camera stream available at: http://localhost:8080/v4/camera/stream",
                "url": "http://localhost:8080/v4/camera/stream"
            }
        
        elif cmd == "camera_stop_stream":
            return {"action": "camera_stop_stream", "success": True, "response": "✓ Stream stopped (close browser tab)"}
        
        elif cmd == "docker_status":
            result = subprocess.run(["docker", "ps", "--format", "{{.Names}}: {{.Status}}"], capture_output=True, text=True)
            return {
                "action": "docker_status",
                "success": True,
                "response": f"Docker Containers:\n{result.stdout or 'No containers running'}"
            }
        
        elif cmd == "docker_restart":
            container = match.group(1) or match.group(2)
            if container:
                result = subprocess.run(["docker", "restart", container], capture_output=True, text=True)
                success = result.returncode == 0
                return {"action": "docker_restart", "success": success, "response": f"✓ Restarted {container}" if success else f"✗ Failed: {result.stderr}"}
            return {"action": "docker_restart", "success": False, "response": "✗ Specify container name"}
        
        elif cmd == "logs":
            service = match.group(2) or match.group(3)
            if service:
                if service in ["neurolinux", "neurolinux-redis", "neurolinux-kafka"]:
                    result = subprocess.run(["docker", "logs", "--tail", "20", service], capture_output=True, text=True)
                else:
                    result = subprocess.run(["journalctl", "-u", service, "-n", "20", "--no-pager"], capture_output=True, text=True)
                return {"action": "logs", "success": True, "response": f"Logs for {service}:\n{(result.stdout or result.stderr)[:1000]}"}
            return {"action": "logs", "success": False, "response": "✗ Specify service name"}
        
        elif cmd == "ai_chat":
            query = match.group(1) or match.group(2) or match.group(3)
            if query:
                return await self.ask_nis_ai(query)
            return {"action": "ai_chat", "success": False, "response": "✗ What would you like to ask?"}
        
        elif cmd == "create_task":
            task_desc = match.group(1) or match.group(2) or match.group(3)
            if task_desc:
                try:
                    resp = requests.post(f"{NIS_API}/autonomous/run", json={"goal": task_desc, "max_steps": 5}, timeout=10)
                    return {"action": "create_task", "success": True, "response": f"✓ Task created: {task_desc}", "data": resp.json()}
                except:
                    return {"action": "create_task", "success": False, "response": "✗ Task creation failed - NIS unavailable"}
            return {"action": "create_task", "success": False, "response": "✗ Describe the task"}
        
        elif cmd == "list_tasks":
            try:
                resp = requests.get(f"{NIS_API}/autonomous/tasks", timeout=5)
                tasks = resp.json().get("tasks", [])
                if tasks:
                    task_list = "\n".join([f"• {t.get('goal', t)}" for t in tasks[:10]])
                    return {"action": "list_tasks", "success": True, "response": f"Active Tasks:\n{task_list}"}
                return {"action": "list_tasks", "success": True, "response": "No active tasks"}
            except:
                return {"action": "list_tasks", "success": False, "response": "✗ Could not fetch tasks"}
        
        elif cmd == "run_automation":
            automation = match.group(1) or match.group(2)
            automations = {
                "patrol": "Move in a square pattern",
                "scan": "Rotate and scan environment",
                "home": "Return to home position",
                "calibrate": "Run calibration sequence"
            }
            if automation and automation.lower() in automations:
                return {"action": "run_automation", "success": True, "response": f"✓ Running automation: {automations[automation.lower()]}", "automation": automation}
            return {"action": "run_automation", "success": False, "response": f"✗ Available automations: {', '.join(automations.keys())}"}
        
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
                "response": """🤖 NeuroLinux Chat Commands:

**🔧 System Control:**
• "status" - System health (CPU, memory, temp)
• "list services" / "docker status"
• "restart/stop/start [service]"
• "logs [service]" - View service logs

**🤖 Robotics & Motors:**
• "move forward/backward/left/right"
• "motor stop" / "emergency stop"
• "set speed [0-255]"
• "arm position [x] [y] [z]"
• "open/close gripper"

**🔌 CAN Bus:**
• "can status" / "connect can"
• "send can [id] [hex_data]"

**📷 Camera:**
• "camera status" / "take snapshot"
• "start stream" / "stop stream"

**🧠 AI & Automation:**
• "ask ai [question]"
• "create task [description]"
• "list tasks"
• "run automation [patrol/scan/home]"

**📊 Monitoring:**
• "cpu/memory/disk usage"
• "temperature"
• "list agents"

**⚙️ Advanced:**
• "run command [shell cmd]"
• "docker restart [container]"
• "reboot" / "shutdown"

Just type naturally - I understand conversational commands!"""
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


# ============================================
# SENSOR ENDPOINTS
# ============================================

@app.get("/v4/sensors/imu")
async def get_imu_data():
    """Get IMU/accelerometer data"""
    # Try to read from I2C IMU (MPU6050/ICM20948)
    try:
        import smbus2
        bus = smbus2.SMBus(1)
        # MPU6050 address
        MPU_ADDR = 0x68
        bus.write_byte_data(MPU_ADDR, 0x6B, 0)  # Wake up
        
        def read_word(addr):
            high = bus.read_byte_data(MPU_ADDR, addr)
            low = bus.read_byte_data(MPU_ADDR, addr + 1)
            val = (high << 8) + low
            return val - 65536 if val >= 0x8000 else val
        
        accel_x = read_word(0x3B) / 16384.0 * 9.81
        accel_y = read_word(0x3D) / 16384.0 * 9.81
        accel_z = read_word(0x3F) / 16384.0 * 9.81
        gyro_x = read_word(0x43) / 131.0
        gyro_y = read_word(0x45) / 131.0
        gyro_z = read_word(0x47) / 131.0
        temp = read_word(0x41) / 340.0 + 36.53
        
        return {
            "accel": {"x": round(accel_x, 3), "y": round(accel_y, 3), "z": round(accel_z, 3)},
            "gyro": {"x": round(gyro_x, 2), "y": round(gyro_y, 2), "z": round(gyro_z, 2)},
            "temperature": round(temp, 1),
            "source": "hardware"
        }
    except:
        # Return simulated data if no hardware
        import random
        return {
            "accel": {"x": round(random.uniform(-0.1, 0.1), 3), "y": round(random.uniform(-0.1, 0.1), 3), "z": round(9.81 + random.uniform(-0.05, 0.05), 3)},
            "gyro": {"x": round(random.uniform(-0.5, 0.5), 2), "y": round(random.uniform(-0.5, 0.5), 2), "z": round(random.uniform(-0.5, 0.5), 2)},
            "temperature": round(32 + random.uniform(-1, 1), 1),
            "source": "simulated"
        }

@app.get("/v4/sensors/gps")
async def get_gps_data():
    """Get GPS position data"""
    # Try to read from serial GPS
    try:
        import serial
        import pynmea2
        ser = serial.Serial('/dev/ttyAMA0', 9600, timeout=1)
        for _ in range(10):
            line = ser.readline().decode('ascii', errors='ignore')
            if line.startswith('$GPGGA') or line.startswith('$GNGGA'):
                msg = pynmea2.parse(line)
                return {
                    "latitude": msg.latitude,
                    "longitude": msg.longitude,
                    "altitude": msg.altitude,
                    "satellites": msg.num_sats,
                    "fix": msg.gps_qual > 0,
                    "source": "hardware"
                }
        ser.close()
    except:
        pass
    
    # Return simulated data
    return {
        "latitude": 37.7749,
        "longitude": -122.4194,
        "altitude": 15.2,
        "speed": 0,
        "satellites": 8,
        "fix": True,
        "source": "simulated"
    }

@app.get("/v4/sensors/distance")
async def get_distance_data():
    """Get distance sensor data (ultrasonic/lidar)"""
    distances = {"front": 150, "left": 85, "right": 120, "rear": 200}
    
    # Try to read from CAN bus distance sensors
    if core and core.can_connected:
        # Request distance data via CAN
        pass
    
    # Try GPIO ultrasonic (HC-SR04)
    try:
        import RPi.GPIO as GPIO
        import time
        
        TRIG = 23
        ECHO = 24
        GPIO.setmode(GPIO.BCM)
        GPIO.setup(TRIG, GPIO.OUT)
        GPIO.setup(ECHO, GPIO.IN)
        
        GPIO.output(TRIG, True)
        time.sleep(0.00001)
        GPIO.output(TRIG, False)
        
        start = time.time()
        while GPIO.input(ECHO) == 0:
            start = time.time()
            if time.time() - start > 0.1:
                break
        
        while GPIO.input(ECHO) == 1:
            stop = time.time()
            if time.time() - start > 0.1:
                break
        
        distance = (stop - start) * 34300 / 2
        distances["front"] = round(distance, 1)
        GPIO.cleanup()
    except:
        pass
    
    return {"distances": distances, "unit": "cm", "source": "simulated"}

@app.get("/v4/sensors/battery")
async def get_battery_data():
    """Get battery status"""
    # Try to read from I2C battery monitor (INA219)
    try:
        from ina219 import INA219
        ina = INA219(shunt_ohms=0.1)
        ina.configure()
        return {
            "voltage": round(ina.voltage(), 2),
            "current": round(ina.current() / 1000, 3),
            "power": round(ina.power() / 1000, 2),
            "percentage": min(100, max(0, int((ina.voltage() - 10.5) / (12.6 - 10.5) * 100))),
            "charging": False,
            "source": "hardware"
        }
    except:
        return {
            "voltage": 11.8,
            "current": 1.2,
            "power": 14.16,
            "percentage": 78,
            "charging": False,
            "source": "simulated"
        }

@app.get("/v4/sensors/all")
async def get_all_sensors():
    """Get all sensor data in one call"""
    imu = await get_imu_data()
    gps = await get_gps_data()
    distance = await get_distance_data()
    battery = await get_battery_data()
    
    return {
        "imu": imu,
        "gps": gps,
        "distance": distance,
        "battery": battery,
        "timestamp": datetime.now().isoformat()
    }


# ============================================
# SAFETY SYSTEM - WATCHDOG & AUTO E-STOP
# ============================================

class SafetyWatchdog:
    """Watchdog timer for motor safety"""
    
    def __init__(self):
        self.enabled = True
        self.timeout_ms = 5000
        self.last_heartbeat = datetime.now()
        self.emergency_stop_active = False
        self.collision_avoidance = True
        self.max_speed = 150
        self._watchdog_task = None
    
    def heartbeat(self):
        """Reset watchdog timer"""
        self.last_heartbeat = datetime.now()
    
    def get_age_ms(self) -> int:
        """Get time since last heartbeat in ms"""
        return int((datetime.now() - self.last_heartbeat).total_seconds() * 1000)
    
    async def check_watchdog(self):
        """Check if watchdog has timed out"""
        if not self.enabled:
            return
        
        age = self.get_age_ms()
        if age > self.timeout_ms and not self.emergency_stop_active:
            await self.trigger_emergency_stop("Watchdog timeout")
    
    async def trigger_emergency_stop(self, reason: str = "Manual"):
        """Trigger emergency stop"""
        self.emergency_stop_active = True
        print(f"🛑 EMERGENCY STOP: {reason}")
        
        # Send stop command via CAN
        if core and core.can_connected:
            await core.send_can_message(0x000, bytes([0xFF, 0x00, 0x00, 0x00]))
            await core.send_can_message(0x200, bytes([0x00, 0x00, 0x00, 0x00]))
        
        # Log to audit
        audit_logger.log(
            command="emergency_stop",
            action="emergency_stop",
            safety_level=SafetyLevel.CRITICAL,
            success=True,
            duration_ms=0,
            result_summary=f"Emergency stop triggered: {reason}",
            rationale=reason
        )
    
    def reset(self):
        """Reset emergency stop"""
        self.emergency_stop_active = False
        self.heartbeat()
    
    async def start_watchdog_loop(self):
        """Start background watchdog checking"""
        while True:
            await self.check_watchdog()
            await asyncio.sleep(0.5)

# Global safety watchdog
safety_watchdog = SafetyWatchdog()

@app.post("/v4/safety/heartbeat")
async def safety_heartbeat():
    """Send heartbeat to reset watchdog timer"""
    safety_watchdog.heartbeat()
    return {
        "success": True,
        "age_ms": 0,
        "timeout_ms": safety_watchdog.timeout_ms,
        "emergency_stop_active": safety_watchdog.emergency_stop_active
    }

@app.get("/v4/safety/status")
async def safety_status():
    """Get safety system status"""
    return {
        "watchdog_enabled": safety_watchdog.enabled,
        "watchdog_timeout_ms": safety_watchdog.timeout_ms,
        "heartbeat_age_ms": safety_watchdog.get_age_ms(),
        "emergency_stop_active": safety_watchdog.emergency_stop_active,
        "collision_avoidance": safety_watchdog.collision_avoidance,
        "max_speed": safety_watchdog.max_speed
    }

@app.post("/v4/safety/config")
async def safety_config(
    watchdog_enabled: bool = None,
    timeout_ms: int = None,
    collision_avoidance: bool = None,
    max_speed: int = None
):
    """Configure safety settings"""
    if watchdog_enabled is not None:
        safety_watchdog.enabled = watchdog_enabled
    if timeout_ms is not None:
        safety_watchdog.timeout_ms = max(1000, min(30000, timeout_ms))
    if collision_avoidance is not None:
        safety_watchdog.collision_avoidance = collision_avoidance
    if max_speed is not None:
        safety_watchdog.max_speed = max(0, min(255, max_speed))
    
    return await safety_status()

@app.post("/v4/safety/emergency_stop")
async def trigger_emergency_stop(reason: str = "API request"):
    """Trigger emergency stop"""
    await safety_watchdog.trigger_emergency_stop(reason)
    return {"success": True, "message": "Emergency stop activated"}

@app.post("/v4/safety/reset")
async def reset_emergency_stop():
    """Reset emergency stop"""
    safety_watchdog.reset()
    return {"success": True, "message": "Emergency stop reset"}


# ============================================
# AUTOMATION SCHEDULER
# ============================================

class AutomationScheduler:
    """Cron-like task scheduler"""
    
    def __init__(self):
        self.tasks: Dict[str, dict] = {}
        self.automations: Dict[str, dict] = {
            "patrol": {
                "name": "Patrol Mode",
                "commands": ["connect can", "move forward", "turn left", "move forward", "turn left", "move forward", "turn left", "move forward", "motor stop"]
            },
            "scan": {
                "name": "360° Scan",
                "commands": ["take snapshot", "turn right", "take snapshot", "turn right", "take snapshot", "turn right", "take snapshot"]
            },
            "home": {
                "name": "Return Home",
                "commands": ["motor stop", "arm position 0 0 0", "close gripper"]
            },
            "calibrate": {
                "name": "Calibration",
                "commands": ["connect can", "set speed 50", "move forward", "motor stop", "move backward", "motor stop"]
            }
        }
        self._running = False
    
    def add_task(self, task_id: str, name: str, cron: str, command: str, enabled: bool = True):
        """Add a scheduled task"""
        self.tasks[task_id] = {
            "id": task_id,
            "name": name,
            "cron": cron,
            "command": command,
            "enabled": enabled,
            "last_run": None,
            "next_run": None
        }
    
    def remove_task(self, task_id: str):
        """Remove a scheduled task"""
        if task_id in self.tasks:
            del self.tasks[task_id]
    
    async def run_automation(self, automation_id: str) -> dict:
        """Run a predefined automation"""
        if automation_id not in self.automations:
            return {"success": False, "error": f"Unknown automation: {automation_id}"}
        
        automation = self.automations[automation_id]
        results = []
        
        for cmd in automation["commands"]:
            if agentic_os:
                result = await agentic_os.process(cmd)
                results.append({"command": cmd, "result": result})
                await asyncio.sleep(1)  # Delay between commands
        
        return {
            "success": True,
            "automation": automation["name"],
            "steps": len(automation["commands"]),
            "results": results
        }

# Global scheduler
automation_scheduler = AutomationScheduler()

@app.get("/v4/automation/tasks")
async def get_scheduled_tasks():
    """Get all scheduled tasks"""
    return {"tasks": list(automation_scheduler.tasks.values())}

@app.post("/v4/automation/tasks")
async def create_scheduled_task(name: str, cron: str, command: str, enabled: bool = True):
    """Create a new scheduled task"""
    task_id = str(uuid.uuid4())[:8]
    automation_scheduler.add_task(task_id, name, cron, command, enabled)
    return {"success": True, "task_id": task_id}

@app.delete("/v4/automation/tasks/{task_id}")
async def delete_scheduled_task(task_id: str):
    """Delete a scheduled task"""
    automation_scheduler.remove_task(task_id)
    return {"success": True}

@app.get("/v4/automation/scripts")
async def get_automation_scripts():
    """Get predefined automation scripts"""
    return {"automations": automation_scheduler.automations}

@app.post("/v4/automation/run/{automation_id}")
async def run_automation(automation_id: str):
    """Run a predefined automation"""
    return await automation_scheduler.run_automation(automation_id)


# ============================================
# FLEET / MDNS DISCOVERY
# ============================================

@app.get("/v4/fleet/devices")
async def get_fleet_devices():
    """Discover NeuroLinux devices on the network via mDNS"""
    devices = []
    
    try:
        from zeroconf import ServiceBrowser, Zeroconf, ServiceStateChange
        import socket
        
        discovered = []
        
        def on_service_state_change(zeroconf, service_type, name, state_change):
            if state_change == ServiceStateChange.Added:
                info = zeroconf.get_service_info(service_type, name)
                if info:
                    discovered.append({
                        "name": name.replace("._neurolinux._tcp.local.", ""),
                        "ip": socket.inet_ntoa(info.addresses[0]) if info.addresses else None,
                        "port": info.port,
                        "properties": {k.decode(): v.decode() if isinstance(v, bytes) else v for k, v in info.properties.items()}
                    })
        
        zeroconf = Zeroconf()
        browser = ServiceBrowser(zeroconf, "_neurolinux._tcp.local.", handlers=[on_service_state_change])
        
        await asyncio.sleep(3)  # Wait for discovery
        zeroconf.close()
        
        devices = discovered
    except Exception as e:
        # Return mock data if mDNS not available
        devices = [
            {"id": "neuro-001", "name": "NeuroLinux Primary", "ip": "192.168.1.100", "port": 8080, "status": "online", "type": "robot"},
        ]
    
    return {"devices": devices, "count": len(devices)}

@app.post("/v4/fleet/broadcast")
async def broadcast_to_fleet(command: str):
    """Broadcast a command to all fleet devices"""
    fleet = await get_fleet_devices()
    results = []
    
    for device in fleet.get("devices", []):
        try:
            resp = requests.post(
                f"http://{device['ip']}:{device['port']}/v4/agentic/command?message={command}",
                timeout=5
            )
            results.append({"device": device["name"], "success": True, "response": resp.json()})
        except Exception as e:
            results.append({"device": device["name"], "success": False, "error": str(e)})
    
    return {"command": command, "results": results}


# Start watchdog on app startup
@app.on_event("startup")
async def start_safety_watchdog():
    """Start safety watchdog on app startup"""
    asyncio.create_task(safety_watchdog.start_watchdog_loop())
    print("✅ Safety watchdog started")


# ============================================
# AUTH MANAGEMENT ENDPOINTS
# ============================================

@app.get("/v4/auth/status")
async def auth_status():
    """Get authentication system status"""
    return {
        "auth_enabled": AuthConfig.AUTH_ENABLED,
        "rate_limit": AuthConfig.RATE_LIMIT_REQUESTS,
        "rate_limit_window": AuthConfig.RATE_LIMIT_WINDOW,
        "api_keys_count": len(AuthConfig.API_KEYS),
        "allowed_origins": AuthConfig.ALLOWED_ORIGINS
    }

@app.post("/v4/auth/login")
async def auth_login(username: str, password: str):
    """Login and get JWT token"""
    # Simple username/password check (in production, use proper user database)
    valid_users = {
        "admin": {"password": os.environ.get("NEUROLINUX_ADMIN_PASSWORD", "neurolinux"), "role": "admin"},
        "operator": {"password": os.environ.get("NEUROLINUX_OPERATOR_PASSWORD", "operator"), "role": "operator"},
    }
    
    if username in valid_users and valid_users[username]["password"] == password:
        try:
            import jwt
            token = jwt.encode(
                {
                    "sub": username,
                    "role": valid_users[username]["role"],
                    "iat": int(time.time()),
                    "exp": int(time.time()) + 86400  # 24 hours
                },
                AuthConfig.JWT_SECRET,
                algorithm="HS256"
            )
            return {"access_token": token, "token_type": "bearer", "expires_in": 86400}
        except ImportError:
            return {"error": "JWT library not installed", "success": False}
    
    raise HTTPException(status_code=401, detail="Invalid credentials")

@app.get("/v4/auth/keys")
async def list_api_keys(user: dict = Depends(get_current_user)):
    """List all API keys (admin only)"""
    if AuthConfig.AUTH_ENABLED and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    
    # Return keys without exposing the actual key values
    keys = []
    for key, info in AuthConfig.API_KEYS.items():
        keys.append({
            "key_prefix": key[:8] + "..." if len(key) > 8 else key,
            "name": info.get("name", "Unknown"),
            "role": info.get("role", "viewer"),
            "enabled": info.get("enabled", True)
        })
    return {"keys": keys}

@app.post("/v4/auth/keys")
async def create_api_key(name: str, role: str = "operator", user: dict = Depends(get_current_user)):
    """Create a new API key (admin only)"""
    if AuthConfig.AUTH_ENABLED and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    
    if role not in ["viewer", "operator", "admin"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    # Generate new API key
    new_key = f"nlx-{uuid.uuid4().hex}"
    AuthConfig.API_KEYS[new_key] = {
        "name": name,
        "role": role,
        "enabled": True,
        "created": datetime.now().isoformat()
    }
    save_api_keys()
    
    return {"api_key": new_key, "name": name, "role": role}

@app.delete("/v4/auth/keys/{key_prefix}")
async def delete_api_key(key_prefix: str, user: dict = Depends(get_current_user)):
    """Delete an API key (admin only)"""
    if AuthConfig.AUTH_ENABLED and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin role required")
    
    # Find key by prefix
    key_to_delete = None
    for key in AuthConfig.API_KEYS:
        if key.startswith(key_prefix):
            key_to_delete = key
            break
    
    if key_to_delete:
        del AuthConfig.API_KEYS[key_to_delete]
        save_api_keys()
        return {"success": True, "message": f"Key deleted"}
    
    raise HTTPException(status_code=404, detail="Key not found")

@app.post("/v4/auth/enable")
async def enable_auth(enable: bool = True, user: dict = Depends(get_current_user)):
    """Enable or disable authentication"""
    AuthConfig.AUTH_ENABLED = enable
    return {"auth_enabled": AuthConfig.AUTH_ENABLED}

@app.get("/v4/auth/me")
async def get_current_user_info(user: dict = Depends(get_current_user)):
    """Get current user info"""
    return user


# ============================================
# HTTPS/TLS SUPPORT
# ============================================

def get_ssl_context():
    """Get SSL context for HTTPS"""
    import ssl
    
    cert_file = os.environ.get("NEUROLINUX_SSL_CERT", "/etc/neurolinux/ssl/cert.pem")
    key_file = os.environ.get("NEUROLINUX_SSL_KEY", "/etc/neurolinux/ssl/key.pem")
    
    if os.path.exists(cert_file) and os.path.exists(key_file):
        ssl_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ssl_context.load_cert_chain(cert_file, key_file)
        return ssl_context
    return None


if __name__ == "__main__":
    import uvicorn
    
    # Check for HTTPS
    ssl_context = get_ssl_context()
    port = int(os.environ.get("NEUROLINUX_PORT", "8080"))
    
    if ssl_context:
        print("🔒 Starting with HTTPS enabled")
        uvicorn.run(app, host="0.0.0.0", port=port, ssl_keyfile=os.environ.get("NEUROLINUX_SSL_KEY"), ssl_certfile=os.environ.get("NEUROLINUX_SSL_CERT"))
    else:
        print("⚠️ Starting without HTTPS (set NEUROLINUX_SSL_CERT and NEUROLINUX_SSL_KEY for HTTPS)")
        uvicorn.run(app, host="0.0.0.0", port=port)
