#!/usr/bin/env python3
"""
NeuroLinux Agent Gateway v2.1
OpenClaw-style with:
  - picamera2 MJPEG live stream (/camera/stream)
  - WebSocket camera frames (pushed on /ws every 2s)
  - Cosmos vision pipeline with real frames
  - Ollama offline LLM (qwen2.5:0.5b)
  - Robotics knowledge base (zero-dep offline)
  - SKILL.md registry
  - Session transcripts (JSONL)
  - A2UI WebSocket event bus
"""
import asyncio
import base64
import json
import logging
import os
import pathlib
import subprocess
import sys
import time
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Set

sys.path.insert(0, "/opt/neurolinux/drivers")
sys.path.insert(0, "/opt/neurolinux")

import httpx
import uvicorn
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware

# ── Config ────────────────────────────────────────────────────────────────────
NIS_URL    = os.environ.get("NIS_PROTOCOL_URL", "http://192.168.1.160:8000")
NEURO_HOME = pathlib.Path("/opt/neurolinux")
SKILLS_DIR = NEURO_HOME / "skills"
SESSIONS_DIR = NEURO_HOME / "sessions"
STATIC_DIR = NEURO_HOME / "static"
VERSION    = "0.8.0"

for d in [SESSIONS_DIR, STATIC_DIR, NEURO_HOME / "data"]:
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("neurolinux-agent")

# ── Import local modules ──────────────────────────────────────────────────────
try:
    from camera_service import capture_b64, capture_jpeg, mjpeg_generator, open_camera, get_camera_info
    open_camera()  # Pre-open on startup
    CAMERA_OK = True
    log.info("Camera module loaded")
except Exception as e:
    log.warning(f"Camera module unavailable: {e}")
    CAMERA_OK = False
    def capture_b64(quality=80): return None
    def capture_jpeg(quality=80): return None
    def mjpeg_generator(fps=15): return iter([])
    def get_camera_info(): return {"available": False, "type": "none"}

try:
    from offline_llm import offline_chat, pull_model_if_needed, get_offline_status
    OFFLINE_LLM_OK = True
    log.info("Offline LLM module loaded")
except Exception as e:
    log.warning(f"Offline LLM unavailable: {e}")
    OFFLINE_LLM_OK = False
    async def offline_chat(p, s=None): return None
    async def pull_model_if_needed(): return False
    def get_offline_status(): return {"ollama_installed": False, "model_ready": False}

try:
    import cosmos_cookoff
    COOKOFF_OK = True
    log.info("Cosmos Cookoff module loaded")
except Exception as e:
    log.warning(f"Cosmos Cookoff unavailable: {e}")
    COOKOFF_OK = False

try:
    from agentic_can_controller import AgenticCANController, MotorControlMode
    _can_ctrl = AgenticCANController()
    CAN_OK = True
    log.info("Agentic CAN controller loaded")
except Exception as e:
    log.warning(f"Agentic CAN unavailable: {e}")
    CAN_OK = False
    _can_ctrl = None

try:
    import redis as _redis_mod
    _redis_client = _redis_mod.Redis(host='127.0.0.1', port=6379, decode_responses=True, socket_connect_timeout=2)
    _redis_client.ping()
    REDIS_OK = True
    log.info("Redis connected")
except Exception as e:
    log.warning(f"Redis unavailable: {e}")
    REDIS_OK = False
    _redis_client = None

# ── YOLO Vision Agent client (vision_agent.py :8001) ─────────────────────────
VISION_AGENT_URL = os.environ.get("VISION_AGENT_URL", "http://127.0.0.1:8001")
VISION_OK = False

async def _yolo_detect(jpeg_bytes: bytes) -> list:
    """Call vision_agent /detect, return list of {class_name, confidence, bbox}."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.post(
                f"{VISION_AGENT_URL}/detect",
                files={"file": ("frame.jpg", jpeg_bytes, "image/jpeg")},
            )
            if r.status_code == 200:
                return r.json().get("detections", [])
    except Exception as e:
        log.debug(f"YOLO detect skipped: {e}")
    return []

async def _check_vision_agent():
    global VISION_OK
    try:
        async with httpx.AsyncClient(timeout=3.0) as c:
            r = await c.get(f"{VISION_AGENT_URL}/health")
            VISION_OK = r.status_code == 200
    except Exception:
        VISION_OK = False
    log.info(f"Vision agent (YOLO): {'OK' if VISION_OK else 'unavailable'} at {VISION_AGENT_URL}")

def _detections_to_context(detections: list) -> str:
    """Convert YOLO detections to a natural-language context string for Cosmos."""
    if not detections:
        return ""
    parts = []
    for d in detections[:8]:
        cls = d.get("class_name", "object")
        conf = d.get("confidence", 0)
        bbox = d.get("bbox", [])
        if bbox and len(bbox) == 4:
            cx = int((bbox[0] + bbox[2]) / 2)
            cy = int((bbox[1] + bbox[3]) / 2)
            parts.append(f"{cls}@({cx},{cy}) conf={conf:.2f}")
        else:
            parts.append(f"{cls} conf={conf:.2f}")
    return "YOLO detections: " + ", ".join(parts)

# ── FastAPI ───────────────────────────────────────────────────────────────────
app = FastAPI(title="NeuroLinux Agent Gateway", version=VERSION)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── WebSocket event bus (A2UI pattern) ────────────────────────────────────────
class GatewayBus:
    def __init__(self):
        self._clients: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket):
        self._clients.discard(ws)

    async def broadcast(self, event: str, payload: dict):
        msg = json.dumps({"type": "event", "event": event,
                          "payload": payload, "ts": datetime.utcnow().isoformat()})
        dead = set()
        for ws in list(self._clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.add(ws)
        self._clients -= dead

bus = GatewayBus()

# ── Skills Registry ───────────────────────────────────────────────────────────
class SkillsRegistry:
    def __init__(self, path: pathlib.Path):
        self.path = path
        self._skills: Dict[str, dict] = {}
        self.load()

    def load(self):
        self._skills = {}
        if not self.path.exists():
            return
        for d in self.path.iterdir():
            md = d / "SKILL.md"
            if not md.exists():
                continue
            try:
                s = self._parse(md)
                self._skills[s["name"]] = s
            except Exception as e:
                log.debug(f"Skill load error {d.name}: {e}")

    def _parse(self, path: pathlib.Path) -> dict:
        content = path.read_text(encoding="utf-8")
        lines = content.splitlines()
        skill = {"name": path.parent.name, "description": "", "metadata": {}, "body": ""}
        if lines and lines[0].strip() == "---":
            end = next((i for i, l in enumerate(lines[1:], 1) if l.strip() == "---"), len(lines))
            front = "\n".join(lines[1:end])
            for line in front.splitlines():
                if line.startswith("name:"):
                    skill["name"] = line.split(":", 1)[1].strip()
                elif line.startswith("description:"):
                    skill["description"] = line.split(":", 1)[1].strip().strip(">").strip()
            try:
                ms = front.index("{")
                me = front.rindex("}") + 1
                skill["metadata"] = json.loads(front[ms:me])
            except Exception:
                pass
            # Multi-line description
            if end > 1 and lines[1].strip().startswith("description:") and ">" in lines[1]:
                desc_lines = []
                i = 2
                while i < end and (lines[i].startswith("  ") or not lines[i].strip()):
                    desc_lines.append(lines[i].strip())
                    i += 1
                skill["description"] = " ".join(filter(None, desc_lines))
            skill["body"] = "\n".join(lines[end+1:])
        return skill

    def get_all(self) -> List[dict]:
        return list(self._skills.values())

    def get(self, name: str) -> Optional[dict]:
        return self._skills.get(name)

skills = SkillsRegistry(SKILLS_DIR)

# ── Session Manager ───────────────────────────────────────────────────────────
class SessionManager:
    def __init__(self, path: pathlib.Path):
        self.dir = path
        self._active: Dict[str, str] = {}

    def _path(self, sid: str) -> pathlib.Path:
        return self.dir / f"{sid.replace('/', '_')}.jsonl"

    def append(self, sid: str, role: str, content: str,
                action: str = None, data: dict = None) -> str:
        mid = str(uuid.uuid4())[:8]
        entry = {"id": mid, "parentId": self._active.get(sid),
                 "sessionId": sid, "role": role, "content": content,
                 "action": action, "data": data, "ts": datetime.utcnow().isoformat()}
        with self._path(sid).open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._active[sid] = mid
        return mid

    def history(self, sid: str, limit: int = 50) -> List[dict]:
        p = self._path(sid)
        if not p.exists():
            return []
        lines = p.read_text(encoding="utf-8").splitlines()
        out = []
        for l in lines[-limit:]:
            try:
                out.append(json.loads(l))
            except Exception:
                pass
        return out

    def list_sessions(self) -> List[dict]:
        result = []
        for f in self.dir.glob("*.jsonl"):
            lines = f.read_text(encoding="utf-8").splitlines()
            last_ts = None
            if lines:
                try:
                    last_ts = json.loads(lines[-1]).get("ts")
                except Exception:
                    pass
            result.append({"id": f.stem, "messages": len(lines), "lastActive": last_ts})
        return sorted(result, key=lambda x: x.get("lastActive") or "", reverse=True)

session_mgr = SessionManager(SESSIONS_DIR)

# ── Helpers ───────────────────────────────────────────────────────────────────
def sh(cmd: str) -> str:
    try:
        return subprocess.getoutput(cmd)
    except Exception:
        return ""

def get_xarm_port() -> Optional[str]:
    """Detect xArm - supports both HID (hidraw) and serial (ttyUSB) interfaces."""
    # HID mode: Hiwonder xArm 1S/1.6 (VID:0483 PID:5750)
    import glob
    for hidraw_sys in sorted(glob.glob('/sys/class/hidraw/hidraw*')):
        try:
            with open(os.path.join(hidraw_sys, 'device', 'uevent')) as f:
                evt = f.read()
            if '00000483' in evt and '00005750' in evt:
                dev = '/dev/' + os.path.basename(hidraw_sys)
                if os.path.exists(dev):
                    return dev   # Return hidraw path as "port"
        except Exception:
            continue
    # Serial/TTY fallback (USB-to-serial xArm models)
    devs = ["/dev/" + x for x in os.listdir("/dev")
            if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    return devs[0] if devs else None


def xarm_do(servo_id, angle: float, speed: int = 500):
    """Move xArm servo. Works with both HID and serial interfaces."""
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - connect the USB cable"
    try:
        if "hidraw" in port:
            # HID interface (Hiwonder xArm 1S/1.6 native mode)
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if not arm.connect():
                return False, f"Cannot open {port}"
            try:
                if str(servo_id).lower() == "all":
                    arm.move_all({i+1: angle for i in range(6)}, speed)
                else:
                    arm.move(int(servo_id), float(angle), speed)
            finally:
                arm.disconnect()
        else:
            # Serial interface (older models / USB-to-TTL adapters)
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            if str(servo_id).lower() == "all":
                for sid in range(1, 7):
                    arm.move_servo(sid, angle, speed)
            else:
                arm.move_servo(int(servo_id), float(angle), speed)
            arm.disconnect()
        _update_servo_state(servo_id, float(angle))
        return True, port
    except Exception as e:
        log.warning("xarm_do error: %s", e)
        return False, str(e)

def sysinfo() -> dict:
    import glob as _glob
    usb = [x for x in _glob.glob('/sys/class/hidraw/hidraw*')
           if '00000483' in open(x+'/device/uevent','r').read() if True
           ]
    usb = ['/dev/hidraw' + os.path.basename(x).replace('hidraw','') for x in usb]
    if not usb:
        usb = ["/dev/" + x for x in os.listdir("/dev")
               if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
    svcs = {}
    for s in ["neurolinux-agent", "neurolinux-core", "neurolinux-camera",
              "neurolinux-vision", "neurohub-ui", "redis-server", "docker", "ollama"]:
        svcs[s] = sh(f"systemctl is-active {s}")
    mem_raw = sh("free | awk '/^Mem:/{print $3,$2}'").split()
    mem_pct = round(int(mem_raw[0]) / int(mem_raw[1]) * 100) if len(mem_raw) == 2 else 0
    temp = sh("vcgencmd measure_temp 2>/dev/null").replace("temp=", "").strip()
    if not temp or "error" in temp.lower():
        raw = sh("cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null")
        try:
            temp = str(round(int(raw) / 1000, 1)) + "C"
        except Exception:
            temp = "unknown"
    cam_info = get_camera_info() if CAMERA_OK else {"available": False, "type": "none"}
    offline = get_offline_status() if OFFLINE_LLM_OK else {}
    # Probe NIS reachability (fast, non-blocking)
    nis_reachable = False
    try:
        import urllib.request as _ur
        _ur.urlopen(f"{NIS_URL}/health", timeout=2)
        nis_reachable = True
    except Exception:
        pass
    # Docker: distinguish not-installed vs inactive, get version if installed
    docker_installed = bool(sh("which docker 2>/dev/null").strip())
    docker_version = ""
    if not docker_installed:
        svcs["docker"] = "not-installed"
    else:
        raw_ver = sh("docker --version 2>/dev/null")
        # "Docker version 24.0.5, build ..." → "24.0.5"
        import re as _re
        m = _re.search(r'(\d+\.\d+[\.\d]*)', raw_ver)
        docker_version = m.group(1) if m else raw_ver.split(",")[0].replace("Docker version","").strip()
    return {
        "hostname": sh("hostname").strip(),
        "version": VERSION,
        "uptime": sh("uptime -p").strip(),
        "ip": (sh("hostname -I").strip().split() or ["unknown"])[0],
        "cpu_pct": float(sh("top -bn1 | grep 'Cpu' | awk '{print $2}'").replace(",","").strip() or 0),
        "mem_pct": mem_pct,
        "mem_str": sh("free -h | awk '/^Mem:/{print $3\"/\"$2}'").strip(),
        "disk": sh("df -h / | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'  ").strip(),
        "temp": temp,
        "xarm": {"detected": bool(usb), "port": usb[0] if usb else None},
        "camera": {"detected": cam_info.get("available", bool(cams)),
                   "type": cam_info.get("type", "none"), "count": len(cams)},
        "services": svcs,
        "skills_loaded": len(skills.get_all()),
        "nis_url": NIS_URL,
        "nis_reachable": nis_reachable,
        "docker_installed": docker_installed,
        "docker_version": docker_version,
        "offline_llm": offline,
        "can_bus": {
            "available": CAN_OK,
            "interface": sh("ip link show type can 2>/dev/null | awk '{print $2}' | tr -d ':' | head -1").strip() or "none",
            "devices": len(_can_ctrl.devices) if CAN_OK and _can_ctrl else 0,
        },
        "redis": {"available": REDIS_OK},
        "vision_agent": {"available": VISION_OK, "url": VISION_AGENT_URL},
    }

# ── Cosmos vision with real camera frame ─────────────────────────────────────
async def cosmos_analyze(query: str = "What do you see? What should the robot arm do?") -> dict:
    """Capture frame + YOLO detect + send to NIS Protocol Cosmos."""
    b64 = capture_b64(quality=75)
    if not b64:
        return {"error": "camera_unavailable", "source": "none", "response": "Camera not available for Cosmos analysis.", "scene_description": "", "action_recommendations": [], "confidence": 0}

    # Run YOLO on the frame (non-blocking, best-effort)
    detections = []
    if VISION_OK:
        try:
            jpeg_bytes = base64.b64decode(b64)
            detections = await _yolo_detect(jpeg_bytes)
        except Exception as _ye:
            log.debug(f"YOLO skipped: {_ye}")

    yolo_ctx = _detections_to_context(detections)
    enriched_query = f"{query} {yolo_ctx}".strip() if yolo_ctx else query

    try:
        async with httpx.AsyncClient(timeout=25.0) as c:
            r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={
                "image_base64": b64,
                "query": enriched_query,
                "robot_state": {"device": "neurolinux-pi",
                                "camera_type": "imx708", "resolution": "1280x720"},
            })
            if r.status_code == 200:
                d = r.json()
                await bus.broadcast("cosmos", {
                    "reasoning": d.get("cosmos_reasoning", {}),
                    "recommendations": d.get("action_recommendations", []),
                    "confidence": d.get("combined_confidence", 0),
                })
                return {
                    "ok": True,
                    "image_base64": b64,
                    "cosmos_reasoning": d.get("cosmos_reasoning", {}),
                    "action_recommendations": d.get("action_recommendations", []),
                    "confidence": d.get("combined_confidence", 0),
                    "response": (
                        f"Cosmos analysis complete. "
                        f"Recommendations: {', '.join(d.get('action_recommendations', ['none']))}. "
                        f"Confidence: {d.get('combined_confidence', 0):.0%}."
                    )
                }
    except Exception as e:
        log.warning(f"Cosmos failed: {e}")
    
    # Fallback: return image without Cosmos
    return {
        "ok": True,
        "image_base64": b64,
        "cosmos_reasoning": {},
        "action_recommendations": [],
        "confidence": 0,
        "response": "Snapshot captured. NIS Protocol Cosmos unreachable — using local mode.", "source": "local", "scene_description": "", "action_recommendations": [],
    }


# ── Servo state tracking (software position tracking since HID is write-only) ─
_servo_state: dict = {i: 0.0 for i in range(1, 7)}
_arm_lock = asyncio.Lock()


def _update_servo_state(servo_id, angle: float):
    try:
        if str(servo_id).lower() == "all":
            for i in range(1, 7):
                _servo_state[i] = float(angle)
        else:
            _servo_state[int(servo_id)] = float(angle)
    except Exception:
        pass


def get_servo_state() -> dict:
    """Return current software-tracked servo positions."""
    return {"positions": {str(k): float(v) for k, v in _servo_state.items()}}


# ── Kinematic presets ──────────────────────────────────────────────────────────
PRESETS: dict = {
    # HOME: 17×20.5 cm workspace-ready (matches remote controller Position 1).
    # Arm leans slightly forward, gripper above workspace center. NOT all-zeros.
    # In servo units (0-1000): S1=Gripper, S2=Shoulder, S3=Elbow, S4=WristYaw, S5=WristPitch, S6=BaseRotate
    "home":       {1: 500, 2: 484, 3: 433, 4: 500, 5: 432, 6: 350},
    # ATTENTION: safe upright transit pose (mechanical center) — used between moves
    "attention":  {1: 500, 2: 500, 3: 400, 4: 500, 5: 400, 6: 350},
    "ready":      {1: 500, 2: 484, 3: 433, 4: 500, 5: 432, 6: 350},
    "reach":      {1: 500, 2: 400, 3: 600, 4: 500, 5: 600, 6: 500},
    "reach_left": {1: 500, 2: 400, 3: 600, 4: 500, 5: 600, 6: 200},
    "reach_right":{1: 500, 2: 400, 3: 600, 4: 500, 5: 600, 6: 750},
    "inspect":    {1: 500, 2: 625, 3: 485, 4: 500, 5: 335, 6: 500},
    "pick_zone":  {1: 500, 2: 258, 3: 733, 4: 500, 5: 850, 6: 500},
    "drop_zone":  {1: 550, 2: 370, 3: 720, 4: 380, 5: 680, 6: 240},
    "high":       {1: 500, 2: 700, 3: 300, 4: 500, 5: 250, 6: 350},
    "rest":       {1: 500, 2: 500, 3: 400, 4: 500, 5: 400, 6: 350},
    "wave":       {1: 500, 2: 834, 3: 154, 4: 500, 5: 225, 6: 350},
}

# ── Thread-safe arm move helpers (open→move→close under lock) ─────────────────
async def arm_move_safe(servo_id, angle: float, speed: int = 800) -> bool:
    """Move a single servo safely. Opens HID, moves, closes under asyncio lock."""
    async with _arm_lock:
        port = get_xarm_port()
        if not port:
            return False
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                if not arm.connect():
                    return False
                try:
                    if str(servo_id).lower() == "all":
                        arm.move_all({i+1: float(angle) for i in range(6)}, speed)
                    else:
                        arm.move(int(servo_id), float(angle), speed)
                    _update_servo_state(servo_id, float(angle))
                    return True
                finally:
                    arm.disconnect()
            else:
                ok, _ = xarm_do(servo_id, angle, speed)
                return ok
        except Exception as e:
            log.error("arm_move_safe error: %s", e)
            return False


async def arm_move_all_safe(angles: dict, speed: int = 800) -> bool:
    """Move multiple servos safely under asyncio lock."""
    async with _arm_lock:
        port = get_xarm_port()
        if not port:
            return False
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                if not arm.connect():
                    return False
                try:
                    arm.move_all({int(k): float(v) for k, v in angles.items()}, speed)
                    for k, v in angles.items():
                        _update_servo_state(k, float(v))
                    return True
                finally:
                    arm.disconnect()
            else:
                for sid, ang in angles.items():
                    xarm_do(int(sid), ang, speed)
                for k, v in angles.items():
                    _update_servo_state(k, float(v))
                return True
        except Exception as e:
            log.error("arm_move_all_safe error: %s", e)
            return False



# ── Cosmos → arm action mapping ───────────────────────────────────────────────
_ACTION_MAP: dict = {
    "pick":        ("preset", "pick_zone"),
    "grasp":       ("gripper", "close"),
    "grab":        ("gripper", "close"),
    "release":     ("gripper", "open"),
    "drop":        ("gripper", "open"),
    "open":        ("gripper", "open"),
    "close":       ("gripper", "close"),
    "reach":       ("preset", "reach"),
    "extend":      ("preset", "reach"),
    "inspect":     ("preset", "inspect"),
    "analyze":     ("preset", "inspect"),
    "high":        ("preset", "high"),
    "lift":        ("servo", (3, 150)),
    "lower":       ("servo", (3, 30)),
    "rotate_left": ("servo", (1, 60)),
    "rotate_right":("servo", (1, 180)),
    "wave":        ("preset", "wave"),
    "home":        ("preset", "home"),
    "stop":        ("stop", None),
    "execute":     ("preset", "ready"),
    "verify":      ("preset", "inspect"),
}

def _normalize_action(action_str: str) -> Optional[str]:
    """Map a free-text action recommendation to a known _ACTION_MAP key."""
    if not action_str:
        return None
    al = action_str.lower().strip()
    if al in _ACTION_MAP:
        return al
    for key in _ACTION_MAP:
        if key in al or al in key:
            return key
    return None


async def _ollama_plan_arm_actions(scene_desc: str, raw_recs: list) -> list:
    """Use Ollama to convert scene description into concrete arm actions."""
    if not OFFLINE_LLM_OK:
        return []
    prompt = (
        f"Scene: {scene_desc}\n"
        f"Raw recommendations: {', '.join(raw_recs) if raw_recs else 'none'}\n\n"
        f"Available arm actions: {', '.join(_ACTION_MAP.keys())}\n"
        f"Pick 2-3 specific actions from the available list. "
        f"Reply with ONLY a comma-separated list of action names, nothing else."
    )
    try:
        resp = await offline_chat(prompt, system="You are a robot arm planner. Reply with only action names.")
        if resp:
            actions = [a.strip().lower() for a in resp.split(",")]
            return [a for a in actions if a in _ACTION_MAP][:3]
    except Exception as e:
        log.debug("ollama plan error: %s", e)
    return []


async def arm_execute_action(action_str: str, speed: int = 800, trajectory: list = None, **kwargs) -> dict:
    """Execute a single action string on the arm using _ACTION_MAP.

    If trajectory waypoints are provided (from Cosmos Reason 2 Action CoT),
    the first waypoint's normalised x-coordinate (0-1000) is mapped to servo 1
    rotation (60°–180°) so the arm orients toward the target before executing.
    """
    normalized = _normalize_action(action_str)
    if not normalized:
        return {"action": action_str, "executed": False, "reason": "unknown action"}
    action_type, action_val = _ACTION_MAP[normalized]

    # ── Trajectory-guided pre-orient (Cosmos Reason 2 Action CoT) ─────────────
    traj_applied = False
    if trajectory and len(trajectory) >= 1:
        try:
            first = trajectory[0]
            x_norm = first.get("point_2d", [500, 500])[0]   # 0-1000
            # Map x 0-1000 → servo1 60°-180° (left-to-right sweep)
            target_angle = 60 + (x_norm / 1000.0) * 120
            await arm_move_safe(1, round(target_angle), speed)
            traj_applied = True
            log.info("Trajectory pre-orient: x_norm=%.0f → servo1=%.0f°", x_norm, target_angle)
        except Exception as _te:
            log.debug("Trajectory pre-orient skipped: %s", _te)

    try:
        if action_type == "preset":
            result = await preset_move(action_val, speed)
            return {"action": action_str, "executed": result.get("ok", False),
                    "type": "preset", "preset": action_val, "angles": result.get("angles", {}),
                    "trajectory_applied": traj_applied}
        elif action_type == "gripper":
            angle = 120 if action_val == "open" else 0
            ok = await arm_move_safe(6, angle, 600)
            return {"action": action_str, "executed": ok, "type": "gripper",
                    "gripper": action_val, "angle": angle,
                    "trajectory_applied": traj_applied}
        elif action_type == "servo":
            sid, ang = action_val
            ok = await arm_move_safe(sid, ang, speed)
            return {"action": action_str, "executed": ok, "type": "servo",
                    "servo_id": sid, "angle": ang,
                    "trajectory_applied": traj_applied}
        elif action_type == "stop":
            return {"action": action_str, "executed": True, "type": "stop"}
        else:
            return {"action": action_str, "executed": False, "reason": f"unknown type {action_type}"}
    except Exception as e:
        log.warning("arm_execute_action error: %s", e)
        return {"action": action_str, "executed": False, "reason": str(e)}


async def preset_move(name: str, speed: int = 900) -> dict:
    """Execute a named kinematic preset."""
    if name not in PRESETS:
        return {"ok": False, "error": f"Unknown preset '{name}'. Available: {list(PRESETS.keys())}"}
    angles = PRESETS[name]
    port = get_xarm_port()
    if not port:
        return {"ok": False, "error": "xArm not connected"}
    errors = []
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if not arm.connect():
                return {"ok": False, "error": f"Cannot open {port}"}
            try:
                arm.move_all({int(k): float(v) for k, v in angles.items()}, speed)
            finally:
                arm.disconnect()
        else:
            for sid, ang in angles.items():
                ok, err = xarm_do(int(sid), float(ang), speed)
                if not ok:
                    errors.append(err)
                await asyncio.sleep(0.05)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    # Update software state
    for sid, ang in angles.items():
        _update_servo_state(int(sid), float(ang))
    await bus.broadcast("hardware", {"type": "xarm", "action": "preset", "preset": name, "angles": angles})
    return {"ok": True, "preset": name, "angles": angles, "errors": errors}


# ── Sequence recorder ──────────────────────────────────────────────────────────
_recording: list = []
_saved_seqs: dict = {}
_seq_playing: bool = False


def seq_record_start():
    global _recording
    _recording = []


def seq_record_keyframe(speed: int = 800, delay: float = 0.5) -> bool:
    if _recording is None:
        return False
    frame = {"angles": {str(k): float(v) for k, v in _servo_state.items()},
             "speed": speed, "delay": delay}
    _recording.append(frame)
    return True


def seq_record_stop(name: str = None) -> list:
    global _recording, _saved_seqs
    seq = list(_recording)
    _recording = []
    if name:
        _saved_seqs[name] = seq
    return seq


async def seq_play(name_or_steps, speed=None) -> dict:
    global _seq_playing
    if _seq_playing:
        return {"ok": False, "error": "Sequence already playing — wait for it to finish"}
    if isinstance(name_or_steps, str):
        steps = _saved_seqs.get(name_or_steps, [])
        name = name_or_steps
    else:
        steps = name_or_steps or []
        name = "custom"
    if not steps:
        return {"ok": False, "error": f"No steps for '{name}'"}
    if not get_xarm_port():
        return {"ok": False, "error": "xArm not connected"}
    _seq_playing = True
    played = 0
    try:
        for frame in steps:
            angles = {int(k): float(v) for k, v in frame.get("angles", {}).items()}
            spd    = int(speed or frame.get("speed", 800))
            delay  = float(frame.get("delay", 0.5))
            try:
                ok = await arm_move_all_safe(angles, spd)
                if ok:
                    played += 1
                else:
                    log.warning("seq_play: arm_move_all_safe failed at step %d", played + 1)
            except Exception as e:
                log.warning("seq_play step error: %s", e)
            await asyncio.sleep(delay)
    finally:
        _seq_playing = False
    return {"ok": True, "name": name, "steps_played": played, "total_steps": len(steps)}



# ── Main chat handler ─────────────────────────────────────────────────────────
async def handle_chat(message: str, session_id: str = "main",
                      context: dict = None, offline: bool = False) -> dict:
    ml = message.lower().strip()

    # ── Explicit offline prefix: "offline: <question>" ──────────────────────
    if ml.startswith("offline:") or ml.startswith("offline "):
        _q = message.split(":", 1)[-1].strip() if ":" in message else message[7:].strip()
        if not _q:
            _q = message
        ofs_status = get_offline_status() if OFFLINE_LLM_OK else {}
        if OFFLINE_LLM_OK and ofs_status.get("model_ready"):
            try:
                _oresp = await offline_chat(_q)
                if _oresp:
                    return {
                        "response": _oresp,
                        "action": "offline_llm",
                        "skill": "nis-protocol",
                        "source": "ollama+kb",
                    }
            except Exception as _oe:
                log.warning("offline_chat error: %s", _oe)
        # Fallback to KB search
        kb_resp = ofs_status.get("kb_topics")
        return {
            "response": f"Offline AI not available right now. Ollama: {'running' if ofs_status.get('ollama_running') else 'stopped'}. Try again in a moment.",
            "action": "offline_status",
            "status": ofs_status,
        }

    ctx = context or {}

    # ── Named position commands (touch poses) — highest priority ─────────────
    for pose_name, phrases in _NAMED_POSE_PHRASES.items():
        if any(ph in ml for ph in phrases):
            result = await _arm_move_to_touch_pose(pose_name)
            await bus.broadcast("hardware", {"type": "arm", "action": "named", "name": pose_name})
            return {
                "response": f"Arm moved to '{pose_name}'." if result["ok"]
                            else f"Could not reach '{pose_name}': {result.get('error')}",
                "action": f"arm_named_{pose_name}", "ok": result["ok"],
                "position": pose_name, "source": result.get("source"),
                "skill": "xarm-control",
            }

    # ── Full pick-and-place pipeline ──────────────────────────────────────────
    if any(x in ml for x in ["pick and place", "pick-and-place", "full demo", "run demo",
                               "cookoff demo", "grab and place"]):
        result = await _pick_and_place_pipeline()
        await bus.broadcast("hardware", {"type": "arm", "action": "pick_and_place",
                                          "ok": result["ok"]})
        return {
            "response": result["summary"],
            "action": "pick_and_place", "ok": result["ok"],
            "steps": result["steps"], "skill": "xarm-control",
        }

    # ── xArm ──
    if any(x in ml for x in ["home", "xarm home", "reset arm"]):
        ok, res = xarm_do("all", 0, 500)
        await bus.broadcast("hardware", {"type": "xarm", "action": "home", "ok": ok})
        return {"response": "xArm at home position." if ok else f"xArm error: {res}",
                "action": "xarm_home", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["wave", "hello arm", "say hi"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found - connect USB cable.", "action": "xarm_wave", "ok": False}
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                arm.connect()
                arm.wave()
                arm.disconnect()
            else:
                from hiwonder_xarm import HiwonderXArm
                arm = HiwonderXArm(port=port)
                arm.connect()
                for a in [0, 90, 30, 90, 30, 90, 0]:
                    arm.move_servo(2, a, 800)
                    time.sleep(0.4)
                arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "wave", "device": port})
            return {"response": "xArm waved hello!", "action": "xarm_wave", "ok": True, "skill": "xarm-control", "device": port}
        except Exception as e:
            return {"response": f"Wave error: {e}", "action": "xarm_wave", "ok": False}

    if any(x in ml for x in ["open gripper", "open claw", "release"]):
        ok, res = xarm_do(6, 90, 500)
        await bus.broadcast("hardware", {"type": "xarm", "action": "gripper_open"})
        return {"response": "Gripper opened." if ok else f"Error: {res}", "action": "gripper_open", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["close gripper", "close claw", "grab", "grasp"]):
        ok, res = xarm_do(6, 0, 500)
        await bus.broadcast("hardware", {"type": "xarm", "action": "gripper_close"})
        return {"response": "Gripper closed." if ok else f"Error: {res}", "action": "gripper_close", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["lift", "raise", "arm up"]):
        ok, res = xarm_do(3, 120, 700)
        return {"response": "Arm raised." if ok else f"Error: {res}", "action": "xarm_lift", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["lower", "arm down"]):
        ok, res = xarm_do(3, 30, 700)
        return {"response": "Arm lowered." if ok else f"Error: {res}", "action": "xarm_lower", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["reach", "extend", "forward"]):
        port = get_xarm_port()
        if port and "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port); arm.connect()
            arm.move(2, 90, 800); await asyncio.sleep(0.9)
            arm.move(3, 90, 800); arm.disconnect()
        return {"response": "Arm extended forward.", "action": "xarm_reach", "ok": True, "skill": "xarm-control"}

    if any(x in ml for x in ["rotate left", "turn left", "left"]) and any(x in ml for x in ["arm", "base", "rotate", "turn"]):
        ok, res = xarm_do(1, 60, 700)
        return {"response": "Base rotated left." if ok else f"Error: {res}", "action": "xarm_rotate", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["rotate right", "turn right", "right"]) and any(x in ml for x in ["arm", "base", "rotate", "turn"]):
        ok, res = xarm_do(1, 180, 700)
        return {"response": "Base rotated right." if ok else f"Error: {res}", "action": "xarm_rotate", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["grab", "pick up", "pick", "grasp"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not connected.", "action": "xarm_grab", "ok": False}
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port); arm.connect()
                arm.move(2, 60, 800); await asyncio.sleep(1.0)
                arm.move(3, 90, 800); await asyncio.sleep(1.0)
                arm.grip(False); await asyncio.sleep(0.7)   # open
                arm.move(3, 45, 700); await asyncio.sleep(0.9)  # lower
                arm.grip(True); await asyncio.sleep(0.7)    # grab
                arm.move(3, 90, 800); await asyncio.sleep(1.0)  # lift
                arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "grab"})
            return {"response": "Pick sequence executed: reached, lowered, grabbed, and lifted.", "action": "xarm_grab", "ok": True, "skill": "xarm-control"}
        except Exception as e:
            return {"response": f"Grab error: {e}", "action": "xarm_grab", "ok": False}

    # ── Kinematic presets via natural language ───────────────────────────────
    preset_map = {
        "ready": ["ready", "ready position", "stand by"],
        "reach": ["reach", "extend arm", "reach forward", "stretch"],
        "reach_left": ["reach left", "left reach", "turn left and reach"],
        "reach_right": ["reach right", "right reach", "turn right and reach"],
        "inspect": ["inspect", "look down", "look at", "examine"],
        "pick_zone": ["pick zone", "pick position", "go to pick", "above pick"],
        "drop_zone": ["drop zone", "drop position", "go to drop", "release zone"],
        "high": ["high", "raise high", "full height", "maximum height"],
        "rest": ["rest", "rest position", "relax", "fold"],
        "wave": ["wave", "hello arm", "say hi"],
    }
    for preset_name, phrases in preset_map.items():
        if any(ph in ml for ph in phrases):
            result = await preset_move(preset_name, speed=int(ctx.get("speed", 900)))
            if result["ok"]:
                await bus.broadcast("hardware", {"type": "xarm", "action": "preset",
                                                  "preset": preset_name, "angles": result.get("angles", {})})
                return {"response": f"xArm moved to '{preset_name}' position.",
                        "action": f"preset_{preset_name}", "ok": True,
                        "angles": result.get("angles", {}), "skill": "xarm-control"}
            return {"response": f"Preset '{preset_name}' failed: {result.get('error')}",
                    "action": "preset_error", "ok": False}

    # ── Sequence recording via natural language ──────────────────────────────
    if any(x in ml for x in ["record start", "start recording", "begin recording"]):
        seq_record_start()
        return {"response": "Recording started. Say 'save keyframe' to capture current position.",
                "action": "seq_record_start", "ok": True, "skill": "xarm-control"}

    if any(x in ml for x in ["save keyframe", "keyframe", "capture position", "mark position"]):
        ok = seq_record_keyframe(speed=int(ctx.get("speed", 800)))
        n = len(_recording) if _recording else 0
        return {"response": f"Keyframe {n} saved." if ok else "Not recording — say 'record start' first.",
                "action": "seq_keyframe", "ok": ok, "keyframes": n, "skill": "xarm-control"}

    for stop_phrase in ["stop recording", "save sequence", "save recording"]:
        if stop_phrase in ml:
            words = ml.replace(stop_phrase, "").strip().split()
            seq_name = "_".join(words[:3]) if words else f"seq_{int(time.time())}"
            seq = seq_record_stop(seq_name)
            return {"response": f"Sequence '{seq_name}' saved with {len(seq)} keyframes.",
                    "action": "seq_record_stop", "ok": True, "name": seq_name,
                    "keyframes": len(seq), "skill": "xarm-control"}

    for play_phrase in ["play sequence", "play recording", "run sequence", "execute sequence"]:
        if play_phrase in ml:
            words = ml.replace(play_phrase, "").strip().split()
            seq_name = "_".join(words[:3]) if words else ""
            if seq_name and seq_name in _saved_seqs:
                result = await seq_play(seq_name)
                return {"response": f"Playing '{seq_name}': {result.get('steps_played',0)} steps.",
                        "action": "seq_play", **result, "skill": "xarm-control"}
            available = list(_saved_seqs.keys())
            return {"response": f"Sequence '{seq_name}' not found. Available: {available or 'none'}",
                    "action": "seq_play", "ok": False}


    # ── Camera + Cosmos ──
    if any(x in ml for x in ["cosmos arm", "arm control", "let cosmos", "autonomous"]):
        # Full embodiment loop
        result_ep = await camera_cosmos_arm(Request(scope={"type":"http","headers":[],"method":"POST","query_string":b""}))
        data = json.loads(result_ep.body)
        n = data.get("arm", {}).get("executed", 0)
        actions = data.get("arm", {}).get("actions_run", [])
        scene = data.get("scene_description", "")
        return {"response": f"Cosmos analyzed: {scene[:100]}. Executed {n} arm action(s): {', '.join(actions) or 'none'}.",
                "action": "cosmos_arm", "skill": "camera-cosmos", **data}

    if any(x in ml for x in ["cosmos", "what do you see", "analyze", "scene"]):
        result = await cosmos_analyze(message)
        return {**result, "action": "cosmos_vision", "skill": "camera-cosmos"}

    if any(x in ml for x in ["snapshot", "photo", "picture", "camera"]):
        b64 = capture_b64(quality=80)
        if not b64:
            return {"response": "Camera unavailable.", "action": "snapshot", "ok": False, "skill": "camera-cosmos"}
        await bus.broadcast("camera", {"type": "snapshot"})
        return {"response": "Snapshot captured.", "action": "snapshot", "image_base64": b64,
                "ok": True, "skill": "camera-cosmos"}

    # ── System ──
    if any(x in ml for x in ["status", "health", "sysinfo", "how are you"]):
        d = sysinfo()
        active = sum(1 for v in d["services"].values() if v == "active")
        cam_info = d.get("camera", {})
        offline_info = d.get("offline_llm", {})
        msg = (f"NeuroLinux {d['version']} on {d['hostname']}. "
               f"CPU: {d['cpu_pct']:.0f}%, Mem: {d['mem_str']}, Temp: {d['temp']}. "
               f"Services: {active}/{len(d['services'])} active. "
               f"Camera: {cam_info.get('type','none')}. "
               f"Offline LLM: {'ready' if offline_info.get('model_ready') else 'not ready'}.")
        await bus.broadcast("system", {"type": "status_update", "data": d})
        return {"response": msg, "action": "status", "data": d, "skill": "system-monitor"}

    if any(x in ml for x in ["devices", "hardware", "list devices", "list hardware"]):
        usb = []
        try:
            import glob as _g2
            for _hr in _g2.glob('/sys/class/hidraw/hidraw*'):
                try:
                    evt = open(_hr+'/device/uevent').read()
                    if '00000483' in evt and '00005750' in evt:
                        usb.append('/dev/'+os.path.basename(_hr))
                except Exception:
                    pass
            if not usb:
                usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        except Exception:
            pass
        cam = get_camera_info()
        parts = (["xArm: " + usb[0]] if usb else []) + ([f"Camera: {cam['type']}"] if cam.get("available") else [])
        return {"response": "Hardware: " + (", ".join(parts) or "None detected"),
                "action": "list_devices", "xarm": usb, "camera": cam, "skill": "system-monitor"}

    if any(x in ml for x in ["skills", "what can you do", "help", "capabilities", "commands"]):
        skill_list = [s["name"] for s in skills.get_all()]
        offline_status = get_offline_status() if OFFLINE_LLM_OK else {}
        return {
            "response": (f"Skills: {', '.join(skill_list)}. "
                        f"Offline mode: {'Ollama ready' if offline_status.get('model_ready') else 'KB only'}. "
                        f"Commands: status, snapshot, cosmos, wave, xarm home, open/close gripper, lift, lower."),
            "action": "help", "skills": skill_list,
        }

    if "restart" in ml:
        svc_map = {"agent": "neurolinux-agent", "core": "neurolinux-core",
                   "camera": "neurolinux-camera", "ui": "neurohub-ui", "ollama": "ollama"}
        for key, svc in svc_map.items():
            if key in ml:
                subprocess.Popen(["sudo", "systemctl", "restart", svc])
                return {"response": f"Restarting {svc}...", "action": "restart_service", "service": svc}

    if any(x in ml for x in ["offline", "bitnet", "local ai", "no internet"]):
        status = get_offline_status() if OFFLINE_LLM_OK else {}
        if status.get("model_ready"):
            resp = await offline_chat(message)
            return {"response": resp or "Offline LLM unavailable.", "action": "offline_llm",
                    "model": status.get("model"), "skill": "nis-protocol"}
        else:
            # Try to pull model
            if OFFLINE_LLM_OK:
                asyncio.create_task(pull_model_if_needed())
            return {"response": (f"Offline LLM: Ollama {'installed' if status.get('ollama_installed') else 'installing'}, "
                                f"model {status.get('model','?')} {'downloading' if status.get('ollama_installed') else 'pending install'}. "
                                f"KB has {status.get('kb_entries',0)} robotics entries available now."),
                    "action": "offline_status", "data": status}

    if any(x in ml for x in ["install ollama", "download model", "offline model"]):
        if OFFLINE_LLM_OK:
            asyncio.create_task(pull_model_if_needed())
        return {"response": "Starting offline model setup... Check /tmp/ollama_pull.log for progress.",
                "action": "offline_setup"}

    # ── Try offline LLM if offline mode requested ──
    if offline and OFFLINE_LLM_OK:
        resp = await offline_chat(message)
        if resp:
            return {"response": resp, "action": "offline_llm", "skill": "nis-protocol"}

    # NIS Protocol AI routing -> Ollama -> KB fallback
    # NIS rate limit (HTTP 429) is handled gracefully - falls back to local Ollama
    _nis_response = None
    for _ep, _body in [
        ("/chat/simple", {"message": message, "provider": None}),
        ("/chat/fixed",  {"message": message}),
    ]:
        try:
            async with httpx.AsyncClient(timeout=15.0) as _hc:
                _r = await _hc.post(f"{NIS_URL}{_ep}", json=_body)
                if _r.status_code == 200:
                    _d = _r.json()
                    _txt = (_d.get("response") or _d.get("content") or
                            _d.get("answer") or _d.get("text") or "")
                    _is_rate_limit = bool(_d.get("error")) or "rate limit" in str(_txt).lower()
                    if _txt and not _is_rate_limit:
                        _nis_response = {
                            "response": str(_txt)[:2000],
                            "action": "nis_agent",
                            "agent": _d.get("agent_used", _d.get("provider", "nis")),
                            "skill": "nis-protocol",
                        }
                        break
        except Exception as _e:
            log.debug("NIS %s: %s", _ep, _e)

    if _nis_response:
        return _nis_response

    # Ollama / KB offline fallback (always available)
    if OFFLINE_LLM_OK:
        try:
            _resp = await offline_chat(message)
            if _resp:
                return {
                    "response": _resp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "note": "NIS Protocol rate-limited or offline — using local Ollama/KB",
                }
        except Exception as _e:
            log.warning("offline_chat error: %s", _e)

    # Final fallback: try Ollama before returning help message
    if OFFLINE_LLM_OK:
        try:
            _final_resp = await offline_chat(message)
            if _final_resp:
                return {
                    "response": _final_resp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "note": "answered by local AI",
                }
        except Exception:
            pass
    return {
        "response": (
            "I can help with: status, snapshot, cosmos, wave, xarm home, "
            "open/close gripper, lift, lower, ready/inspect/reach positions. "
            "Type 'offline: <question>' to use local AI."
        ),
        "action": "help",
        "skills": [s["name"] for s in skills.get_all()],
    }


# ── Agent chat HTTP endpoint ───────────────────────────────────────────────────
@app.post("/agent/chat")
async def agent_chat(request: Request):
    """Main chat endpoint — routes to NIS Protocol, xArm control, or offline LLM."""
    body = await request.json()
    message = body.get("message", "").strip()
    session_id = body.get("session", "main")
    context = body.get("context", {})
    offline = body.get("offline", False)
    if not message:
        raise HTTPException(status_code=400, detail="message required")
    session_mgr.append(session_id, "user", message, action="user_message")
    result = await handle_chat(message, session_id, context, offline)
    resp_text = result.get("response", "")
    session_mgr.append(session_id, "assistant", resp_text, action=result.get("action"))
    await bus.broadcast("agent", {"role": "assistant", "content": resp_text,
                                   "action": result.get("action"), "session": session_id,
                                   "source": result.get("skill", result.get("source"))})
    if result.get("angles"):
        await bus.broadcast("hardware", {"type": "xarm", "action": "move",
                                          "angles": result["angles"]})
    return JSONResponse(result)


# ── Camera endpoints ───────────────────────────────────────────────────────────
@app.get("/camera/info")
async def camera_info_ep():
    """Return camera availability and type."""
    return get_camera_info()


@app.get("/camera/stream")
async def camera_stream_ep():
    """MJPEG live stream from Pi Camera 3 via neurolinux-camera service."""
    from fastapi.responses import StreamingResponse
    def gen():
        for frame in mjpeg_generator(fps=10):
            yield frame
    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")


@app.get("/camera/snapshot")
async def camera_snapshot_ep():
    """Return a JPEG snapshot from the camera."""
    jpeg = capture_jpeg(quality=80)
    if not jpeg:
        raise HTTPException(status_code=503, detail="Camera unavailable")
    from fastapi.responses import Response
    return Response(content=jpeg, media_type="image/jpeg")


@app.get("/camera/snapshot.json")
async def camera_snapshot_json_ep():
    """Return a camera snapshot as base64 JSON."""
    b64 = capture_b64(quality=80)
    ts = datetime.utcnow().isoformat()
    if not b64:
        return {"ok": False, "error": "Camera unavailable", "ts": ts}
    await bus.broadcast("camera_frame", {"image_base64": b64, "ts": ts})
    return {"ok": True, "image_base64": b64, "ts": ts}


# ── Session history endpoint ───────────────────────────────────────────────────
@app.get("/session/{session_id}/history")
async def session_history(session_id: str):
    """Return message history for a session."""
    try:
        history = session_mgr.history(session_id, limit=100)
        return {"session_id": session_id, "messages": history, "count": len(history)}
    except Exception as e:
        return {"session_id": session_id, "messages": [], "error": str(e)}


@app.get("/system")
async def system_status():
    return sysinfo()


# ── Skill invoke endpoint ──────────────────────────────────────────────────────
@app.post("/skill/invoke")
async def skill_invoke(request: Request):
    """Invoke a skill command directly."""
    body = await request.json()
    skill_name = body.get("skill", "")
    command = body.get("command", "")
    params = body.get("params", {})
    if not skill_name or not command:
        raise HTTPException(status_code=400, detail="skill and command required")
    skill = skills.get(skill_name)
    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")
    # Route skill command through handle_chat for unified routing
    result = await handle_chat(command, session_id="skill_invoke", context=params)
    await bus.broadcast("system", {"type": "skill_invoked", "skill": skill_name,
                                    "command": command, "action": result.get("action")})
    return {"ok": True, "skill": skill_name, "command": command, "result": result}


@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    try:
        skills.load()
        loaded = skills.get_all()
        count = len(loaded) if loaded else 0
        log.info("Skills reloaded: %d skills", count)
        return {"ok": True, "skills": [s["name"] for s in loaded], "count": count}
    except Exception as e:
        log.error("Skills reload error: %s", e)
        return {"ok": False, "skills": [], "count": 0, "error": str(e)}

# ── HTTP Routes ───────────────────────────────────────────────────────────────
@app.get("/health")
@app.get("/status")
async def health():
    usb = []
    try:
        import glob as _g2
        for _hr in _g2.glob('/sys/class/hidraw/hidraw*'):
            try:
                with open(os.path.join(_hr, 'device', 'uevent')) as f:
                    evt = f.read()
                if '00000483' in evt and '00005750' in evt:
                    dev = '/dev/' + os.path.basename(_hr)
                    if os.path.exists(dev):
                        usb.append(dev)
            except Exception:
                continue
        if not usb:
            usb = ["/dev/" + x for x in os.listdir("/dev")
                   if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    except Exception:
        pass
    cam = get_camera_info()
    offline = get_offline_status() if OFFLINE_LLM_OK else {}
    port = get_xarm_port()
    _load_touch_poses()
    return {
        "status": "ok",
        "version": VERSION,
        "service": "neurolinux-agent",
        "timestamp": __import__("time").time(),
        "xarm": bool(port),
        "xarm_simulation": False,
        "xarm_port": "USB HID" if port and "hidraw" in port else (port or "disconnected"),
        "camera": cam.get("type", "none") if isinstance(cam, dict) else str(cam),
        "camera_available": cam.get("available", False) if isinstance(cam, dict) else False,
        "touch_poses": list(_touch_poses.keys()),
        "touch_poses_count": len(_touch_poses),
        "skills_loaded": len(skills.get_all()),
        "ws_clients": len(bus._clients),
        "offline_llm": offline,
        "nis_url": NIS_URL,
    }

@app.get("/sessions")
async def list_sessions():
    """Return list of chat sessions with message counts."""
    try:
        sessions_list = session_mgr.list_sessions()
        formatted = [{"id": s["id"], "message_count": s.get("messages", 0),
                      "lastActive": s.get("lastActive")} for s in sessions_list]
        return {"sessions": formatted, "count": len(formatted)}
    except Exception as e:
        log.warning("list_sessions error: %s", e)
        return {"sessions": [{"id": "main", "message_count": 0}], "count": 1, "error": str(e)}

@app.get("/skills")
async def list_skills():
    import re as _re
    all_skills = skills.get_all()
    enriched = []
    for s in all_skills:
        skill_dir = pathlib.Path(f"/opt/neurolinux/skills/{s['name']}")
        skill_md = skill_dir / "SKILL.md"
        commands = []
        description = s.get("description", "")
        version = s.get("version", "1.0")
        try:
            if skill_md.exists():
                content = skill_md.read_text()
                # Extract list items from "phrases:" section
                in_phrases = False
                for line in content.splitlines():
                    ls = line.strip()
                    if _re.match(r'phrases\s*:', ls, _re.IGNORECASE):
                        in_phrases = True
                        continue
                    if in_phrases:
                        if ls.startswith('-') or ls.startswith('*'):
                            cmd = ls.lstrip('-*').strip().strip('"').strip("'")
                            if cmd and len(cmd) < 50:
                                commands.append(cmd)
                        elif ls and not ls.startswith(' ') and ':' in ls:
                            break
                # Fallback: look for backtick items
                if not commands:
                    cmds = _re.findall(r'`([^`]{4,40})`', content)
                    commands = [c for c in cmds
                                if not c.startswith('/') and 'http' not in c
                                and '|' not in c and '\n' not in c][:8]
                if not description:
                    for line in content.splitlines():
                        line = line.strip().lstrip('#').strip()
                        if (len(line) > 20 and
                                not any(line.startswith(p) for p in
                                        ('*', '-', '|', '>', 'name:', 'description:', 'version:', 'metadata:'))):
                            description = line[:120]
                            break
        except Exception:
            pass
        enriched.append({**s, "commands": commands[:8], "description": description, "version": version})
    return {"skills": enriched, "count": len(enriched)}



@app.get("/xarm/positions")
async def ep_xarm_positions():
    """Return current (software-tracked) servo positions."""
    state = get_servo_state()
    port = get_xarm_port()
    return JSONResponse({**state, "connected": bool(port), "device": port})


@app.post("/xarm/preset/{name}")
async def ep_xarm_preset(name: str, request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    result = await preset_move(name, speed=int(body.get("speed", 900)))
    if not result["ok"]:
        raise HTTPException(status_code=404 if "Unknown" in result.get("error","") else 500,
                            detail=result["error"])
    return JSONResponse(result)


@app.get("/xarm/presets")
async def ep_xarm_presets():
    return JSONResponse({"presets": list(PRESETS.keys())})


@app.post("/xarm/record/start")
async def ep_record_start():
    seq_record_start()
    return JSONResponse({"status": "recording", "message": "Move arm then POST /xarm/record/keyframe"})


@app.post("/xarm/record/keyframe")
async def ep_record_keyframe(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    ok = seq_record_keyframe(speed=int(body.get("speed", 800)),
                              delay=float(body.get("delay", 0.5)))
    n = len(_recording) if _recording else 0
    return JSONResponse({"ok": ok, "keyframes": n,
                          "state": dict(_servo_state) if ok else {}})


@app.post("/xarm/record/stop")
async def ep_record_stop(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    name = body.get("name")
    seq = seq_record_stop(name)
    return JSONResponse({"ok": True, "name": name, "keyframes": len(seq),
                          "sequence": seq})


@app.post("/xarm/sequence/play")
async def ep_seq_play(request: Request):
    body = await request.json()
    name = body.get("name")
    steps = body.get("steps")
    speed = body.get("speed")
    result = await seq_play(name or steps or [], speed)
    return JSONResponse(result)


@app.get("/xarm/sequences")
async def ep_sequences():
    return JSONResponse({
        "sequences": {n: len(s) for n, s in _saved_seqs.items()},
        "presets": list(PRESETS.keys()),
    })


@app.post("/camera/cosmos-arm")
async def camera_cosmos_arm(request: Request):
    """
    Full embodiment loop: Camera snapshot → Cosmos analysis → xArm execution.
    
    Request body (all optional):
      query:      What Cosmos should look for (default: analyze scene for robot actions)
      execute:    Whether to actually move the arm (default: true)
      speed:      Arm movement speed in ms (default: 800)
      max_actions: Max number of actions to execute (default: 3)
    """
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    
    query = body.get("query",
        "You are controlling a 6-DOF robot arm with a camera. "
        "Describe what you see and list 2-3 specific physical actions the arm should take. "
        "Focus on: reach, grab, lift, rotate, inspect, pick_up, place, wave. "
        "Be specific and action-oriented.")
    execute = body.get("execute", True)
    speed = int(body.get("speed", 800))
    max_actions = int(body.get("max_actions", 3))
    
    log.info("Cosmos-Arm loop: execute=%s speed=%s", execute, speed)
    
    # Step 1: Get camera frame
    frame = capture_b64(quality=80)
    if not frame:
        return JSONResponse({"error": "Camera unavailable", "step": "capture"}, status_code=503)
    
    # Step 2: Send to Cosmos via NIS Protocol
    cosmos_result = await cosmos_analyze(query)
    if "error" in cosmos_result:
        return JSONResponse({
            "error": cosmos_result["error"],
            "step": "cosmos",
            "image_base64": frame,
        }, status_code=200)  # Return 200 so dashboard can still show image
    
    # Step 3: Parse action recommendations + use Ollama to improve them
    recommendations = cosmos_result.get("action_recommendations", [])
    scene_desc = cosmos_result.get("scene_description", "")
    log.info("Cosmos: %d actions | conf=%.2f | scene=%s",
             len(recommendations), cosmos_result.get("confidence", 0), scene_desc[:60])
    
    # Use Ollama to get better physical arm actions from scene description
    known_recs = [r for r in recommendations if _normalize_action(r)]
    if not known_recs:
        log.info("No recognized arm actions, asking Ollama to plan...")
        ollama_actions = await _ollama_plan_arm_actions(scene_desc, recommendations)
        if ollama_actions:
            log.info("Ollama planned: %s", ollama_actions)
            recommendations = ollama_actions
        elif not recommendations:
            # Final fallback: safe default sequence if nothing else
            recommendations = ["inspect", "reach"]
    
    # Step 4: Execute on arm (if enabled and arm connected)
    arm_port = get_xarm_port()
    executed_actions = []
    skipped_actions = []
    
    if execute and arm_port and recommendations:
        # Broadcast that we're starting arm execution
        await bus.broadcast("cosmos_arm", {
            "phase": "start",
            "actions": recommendations[:max_actions],
            "confidence": cosmos_result.get("confidence", 0),
        })
        
        for action in recommendations[:max_actions]:
            result = await arm_execute_action(action, speed)
            if result["executed"]:
                executed_actions.append(result)
                await bus.broadcast("hardware", {
                    "type": "xarm", "action": action,
                    "source": "cosmos", "confidence": cosmos_result.get("confidence", 0),
                })
                await asyncio.sleep(0.3)  # Brief pause between actions
            else:
                skipped_actions.append(result)
                log.debug("Skipped action %s: %s", action, result.get("reason"))
        
        await bus.broadcast("cosmos_arm", {
            "phase": "done",
            "executed": len(executed_actions),
            "skipped": len(skipped_actions),
        })
    elif not arm_port:
        log.warning("Cosmos-Arm: arm not connected, skipping execution")
    
    response = {
        "image_base64": frame,
        "scene_description": scene_desc,
        "confidence": cosmos_result.get("confidence", 0),
        "action_recommendations": recommendations,
        "arm": {
            "connected": bool(arm_port),
            "device": arm_port,
            "executed": len(executed_actions) if execute else 0,
            "actions_run": [a["action"] for a in executed_actions],
            "actions_skipped": [a["action"] for a in skipped_actions],
        },
        "cosmos": cosmos_result,
    }
    
    # Broadcast full result via WebSocket for real-time dashboard update
    await bus.broadcast("cosmos", {
        "scene_description": scene_desc,
        "recommendations": recommendations,
        "confidence": cosmos_result.get("confidence", 0),
        "arm_executed": [a["action"] for a in executed_actions],
    })
    
    return JSONResponse(response)


@app.post("/camera/cosmos")
async def camera_cosmos_endpoint(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    query = body.get("query", "What do you see? What should the robot arm do?")
    result = await cosmos_analyze(query)
    if "error" in result:
        raise HTTPException(status_code=503, detail=result["error"])
    return result

# ── xArm endpoints ────────────────────────────────────────────────────────────
@app.post("/xarm/move")
async def xarm_move(request: Request):
    body = await request.json()
    servo_id = body.get("servo_id", "all")
    angle = float(body.get("angle", 0))
    speed = int(body.get("speed", 800))
    port = get_xarm_port()
    if not port:
        raise HTTPException(status_code=503, detail="xArm not connected")
    if str(servo_id).lower() == "all":
        ok = await arm_move_all_safe({i+1: angle for i in range(6)}, speed)
    else:
        ok = await arm_move_safe(servo_id, angle, speed)
    if not ok:
        raise HTTPException(status_code=500, detail="Move failed")
    await bus.broadcast("hardware", {"type": "xarm", "action": "move",
                                      "servo": servo_id, "angle": angle})
    return {"ok": True, "status": "ok", "servo_id": servo_id, "angle": angle, "port": port}

@app.post("/xarm/gripper")
async def xarm_gripper(request: Request):
    body = await request.json()
    action = body.get("action", "open")
    angle = 120 if action == "open" else 0
    try:
        ok = await asyncio.wait_for(arm_move_safe(6, angle, 600), timeout=5.0)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=503, detail="Arm busy — try again")
    if not ok:
        raise HTTPException(status_code=500, detail="Gripper failed")
    await bus.broadcast("hardware", {"type": "xarm", "action": f"gripper_{action}"})
    _update_servo_state(6, angle)
    return {"ok": True, "status": "ok", "action": action, "angle": angle}

@app.get("/xarm/status")
async def ep_xarm_status():
    """Return xArm connection status, servo positions, and last action."""
    port = get_xarm_port()
    state = get_servo_state()
    base = {
        "servo_positions": state.get("positions", {}),
        "last_preset": _last_preset,
        "last_action_ts": _last_action_ts,
        "presets_available": list(PRESETS.keys()),
    }
    if port and "hidraw" in port:
        return JSONResponse({"connected": True, "device": port, "interface": "USB HID",
                "model": "Hiwonder xArm 1.6", "vid": "0x0483", "pid": "0x5750", **base})
    elif port:
        return JSONResponse({"connected": True, "device": port, "interface": "serial", **base})
    return JSONResponse({"connected": False, "device": None, **base})

@app.post("/xarm/home")
async def ep_xarm_home(req: Request):
    """Move arm to home position."""
    result = await preset_move("home", 1000)
    if result["ok"]:
        await bus.broadcast("hardware", {"type": "xarm", "action": "home"})
        return JSONResponse({"ok": True, "status": "ok", "device": get_xarm_port()})
    return JSONResponse({"status": "error", "message": result.get("error", "Move failed")})

@app.post("/xarm/stop")
async def ep_xarm_stop(req: Request):
    """Emergency stop - move all servos to home position."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"ok": True, "status": "stopped", "note": "arm not connected"})
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    arm.stop()
                except Exception:
                    pass
                finally:
                    arm.disconnect()
        await bus.broadcast("hardware", {"type": "xarm", "action": "stop"})
        return JSONResponse({"ok": True, "status": "stopped", "device": port})
    except Exception as e:
        log.error("xarm_stop error: %s", e)
        return JSONResponse({"ok": True, "status": "stopped", "error": str(e)})

@app.post("/xarm/sequence")
async def xarm_sequence(request: Request):
    body = await request.json()
    port = get_xarm_port()
    if not port:
        raise HTTPException(status_code=404, detail="xArm not found")
    steps = body.get("steps", [])
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        for step in steps:
            arm.move_servo(step.get("servo", 1), step.get("angle", 0), step.get("speed", 500))
            time.sleep(step.get("delay", 0.3))
        arm.disconnect()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    await bus.broadcast("hardware", {"type": "xarm", "action": "sequence", "steps": len(steps)})
    return {"status": "ok", "steps_executed": len(steps)}


# ══════════════════════════════════════════════════════════════════════════════
# /arm/* — Named-position API (touch poses + group servo moves)
# This is the canonical ARM control layer used by the NIS CLI, dashboard, and
# NeuroKernel agents.  All positions are stored in servo units (0–1000).
# ══════════════════════════════════════════════════════════════════════════════

import json as _json
import pathlib as _pathlib

_TOUCH_POSE_FILE = _pathlib.Path("/opt/neurolinux/touch_poses.json")
_touch_poses: dict = {}          # name -> {servo_id: value}
_training_mode: bool = False
_training_frames: list = []


_DEFAULT_TOUCH_POSES: dict = {
    # 17×20.5 cm workspace-ready positions (servo units 0-1000).
    # S1=Gripper(100=open,550=closed), S2=Shoulder(low=forward), S3=Elbow,
    # S4=WristYaw, S5=WristPitch(high=down), S6=BaseRotate(100=left,350=ctr,850=right)
    "home":      {"1": 500, "2": 484, "3": 433, "4": 500, "5": 432, "6": 350},
    "attention": {"1": 500, "2": 500, "3": 400, "4": 500, "5": 400, "6": 350},
    "inspect":   {"1": 500, "2": 625, "3": 485, "4": 500, "5": 335, "6": 500},
    "pick_table":{"1": 500, "2": 258, "3": 733, "4": 500, "5": 850, "6": 500},
    "lift_grip": {"1": 550, "2": 625, "3": 485, "4": 500, "5": 335, "6": 500},
    "place_bin": {"1": 550, "2": 370, "3": 720, "4": 380, "5": 680, "6": 240},
}


def _load_touch_poses() -> None:
    global _touch_poses
    # Always start with safe defaults so home is never all-zeros
    _touch_poses = dict(_DEFAULT_TOUCH_POSES)
    if _TOUCH_POSE_FILE.exists():
        try:
            disk = _json.loads(_TOUCH_POSE_FILE.read_text())
            # Merge: disk overrides defaults (preserves user calibration)
            _touch_poses.update(disk)
        except Exception:
            pass


def _save_touch_poses() -> None:
    try:
        _TOUCH_POSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        _TOUCH_POSE_FILE.write_text(_json.dumps(_touch_poses, indent=2))
    except Exception as _e:
        log.warning("Could not save touch poses: %s", _e)


# Load on module import
_load_touch_poses()


async def _arm_group_move_raw(positions: dict, duration_ms: int = 800) -> dict:
    """
    Move multiple servos simultaneously using raw servo-unit values (0–1000).
    positions: {servo_id_str_or_int: value_0_to_1000}
    """
    port = get_xarm_port()
    if not port:
        return {"ok": False, "error": "xArm not connected"}
    duration_s = duration_ms / 1000.0
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if not arm.connect():
                return {"ok": False, "error": "HID connect failed"}
            try:
                # Use set_positions() so all servos move simultaneously
                arm.set_positions({int(k): int(v) for k, v in positions.items()},
                                  int(duration_ms))
            finally:
                arm.disconnect()
        else:
            # Serial / angle-based fallback: map 0–1000 → 0–240 degrees
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            try:
                for sid, val in positions.items():
                    angle_deg = int(val) * 240 / 1000
                    arm.move_servo(int(sid), angle_deg, int(duration_ms))
            finally:
                arm.disconnect()
        await asyncio.sleep(duration_s + 0.05)
        return {"ok": True, "positions": {str(k): v for k, v in positions.items()},
                "duration_ms": duration_ms}
    except Exception as _e:
        log.error("arm_group_move_raw error: %s", _e)
        return {"ok": False, "error": str(_e)}


async def _arm_move_to_touch_pose(name: str) -> dict:
    """Move arm to a saved named position (touch pose)."""
    pose = _touch_poses.get(name)
    if pose is None:
        # Fallback to angle-based preset
        result = await preset_move(name, speed=900)
        if result["ok"]:
            return {"ok": True, "name": name, "source": "preset"}
        return {"ok": False, "error": f"Named position '{name}' not found"}
    result = await _arm_group_move_raw(pose, duration_ms=900)
    result["name"] = name
    result["source"] = "touch_pose"
    return result


@app.post("/arm/group_move")
async def arm_group_move(request: Request):
    """
    Move multiple servos simultaneously using servo-unit values (0–1000).
    Body: { "positions": {"1": 500, "6": 300}, "duration_ms": 800 }
    """
    body = await request.json()
    positions = body.get("positions", {})
    duration_ms = int(body.get("duration_ms", 800))
    if not positions:
        raise HTTPException(status_code=400, detail="positions required")
    result = await _arm_group_move_raw(positions, duration_ms)
    if not result["ok"]:
        raise HTTPException(status_code=503, detail=result.get("error", "Move failed"))
    await bus.broadcast("hardware", {"type": "arm", "action": "group_move",
                                      "positions": positions})
    return JSONResponse(result)


@app.post("/arm/move")
async def arm_move_compat(request: Request):
    """
    Single-servo move compatible with both angle and servo-unit conventions.
    Body: { "positions": {sid: val}, "duration_ms": 800 }
       or { "servo_id": 1, "angle": 120, "speed": 800 }   (legacy)
    """
    body = await request.json()
    if "positions" in body:
        result = await _arm_group_move_raw(body["positions"],
                                           int(body.get("duration_ms", 800)))
    else:
        sid   = body.get("servo_id", "all")
        angle = float(body.get("angle", 0))
        speed = int(body.get("speed", 800))
        if str(sid).lower() == "all":
            result_ok = await arm_move_all_safe({i+1: angle for i in range(6)}, speed)
        else:
            result_ok = await arm_move_safe(sid, angle, speed)
        result = {"ok": result_ok}
    if not result["ok"]:
        raise HTTPException(status_code=503, detail=result.get("error", "Move failed"))
    return JSONResponse(result)


@app.post("/arm/named/{name}")
async def arm_named_position(name: str):
    """Move arm to a named position (touch pose or preset fallback)."""
    result = await _arm_move_to_touch_pose(name)
    if not result["ok"]:
        raise HTTPException(status_code=404 if "not found" in result.get("error", "") else 503,
                            detail=result.get("error", "Move failed"))
    await bus.broadcast("hardware", {"type": "arm", "action": "named", "name": name})
    return JSONResponse(result)


@app.post("/arm/gripper/open")
async def arm_gripper_open():
    """Open the gripper (S1 servo to ~100 = fully open)."""
    result = await _arm_group_move_raw({"1": 100}, duration_ms=500)
    if not result["ok"]:
        raise HTTPException(status_code=503, detail=result.get("error"))
    await bus.broadcast("hardware", {"type": "arm", "action": "gripper_open"})
    return JSONResponse({"ok": True, "action": "open", "servo": 1, "value": 100})


@app.post("/arm/gripper/close")
async def arm_gripper_close():
    """Close the gripper (S1 servo to ~550 = closed)."""
    result = await _arm_group_move_raw({"1": 550}, duration_ms=500)
    if not result["ok"]:
        raise HTTPException(status_code=503, detail=result.get("error"))
    await bus.broadcast("hardware", {"type": "arm", "action": "gripper_close"})
    return JSONResponse({"ok": True, "action": "close", "servo": 1, "value": 550})


@app.post("/arm/wave")
async def arm_wave():
    """Friendly wave motion using base rotation."""
    port = get_xarm_port()
    if not port:
        raise HTTPException(status_code=503, detail="xArm not connected")
    for val in [200, 500, 200, 500, 300]:
        await _arm_group_move_raw({"6": val}, duration_ms=400)
        await asyncio.sleep(0.45)
    await _arm_move_to_touch_pose("home")
    await bus.broadcast("hardware", {"type": "arm", "action": "wave"})
    return JSONResponse({"ok": True, "action": "wave"})


@app.post("/arm/stop")
async def arm_stop():
    """Emergency stop."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"ok": True, "status": "stopped", "note": "arm not connected"})
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    arm.stop()
                finally:
                    arm.disconnect()
        await bus.broadcast("hardware", {"type": "arm", "action": "stop"})
        return JSONResponse({"ok": True, "status": "stopped"})
    except Exception as _e:
        return JSONResponse({"ok": True, "status": "stopped", "error": str(_e)})


@app.post("/arm/save_touch_pose")
async def arm_save_touch_pose(request: Request):
    """
    Save a named touch pose. Three modes:
      1. Body positions provided  → {"name": "pick_table", "positions": {"1": 500, "6": 300}}
         Saves the given servo-unit values directly (used by tune_pick.py and calibration scripts).
      2. No positions in body     → {"name": "pick_table"}
         Reads current PHYSICAL arm position from hardware (HID readback), falls back
         to software-tracked state.
      3. Multiple poses           → {"poses": {"pick_table": {"1":500,...}, "home": {...}}}
         Bulk-save multiple named positions in one request (used by load_calibration).
    All values must be in servo units (0–1000).
    """
    body = await request.json()

    # ── Bulk-save path ────────────────────────────────────────────────────────
    if "poses" in body:
        saved = {}
        for pname, pvals in body["poses"].items():
            _touch_poses[pname] = {str(k): int(v) for k, v in pvals.items()}
            saved[pname] = _touch_poses[pname]
        _save_touch_poses()
        log.info("Bulk-saved %d touch poses: %s", len(saved), list(saved.keys()))
        return JSONResponse({"ok": True, "saved": saved, "count": len(saved)})

    # ── Single-pose path ──────────────────────────────────────────────────────
    name = body.get("name", "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="'name' or 'poses' required")

    positions: dict = {}

    # Priority 1: caller supplied explicit positions (servo units)
    if "positions" in body:
        positions = {str(k): int(v) for k, v in body["positions"].items()}
        source = "body"
    else:
        # Priority 2: hardware readback (HID)
        port = get_xarm_port()
        if port and "hidraw" in port:
            try:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                if arm.connect():
                    try:
                        hw_pos = arm.get_positions()
                        if hw_pos:
                            positions = {str(k): int(v) for k, v in hw_pos.items()}
                            source = "hardware"
                    finally:
                        arm.disconnect()
            except Exception:
                pass

        # Priority 3: software-tracked state
        if not positions:
            state = get_servo_state()
            sw_pos = state.get("positions", {})
            if sw_pos:
                positions = {str(k): int(v) for k, v in sw_pos.items()}
                source = "software_state"

    if not positions:
        raise HTTPException(
            status_code=503,
            detail="Cannot determine arm position. Either provide 'positions' in body, "
                   "connect the arm via USB, or move the arm first."
        )

    _touch_poses[name] = positions
    _save_touch_poses()
    log.info("Saved touch pose '%s' [%s]: %s", name, source, positions)
    await bus.broadcast("hardware", {"type": "arm", "action": "save_pose",
                                      "name": name, "source": source})
    return JSONResponse({"ok": True, "name": name, "positions": positions, "source": source})


@app.get("/arm/touch_poses")
async def arm_touch_poses():
    """List all saved named positions (touch poses)."""
    _load_touch_poses()
    # Return both 'poses' and 'touch_poses' keys for backward compatibility
    return JSONResponse({
        "ok": True,
        "poses": _touch_poses,
        "touch_poses": _touch_poses,
        "count": len(_touch_poses),
    })


@app.post("/arm/train")
async def arm_train_start():
    """Start training mode — arm goes compliant so you can move it by hand."""
    global _training_mode, _training_frames
    _training_mode = True
    _training_frames = []
    port = get_xarm_port()
    if port and "hidraw" in port:
        try:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    arm.torque_off()   # Release servo torque for manual positioning
                finally:
                    arm.disconnect()
        except Exception:
            pass
    return JSONResponse({"ok": True, "status": "training",
                          "message": "Move arm by hand, then POST /arm/save_touch_pose"})


@app.post("/arm/train/stop")
async def arm_train_stop():
    """Stop training mode — servos re-engage."""
    global _training_mode
    _training_mode = False
    port = get_xarm_port()
    if port and "hidraw" in port:
        try:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    arm.torque_on()
                finally:
                    arm.disconnect()
        except Exception:
            pass
    return JSONResponse({"ok": True, "status": "idle",
                          "message": "Training stopped. Servos re-engaged."})


@app.post("/arm/load_calibration")
async def arm_load_calibration(request: Request):
    """
    Push a full calibration set to the Pi without SSH.
    Body: { "poses": { "home": {"1":500,...}, "pick_table": {...}, ... } }
    Merges with any existing touch poses (does not delete unmentioned poses).

    Typical use:
      python push_calibration.py --pi 192.168.1.163
    """
    body = await request.json()
    poses = body.get("poses", {})
    if not poses:
        raise HTTPException(status_code=400, detail="'poses' dict required")

    _load_touch_poses()   # Reload latest from disk first
    merged = dict(_touch_poses)
    for pname, pvals in poses.items():
        merged[pname] = {str(k): int(v) for k, v in pvals.items()}

    _touch_poses.clear()
    _touch_poses.update(merged)
    _save_touch_poses()

    log.info("Loaded calibration: %d poses total, %d new/updated",
             len(merged), len(poses))
    await bus.broadcast("hardware", {
        "type": "arm", "action": "calibration_loaded",
        "poses": list(poses.keys()), "total": len(merged),
    })
    return JSONResponse({
        "ok": True,
        "loaded": list(poses.keys()),
        "total_poses": len(merged),
        "all_poses": list(merged.keys()),
    })


@app.post("/arm/action_group/{group_id}/run")
async def arm_action_group_run(group_id: int, request: Request):
    """
    Trigger an action group stored in the xArm controller.
    group_id 1 = remote-controller Position 1 (user's saved HOME for 17x20.5 cm workspace).
    group_id 2 = remote Position 2 (left), 3 = right, etc.
    After running, returns the hardware servo positions (true memory positions).
    """
    port = get_xarm_port()
    if not port:
        return JSONResponse({"ok": False, "error": "xArm not connected"})

    body = {}
    try:
        body = await request.json()
    except Exception:
        pass
    count = int(body.get("count", 1))

    # CMD_ACTION_GROUP_RUN: 55 AA len(4) cmd(0x06) group_id count_lo count_hi checksum
    # (Hiwonder BusServo protocol extension for storing poses via remote controller)
    cmd   = 0x06
    length = 5  # cmd + group_id + count_lo + count_hi
    c_lo  = count & 0xFF
    c_hi  = (count >> 8) & 0xFF
    raw   = [0x55, 0xAA, length, cmd, group_id, c_lo, c_hi]
    chk   = sum(raw[2:]) & 0xFF
    raw.append(chk)

    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if not arm.connect():
                return JSONResponse({"ok": False, "error": f"Cannot open {port}"})
            try:
                # Write raw action-group-run packet
                if hasattr(arm, "_dev") and arm._dev:
                    arm._dev.write(bytes(raw))
                elif hasattr(arm, "dev") and arm.dev:
                    arm.dev.write(bytes(raw))
                else:
                    return JSONResponse({"ok": False, "error": "HID device not accessible for raw write"})
            finally:
                arm.disconnect()
        else:
            import serial as _ser
            with _ser.Serial(port, 9600, timeout=1) as s:
                s.write(bytes(raw))

        await asyncio.sleep(2.5)   # wait for arm to reach memory position

        # Read hardware positions after movement
        hw_pos = {}
        if "hidraw" in port:
            try:
                from xarm_hid import XArmHID
                arm2 = XArmHID(dev=port)
                if arm2.connect():
                    try:
                        hw_pos = {str(k): v for k, v in (arm2.get_positions() or {}).items()
                                  if v is not None}
                    finally:
                        arm2.disconnect()
            except Exception:
                pass

        await bus.broadcast("hardware", {
            "type": "arm", "action": "action_group_run",
            "group_id": group_id, "positions": hw_pos,
        })
        return JSONResponse({
            "ok": True,
            "group_id": group_id,
            "count": count,
            "positions": hw_pos,
            "note": "Positions read from hardware after action group execution",
        })

    except Exception as e:
        log.error("action_group_run error: %s", e)
        return JSONResponse({"ok": False, "error": str(e)})


@app.post("/arm/raw_hid")
async def arm_raw_hid(request: Request):
    """
    Send raw bytes to the xArm HID device.
    Body: { "bytes": [0x55, 0xAA, ...] }
    Used by Cosmos calibration for action group triggers and diagnostics.
    """
    port = get_xarm_port()
    if not port or "hidraw" not in port:
        return JSONResponse({"ok": False, "error": "HID device not connected"})

    body = await request.json()
    raw = body.get("bytes", [])
    if not raw:
        raise HTTPException(status_code=400, detail="'bytes' list required")

    try:
        from xarm_hid import XArmHID
        arm = XArmHID(dev=port)
        if not arm.connect():
            return JSONResponse({"ok": False, "error": f"Cannot open {port}"})
        try:
            dev = getattr(arm, "_dev", None) or getattr(arm, "dev", None)
            if dev:
                dev.write(bytes(raw))
                return JSONResponse({"ok": True, "bytes_sent": len(raw)})
            return JSONResponse({"ok": False, "error": "HID device not directly accessible"})
        finally:
            arm.disconnect()
    except Exception as e:
        log.error("raw_hid error: %s", e)
        return JSONResponse({"ok": False, "error": str(e)})


@app.get("/arm/status")
async def arm_status():
    """Return arm connection status and all saved named positions."""
    port = get_xarm_port()
    _load_touch_poses()
    state = get_servo_state()
    # Read current positions from hardware if possible
    hw_pos = {}
    if port and "hidraw" in port:
        try:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    hw_pos = {str(k): v for k, v in (arm.get_positions() or {}).items()
                              if v is not None}
                finally:
                    arm.disconnect()
        except Exception:
            pass
    return JSONResponse({
        # Fields matching the old Pi agent format (backward compat)
        "connected": bool(port),
        "simulation": False,
        "port": "USB HID" if port and "hidraw" in port else (port or "disconnected"),
        "positions": hw_pos or state.get("positions", {}),
        # New extended fields
        "device": port,
        "touch_poses": list(_touch_poses.keys()),
        "touch_poses_count": len(_touch_poses),
        "training_mode": _training_mode,
        "servo_state": state,
    })


@app.get("/camera/status")
async def camera_status_ep():
    """Return camera status with type and availability."""
    info = get_camera_info()
    return JSONResponse({
        "available": info.get("available", False),
        "type": info.get("type", "none"),
        "device": info.get("device", None),
        "resolution": info.get("resolution", None),
    })


# ── Pick-and-place pipeline (full embodiment demo) ────────────────────────────

async def _pick_and_place_pipeline(speed_ms: int = 900) -> dict:
    """
    Full pick-and-place sequence with gripper control.

    Step  Action          Description
    ----  --------------- -----------------------------------------------
      1   home            Return to home (neutral, gripper open)
      2   inspect         Survey workspace from above
      3   open_gripper    Ensure gripper is fully open before descent
      4   pick_table      Lower arm to object (gripper open, aligned)
      5   close_gripper   Grip the object (S1 → 550)
      6   lift_grip       Raise arm while maintaining grip
      7   place_bin       Move to bin (still gripping)
      8   open_gripper    Release object into bin
      9   home            Return home

    Returns step-by-step result dict with ok/fail status per step.
    """
    # Each entry: ("type", "value", "description")
    # type = "pose" | "gripper_open" | "gripper_close"
    SEQUENCE = [
        ("pose",         "home",          "Return to home"),
        ("pose",         "inspect",       "Inspect workspace from above"),
        ("gripper_open", None,            "Open gripper — ready to pick"),
        ("pose",         "pick_table",    "Lower to object (aligned)"),
        ("gripper_close",None,            "Grip object"),
        ("pose",         "lift_grip",     "Lift object"),
        ("pose",         "place_bin",     "Move to bin (maintaining grip)"),
        ("gripper_open", None,            "Release object into bin"),
        ("pose",         "home",          "Return home"),
    ]

    steps = []
    all_ok = True

    for step_type, value, desc in SEQUENCE:
        if step_type == "pose":
            result = await _arm_move_to_touch_pose(value)
            steps.append({
                "pose": value, "type": "pose", "description": desc,
                "ok": result["ok"],
                "detail": result.get("error", result.get("source", "ok")),
            })
            if not result["ok"]:
                all_ok = False
                log.warning("Pick-and-place failed at pose '%s': %s", value, result.get("error"))
                break
            await asyncio.sleep(speed_ms / 1000.0)

        elif step_type == "gripper_open":
            r = await _arm_group_move_raw({"1": 100}, duration_ms=500)
            steps.append({
                "pose": "gripper_open", "type": "gripper", "description": desc,
                "ok": r["ok"],
                "detail": r.get("error", "ok"),
            })
            if not r["ok"]:
                all_ok = False
                log.warning("Pick-and-place: gripper open failed: %s", r.get("error"))
                break
            await asyncio.sleep(0.6)

        elif step_type == "gripper_close":
            r = await _arm_group_move_raw({"1": 550}, duration_ms=500)
            steps.append({
                "pose": "gripper_close", "type": "gripper", "description": desc,
                "ok": r["ok"],
                "detail": r.get("error", "ok"),
            })
            if not r["ok"]:
                all_ok = False
                log.warning("Pick-and-place: gripper close failed: %s", r.get("error"))
                break
            await asyncio.sleep(0.6)

    failed_step = next((s["pose"] for s in steps if not s["ok"]), None)
    return {
        "ok": all_ok,
        "steps": steps,
        "total": len(steps),
        "summary": "Pick-and-place complete" if all_ok else f"Failed at '{failed_step}'",
    }


@app.post("/arm/pick_and_place")
async def arm_pick_and_place(request: Request):
    """Run the full pick-and-place demo sequence."""
    body: dict = {}
    try:
        body = await request.json()
    except Exception:
        pass
    speed = int(body.get("speed_ms", 900))
    result = await _pick_and_place_pipeline(speed)
    await bus.broadcast("hardware", {"type": "arm", "action": "pick_and_place",
                                      "ok": result["ok"], "steps": len(result["steps"])})
    if not result["ok"]:
        return JSONResponse({**result, "status": "error"}, status_code=200)
    return JSONResponse({**result, "status": "complete"})


# ── Update handle_chat to use named positions ─────────────────────────────────

_NAMED_POSE_PHRASES = {
    "home":       ["go home", "arm home", "return home", "reset arm", "home position"],
    "inspect":    ["inspect", "look down", "examine", "inspection position"],
    "pick_table": ["pick position", "go to pick", "pick table", "above object"],
    "lift_grip":  ["lift", "lift with grip", "lift object", "carry"],
    "place_bin":  ["place", "place in bin", "drop in bin", "put down", "deposit"],
}


# ── Offline LLM endpoint ──────────────────────────────────────────────────────
@app.post("/offline/chat")
async def offline_chat_endpoint(request: Request):
    """Chat using local Ollama model (no network needed)."""
    body = await request.json()
    message = body.get("message", "")
    if not message:
        raise HTTPException(status_code=400, detail="message required")
    
    status = get_offline_status() if OFFLINE_LLM_OK else {}
    if not status.get("model_ready"):
        # Start pull in background
        if OFFLINE_LLM_OK:
            asyncio.create_task(pull_model_if_needed())
        return {"response": f"Offline model not ready. Ollama: {'installed' if status.get('ollama_installed') else 'installing'}. Try again in a few minutes.",
                "offline": False, "status": status}
    
    try:
        resp = await asyncio.wait_for(
            offline_chat(message, body.get("system")), timeout=60.0
        )
    except asyncio.TimeoutError:
        return {"response": "Offline model timed out (60s). Try a shorter message.",
                "offline": True, "model": status.get("model"), "timeout": True}
    return {"response": resp or "No response from offline model.", "offline": True,
            "model": status.get("model")}

@app.get("/offline/status")
async def offline_status_endpoint():
    status = get_offline_status() if OFFLINE_LLM_OK else {"error": "offline_llm module not loaded"}
    return status

@app.post("/offline/pull")
async def offline_pull():
    """Trigger model download."""
    if OFFLINE_LLM_OK:
        asyncio.create_task(pull_model_if_needed())
        return {"status": "pulling", "model": "qwen2.5:0.5b"}
    return {"status": "error", "message": "offline_llm not available"}

# ── System control ────────────────────────────────────────────────────────────
@app.post("/system/restart")
async def system_restart(request: Request):
    body = await request.json()
    service = body.get("service", "")
    allowed = {"neurolinux-agent", "neurolinux-core", "neurolinux-camera",
                "neurolinux-vision", "docker", "ollama", "redis-server", "neurohub-ui"}
    if service not in allowed:
        raise HTTPException(status_code=400, detail=f"Unknown service. Allowed: {allowed}")
    log.info(f"system/restart: {service}")
    await bus.broadcast("hardware", {"type": "system", "action": "service_restart", "service": service})
    # Run async so response can be sent before the Pi goes down
    async def _run():
        await asyncio.sleep(1)
        subprocess.Popen(["sudo", "systemctl", "restart", service])
    asyncio.create_task(_run())
    return {"status": "restarting", "service": service}

# ── WebSocket Gateway ─────────────────────────────────────────────────────────
@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await bus.connect(ws)
    log.info("WS client connected")
    try:
        sys_data = sysinfo()
        await ws.send_text(json.dumps({
            "type": "event", "event": "connected",
            "payload": {"version": VERSION, "system": sys_data,
                        "skills": [s["name"] for s in skills.get_all()],
                        "camera": get_camera_info()},
            "ts": datetime.utcnow().isoformat(),
        }))
    except Exception:
        pass

    try:
        while True:
            data = await ws.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "req":
                    method = msg.get("method", "")
                    params = msg.get("params", {})
                    req_id = msg.get("id")
                    result = {}
                    if method == "chat":
                        result = await handle_chat(params.get("message", ""),
                                                   params.get("session", "main"),
                                                   params.get("context", {}),
                                                   params.get("offline", False))
                    elif method == "system":
                        result = sysinfo()
                    elif method == "skills.list":
                        result = {"skills": skills.get_all()}
                    elif method == "camera.snapshot":
                        b64 = capture_b64(70)
                        result = {"image_base64": b64, "ok": b64 is not None}
                    elif method == "cosmos":
                        result = await cosmos_analyze(params.get("query", "What do you see?"))
                    elif method == "offline.status":
                        result = get_offline_status() if OFFLINE_LLM_OK else {}
                    await ws.send_text(json.dumps({
                        "type": "res", "id": req_id, "ok": True,
                        "payload": result, "ts": datetime.utcnow().isoformat(),
                    }))
            except json.JSONDecodeError:
                pass
    except WebSocketDisconnect:
        bus.disconnect(ws)
        log.info("WS client disconnected")
    except Exception as e:
        log.warning(f"WS error: %s", e)
        bus.disconnect(ws)

# ── Background tasks ──────────────────────────────────────────────────────────
async def heartbeat_task():
    """System heartbeat every 10s + camera frame push every 3s."""
    last_cam_push = 0
    while True:
        await asyncio.sleep(5)
        if not bus._clients:
            continue
        try:
            d = sysinfo()
            await bus.broadcast("heartbeat", {
                "cpu_pct": d["cpu_pct"], "mem_pct": d["mem_pct"],
                "temp": d["temp"], "services": d["services"],
                "xarm": d["xarm"]["detected"], "camera": d["camera"],
                "offline_llm": d.get("offline_llm", {}),
                "nis_reachable": d.get("nis_reachable", False),
                "nis_url": d.get("nis_url", ""),
                "docker_installed": d.get("docker_installed", False),
                "docker_version": d.get("docker_version", ""),
                "disk": d.get("disk", ""),
                "ip": d.get("ip", ""),
                "mem_str": d.get("mem_str", ""),
                "uptime": d.get("uptime", ""),
                "hostname": d.get("hostname", ""),
                "skills_loaded": d.get("skills_loaded", 0),
            })
        except Exception as e:
            log.debug(f"Heartbeat error: {e}")
        
        # Push camera frame every 3s to WebSocket clients
        now = time.monotonic()
        if now - last_cam_push > 3.0 and CAMERA_OK:
            try:
                b64 = capture_b64(quality=60)
                if b64:
                    await bus.broadcast("camera_frame", {
                        "image_base64": b64,
                        "ts": datetime.utcnow().isoformat(),
                    })
                    last_cam_push = now
            except Exception:
                pass

@app.on_event("startup")
async def startup():
    asyncio.create_task(heartbeat_task())
    # Check YOLO vision agent availability
    await _check_vision_agent()
    # Start offline model pull in background
    if OFFLINE_LLM_OK:
        asyncio.create_task(pull_model_if_needed())
    # Initialize Cosmos Cookoff
    if COOKOFF_OK:
        cosmos_cookoff.init_cookoff(
            broadcast_fn=bus.broadcast,
            capture_fn=capture_b64,
            arm_execute_fn=arm_execute_action,
            arm_preset_fn=preset_move,
            offline_chat_fn=offline_chat if OFFLINE_LLM_OK else None,
        )
        log.info("Cosmos Cookoff: initialized")
    log.info("NeuroLinux Agent Gateway v%s started", VERSION)
    log.info("Camera: %s", get_camera_info())
    log.info("Skills: %s", [s["name"] for s in skills.get_all()])
    log.info("NIS Protocol: %s", NIS_URL)
    log.info("Vision Agent (YOLO): %s at %s", 'OK' if VISION_OK else 'unavailable', VISION_AGENT_URL)

# ── Cosmos Cookoff Endpoints ──────────────────────────────────────────────────
@app.get("/cookoff/status")
async def cookoff_status():
    """Return full Cosmos Cookoff pipeline status."""
    if not COOKOFF_OK:
        return JSONResponse({"error": "Cosmos Cookoff module not loaded"}, status_code=503)
    return JSONResponse(cosmos_cookoff.get_cookoff_status())

@app.post("/cookoff/initialize")
async def cookoff_initialize(request: Request):
    """Initialize the Cosmos pipeline on NIS Protocol."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    result = await cosmos_cookoff.cosmos.initialize(body or None)
    if not result.get("error"):
        cosmos_cookoff.state.initialized = True
        cosmos_cookoff.state.cosmos_model = result.get("model", "cosmos-1.0")
    return JSONResponse(result)

@app.post("/cookoff/video/capture/start")
async def cookoff_video_start(request: Request):
    """Start capturing video frames from Pi camera."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    fps = int(body.get("fps", 5))
    max_frames = int(body.get("max_frames", 60))
    result = await cosmos_cookoff.video_capture_start(fps, max_frames)
    return JSONResponse(result)

@app.post("/cookoff/video/capture/stop")
async def cookoff_video_stop():
    """Stop video capture."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    result = await cosmos_cookoff.video_capture_stop()
    return JSONResponse(result)

@app.get("/cookoff/video/frames")
async def cookoff_video_frames(start: int = 0, count: int = 10):
    """Get captured video frames (paginated)."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    return JSONResponse(cosmos_cookoff.video_get_frames(start, count))

@app.post("/cookoff/video/generate")
async def cookoff_video_generate(request: Request):
    """Generate video using Cosmos world foundation model."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    prompt = body.get("prompt", "A robot arm performing a pick and place task")
    use_captured = body.get("use_captured", True)
    duration = float(body.get("duration", 3.0))
    style = body.get("style", "realistic")
    result = await cosmos_cookoff.video_generate(prompt, use_captured, duration, style)
    return JSONResponse(result)

@app.post("/cookoff/video/analyze")
async def cookoff_video_analyze(request: Request):
    """Analyze captured video frames with Cosmos temporal reasoning."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    frames = cosmos_cookoff.state.video_frames
    if not frames:
        return JSONResponse({"error": "No video frames captured. Start capture first."}, status_code=400)
    query = body.get("query", "Analyze the temporal sequence. What changes? What actions should the arm take?")
    fps = body.get("fps", cosmos_cookoff.state.video_fps)
    # Sample frames (max 10 for API)
    step = max(1, len(frames) // 10)
    sampled = frames[::step][:10]
    result = await cosmos_cookoff.cosmos.reason_video(sampled, query, fps)
    return JSONResponse({
        "ok": not result.get("error"),
        "total_frames": len(frames),
        "sampled_frames": len(sampled),
        **result,
    })

@app.post("/cookoff/live/start")
async def cookoff_live_start(request: Request):
    """Start live-time Cosmos reasoning from camera feed."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    interval = float(body.get("interval", 2.0))
    query = body.get("query")
    result = await cosmos_cookoff.live_reasoning_start(interval, query)
    return JSONResponse(result)

@app.post("/cookoff/live/stop")
async def cookoff_live_stop():
    """Stop live reasoning."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    result = await cosmos_cookoff.live_reasoning_stop()
    return JSONResponse(result)

@app.get("/cookoff/live/history")
async def cookoff_live_history(limit: int = 20):
    """Get recent live reasoning history."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    return JSONResponse({"history": cosmos_cookoff.get_live_history(limit)})

@app.post("/cookoff/transfer")
async def cookoff_transfer(request: Request):
    """Apply Cosmos scene/style transfer."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    transfer_type = body.get("type", "scene")
    strength = float(body.get("strength", 0.7))
    source = body.get("source_image")
    target = body.get("target_image")
    result = await cosmos_cookoff.cosmos_transfer(transfer_type, strength, source, target)
    return JSONResponse(result)

@app.post("/cookoff/agent/start")
async def cookoff_agent_start(request: Request):
    """Start the autonomous agentic loop: observe → reason → plan → act → verify."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    goal = body.get("goal", "Inspect the scene and interact with the nearest object")
    max_cycles = int(body.get("max_cycles", 20))
    result = await cosmos_cookoff.agent_start(goal, max_cycles)
    return JSONResponse(result)

@app.post("/cookoff/agent/stop")
async def cookoff_agent_stop():
    """Stop the autonomous agent."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    result = await cosmos_cookoff.agent_stop()
    return JSONResponse(result)

@app.get("/cookoff/agent/history")
async def cookoff_agent_history(limit: int = 50):
    """Get agent cycle history."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    return JSONResponse({"history": cosmos_cookoff.get_agent_history(limit)})

@app.post("/cookoff/cosmos/reason")
async def cookoff_cosmos_reason(request: Request):
    """Single-shot Cosmos reasoning on current camera frame."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    query = body.get("query", "What do you see? What should the robot arm do?")
    b64 = capture_b64(quality=75) or ""
    result = await cosmos_cookoff.cosmos.reason(b64, query)
    cosmos_cookoff.state.total_frames_analyzed += 1
    cosmos_cookoff.state.total_reasoning_calls += 1
    if not result.get("error"):
        cosmos_cookoff.state.last_scene = result.get("scene_description", "")
        cosmos_cookoff.state.last_confidence = result.get("confidence", 0)
        # Add JS-friendly aliases so dashboard can read result directly
        result.setdefault("scene", result.get("scene_description", ""))
        result.setdefault("reasoning", result.get("scene_description", ""))
        result.setdefault("latency_ms", None)
        await bus.broadcast("cookoff_live", {
            "scene": result.get("scene_description", "")[:300],
            "thinking": result.get("reasoning", "")[:400],
            "actions": result.get("action_recommendations", []),
            "confidence": result.get("confidence", 0),
            "source": result.get("source", "cosmos"),
            "frame_number": cosmos_cookoff.state.total_frames_analyzed,
            "image_b64": b64,
        })
    return JSONResponse({"ok": not result.get("error"), "image_b64": b64, **result})

@app.post("/cookoff/cosmos/plan")
async def cookoff_cosmos_plan(request: Request):
    """Create autonomous plan through NIS consciousness API."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    goal = body.get("goal", "")
    if not goal:
        raise HTTPException(status_code=400, detail="goal required")
    observations = body.get("observations", [])
    result = await cosmos_cookoff.cosmos.autonomous_plan(goal, observations)
    return JSONResponse({"ok": not result.get("error"), **result})

@app.post("/cookoff/cosmos/trajectory")
async def cookoff_cosmos_trajectory(request: Request):
    """2D gripper trajectory prediction via Cosmos Reason 2 Action CoT."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    task = body.get("task", "pick up the nearest object")
    b64 = capture_b64(quality=75)
    result = await cosmos_cookoff.cosmos.trajectory(task, b64)
    if not result.get("error"):
        await bus.broadcast("cookoff_live", {
            "type": "trajectory",
            "task": task,
            "trajectory": result.get("trajectory", []),
            "reasoning": result.get("reasoning", "")[:200],
            "source": result.get("model", "cosmos-reason2"),
        })
    return JSONResponse({"ok": not result.get("error"), "image_b64": b64, **result})

@app.post("/cookoff/cosmos/goal-verify")
async def cookoff_cosmos_goal_verify(request: Request):
    """Goal verification with Cosmos Reason 2 chain-of-thought."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    goal = body.get("goal", "")
    last_action = body.get("last_action", None)
    if not goal:
        raise HTTPException(status_code=400, detail="goal required")
    b64 = capture_b64(quality=75)
    result = await cosmos_cookoff.cosmos.goal_verify(goal, b64, last_action)
    await bus.broadcast("agent_phase", {
        "phase": "verify",
        "goal_complete": result.get("goal_complete", False),
        "verification": result.get("verification", result.get("scene_description", ""))[:200],
        "reasoning": result.get("reasoning", "")[:300],
        "source": result.get("source", result.get("model", "cosmos-reason2")),
        "image_b64": b64,
    })
    return JSONResponse({"ok": True, "image_b64": b64, **result})

@app.post("/cookoff/cosmos/plausibility")
async def cookoff_cosmos_plausibility(request: Request):
    """Physical plausibility check via Cosmos Reason 2 (cookbook Physical Plausibility recipe)."""
    if not COOKOFF_OK:
        raise HTTPException(status_code=503, detail="Cosmos Cookoff not loaded")
    body = await request.json()
    description = body.get("description", "")
    context = body.get("context", None)
    if not description:
        raise HTTPException(status_code=400, detail="description required")
    b64 = capture_b64(quality=75)
    # Call H100 /plausibility directly — use same URL as cosmos_cookoff module
    # Route through NIS cosmos/reason — Pi can't reach H100 directly
    if False:  # placeholder — direct H100 path disabled
        pass
    # Use cosmos reason with plausibility query
    query = (
        f"Is the following physically plausible in the real world? "
        f"{description} "
        f"Consider gravity, object stability, collision constraints, and robot kinematics. "
        f"Rate plausibility 0.0-1.0 and explain why."
    )
    result = await cosmos_cookoff.cosmos.reason(b64 or "", query)
    score = result.get("confidence", 0.5)
    return JSONResponse({
        "ok": True,
        "plausible": score >= 0.5,
        "score": round(score, 2),
        "explanation": result.get("scene_description", ""),
        "reasoning": result.get("reasoning", ""),
        "source": result.get("source", "cosmos-fallback"),
        "image_b64": b64,
    })


# ── System management endpoints ───────────────────────────────────────────────
@app.get("/system")
async def system_info_endpoint():
    """Full system info on-demand."""
    return JSONResponse(sysinfo())

@app.post("/system/docker/install")
async def system_docker_install():
    """Install Docker CE on the Pi via apt (runs in background)."""
    async def _install():
        cmds = [
            "apt-get update -qq",
            "apt-get install -y ca-certificates curl gnupg lsb-release",
            "install -m 0755 -d /etc/apt/keyrings",
            "curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg",
            "chmod a+r /etc/apt/keyrings/docker.gpg",
            'echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" > /etc/apt/sources.list.d/docker.list',
            "apt-get update -qq",
            "apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin",
            "systemctl enable docker",
            "systemctl start docker",
            "usermod -aG docker neurolinux 2>/dev/null || true",
        ]
        for cmd in cmds:
            out = sh(f"sudo {cmd} 2>&1")
            log.info(f"docker-install: {cmd[:60]} -> {out[:80]}")
        ver = sh("docker --version 2>/dev/null") or "installed"
        await bus.broadcast("hardware", {"type": "system", "action": "docker_installed", "status": ver})
    asyncio.create_task(_install())
    return JSONResponse({"ok": True, "status": "installing",
                         "message": "Docker installation started. Check Services panel in ~60s."})

@app.post("/system/service/start")
async def system_service_start(request: Request):
    """Start, restart, stop, or enable a systemd service."""
    body = await request.json()
    svc = body.get("service", "")
    action = body.get("action", "start")
    if not svc or "/" in svc or ";" in svc or "&" in svc:
        raise HTTPException(status_code=400, detail="Invalid service name")
    allowed = {"neurolinux-agent", "neurolinux-camera", "neurolinux-core",
                "neurolinux-vision", "docker", "ollama", "redis-server", "neurohub-ui"}
    if svc not in allowed:
        raise HTTPException(status_code=403, detail=f"Service '{svc}' not in allowed list")
    out = sh(f"sudo systemctl {action} {svc} 2>&1")
    status = sh(f"systemctl is-active {svc}")
    await bus.broadcast("hardware", {"type": "system", "action": f"service_{action}",
                                      "service": svc, "status": status})
    return JSONResponse({"ok": True, "service": svc, "action": action,
                         "status": status, "output": out[:200]})

@app.get("/system/nis/probe")
async def system_nis_probe():
    """Probe NIS Protocol: health, version, route count, cookoff routes."""
    import urllib.request as _ur, json as _json
    result: dict = {"url": NIS_URL, "reachable": False}
    try:
        r = _ur.urlopen(f"{NIS_URL}/health", timeout=4)
        health = _json.loads(r.read())
        result.update({"reachable": True, "status": health.get("status"),
                        "version": health.get("version"),
                        "modular_routes": health.get("modular_routes")})
        try:
            r2 = _ur.urlopen(f"{NIS_URL}/openapi.json", timeout=5)
            spec = _json.loads(r2.read())
            paths_dict = spec.get("paths", {})
            all_paths = list(paths_dict.keys())
            cookoff = []
            for p, methods in paths_dict.items():
                if any(k in p for k in ["cookoff", "cosmos", "vision", "robot"]):
                    method = next((m.upper() for m in methods if m in ("get","post","put","delete","patch")), "GET")
                    cookoff.append({"path": p, "method": method})
            result["total_routes"] = len(all_paths)
            result["cookoff_routes"] = cookoff[:20]
        except Exception:
            pass
    except Exception as e:
        result["error"] = str(e)
    return JSONResponse(result)

@app.get("/system/logs")
async def system_logs(service: str = "neurolinux-agent", lines: int = 50):
    """Tail recent journal logs for a service."""
    allowed = {"neurolinux-agent", "neurolinux-camera", "neurolinux-core",
               "docker", "ollama", "redis-server"}
    if service not in allowed:
        raise HTTPException(status_code=403, detail=f"Service '{service}' not in allowed list")
    lines = min(max(lines, 10), 200)
    raw = sh(f"journalctl -u {service} -n {lines} --no-pager --output=short-iso 2>/dev/null")
    entries = []
    for line in raw.strip().splitlines():
        level = "INFO"
        if " ERROR " in line or "[ERROR]" in line:   level = "ERROR"
        elif " WARNING " in line or "[WARNING]" in line: level = "WARN"
        elif " DEBUG " in line or "[DEBUG]" in line:  level = "DEBUG"
        entries.append({"line": line, "level": level})
    return JSONResponse({"service": service, "lines": entries, "count": len(entries)})

@app.post("/system/exec")
async def system_exec(request: Request):
    """Execute a safe system command (reboot/shutdown only)."""
    body = await request.json()
    cmd = body.get("cmd", "").strip()
    allowed = {"sudo reboot", "sudo shutdown -h now", "sudo shutdown -r now"}
    if cmd not in allowed:
        raise HTTPException(status_code=403, detail=f"Command not allowed: {cmd}")
    log.info(f"system/exec: {cmd}")
    await bus.broadcast("hardware", {"type": "system", "action": cmd})
    # Run async so response can be sent before the Pi goes down
    async def _run():
        await asyncio.sleep(1)
        sh(cmd)
    asyncio.create_task(_run())
    return JSONResponse({"ok": True, "cmd": cmd, "message": "Command scheduled"})

# ── Dashboard UI ──────────────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
async def dashboard_ui():
    idx = STATIC_DIR / "index.html"
    if idx.exists():
        return HTMLResponse(content=idx.read_text(encoding="utf-8"))
    return HTMLResponse(f"<h1>NeuroLinux Agent v{VERSION}</h1>"
                       f"<p><a href='/health'>/health</a> | <a href='/skills'>/skills</a></p>")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8085, log_level="info")