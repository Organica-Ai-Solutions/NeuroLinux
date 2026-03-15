"""
Overnight build script:
1. Fix camera feed using picamera2 (not OpenCV) → MJPEG stream + WebSocket frames
2. Wire Cosmos properly with real camera frames
3. Install Ollama + qwen2.5:0.5b for offline LLM
4. Update neurolinux_agent.py with all fixes
5. Update dashboard HTML with live camera stream + BitNet offline mode
"""
import paramiko, time, pathlib, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PI_IP = "192.168.1.163"
OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30, show=True):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready():
            out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    r = out.decode('utf-8', errors='replace').strip()
    if show and r: print(f"    {r[:200]}")
    return r

def push(local_content, remote_path, label=""):
    parts = remote_path.rsplit('/', 1)
    if len(parts) > 1:
        run(f'mkdir -p {parts[0]}', show=False)
    with sftp.open(remote_path, 'w') as f:
        f.write(local_content)
    print(f"  Pushed: {remote_path.split('/')[-1]} {label}")

print("="*60)
print("  NeuroLinux Overnight Build")
print("="*60)

# ============================================================
# STEP 1: Install Ollama for offline LLM (runs in background)
# ============================================================
print("\n[1/5] Installing Ollama for offline BitNet mode...")

# Check if already installed
r = run('which ollama 2>/dev/null || echo MISSING', show=False)
if 'MISSING' in r:
    print("  Downloading Ollama ARM64...")
    # Run in background since it takes time
    install_cmd = (
        "curl -fsSL https://ollama.com/install.sh | sh > /tmp/ollama_install.log 2>&1 &"
        " echo OLLAMA_INSTALL_STARTED"
    )
    r = run(install_cmd, timeout=15)
    print(f"  Ollama install: {r}")
else:
    print(f"  Ollama already installed: {run('ollama --version 2>/dev/null | head -1', show=False)}")

# ============================================================
# STEP 2: Write the new camera service module
# ============================================================
print("\n[2/5] Building camera service (picamera2 + MJPEG)...")

CAMERA_MODULE = r'''#!/usr/bin/env python3
"""
NeuroLinux Camera Service - picamera2-based
Provides:
  - MJPEG stream generator (for FastAPI StreamingResponse)
  - Snapshot capture (returns JPEG bytes or base64)
  - Cosmos vision integration
  - Automatic reconnect on error
"""
import base64
import io
import logging
import threading
import time
from typing import Optional

log = logging.getLogger("neurolinux.camera")

# Camera state
_cam = None
_cam_lock = threading.Lock()
_last_frame: Optional[bytes] = None
_streaming = False
_cam_type = "none"  # "picamera2", "opencv", "none"


def _try_open_picamera2():
    """Try to open camera using picamera2 (IMX708 / Pi Camera 3)."""
    global _cam, _cam_type
    try:
        from picamera2 import Picamera2
        from libcamera import controls as lc
        cam = Picamera2()
        config = cam.create_video_configuration(
            main={"size": (1280, 720), "format": "RGB888"},
            controls={"FrameRate": 30.0},
        )
        cam.configure(config)
        cam.start()
        time.sleep(0.5)  # warm up
        _cam = cam
        _cam_type = "picamera2"
        log.info("Camera: picamera2 (IMX708) 1280x720 @ 30fps")
        return True
    except Exception as e:
        log.warning(f"picamera2 failed: {e}")
        return False


def _try_open_opencv():
    """Fallback: OpenCV with V4L2 (works for USB cameras)."""
    global _cam, _cam_type
    import os
    try:
        import cv2
        # Try common video devices
        for idx in [0, 1, 2, 4, 20]:
            dev = f"/dev/video{idx}"
            if not os.path.exists(dev):
                continue
            cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
            if cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    _cam = cap
                    _cam_type = "opencv"
                    log.info(f"Camera: OpenCV V4L2 on {dev}")
                    return True
                cap.release()
    except Exception as e:
        log.warning(f"OpenCV fallback failed: {e}")
    return False


def open_camera() -> bool:
    """Open camera, trying picamera2 first, then OpenCV."""
    global _cam, _cam_type
    with _cam_lock:
        if _cam is not None:
            return True
        if _try_open_picamera2():
            return True
        if _try_open_opencv():
            return True
        log.error("No camera available")
        _cam_type = "none"
        return False


def close_camera():
    global _cam, _cam_type
    with _cam_lock:
        if _cam is not None:
            try:
                if _cam_type == "picamera2":
                    _cam.stop()
                    _cam.close()
                elif _cam_type == "opencv":
                    _cam.release()
            except Exception:
                pass
            _cam = None
            _cam_type = "none"


def capture_jpeg(quality: int = 80) -> Optional[bytes]:
    """Capture a single JPEG frame. Returns bytes or None."""
    global _cam, _last_frame, _cam_type
    
    # Try opening if not open
    if _cam is None:
        if not open_camera():
            return None
    
    with _cam_lock:
        try:
            if _cam_type == "picamera2":
                import numpy as np
                import cv2
                frame = _cam.capture_array("main")
                # RGB to BGR for OpenCV
                frame_bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                _, buf = cv2.imencode(".jpg", frame_bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
                data = buf.tobytes()
                _last_frame = data
                return data
            elif _cam_type == "opencv":
                import cv2
                ret, frame = _cam.read()
                if ret and frame is not None:
                    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
                    data = buf.tobytes()
                    _last_frame = data
                    return data
        except Exception as e:
            log.warning(f"Capture error ({_cam_type}): {e} — reconnecting")
            # Reset and try again next call
            try:
                if _cam_type == "picamera2":
                    _cam.stop(); _cam.close()
                elif _cam_type == "opencv":
                    _cam.release()
            except Exception:
                pass
            _cam = None
            _cam_type = "none"
    
    return _last_frame  # Return last good frame if available


def capture_b64(quality: int = 80) -> Optional[str]:
    """Capture frame and return as base64 string."""
    data = capture_jpeg(quality)
    if data:
        return base64.b64encode(data).decode()
    return None


def mjpeg_generator(fps: int = 15):
    """
    Generator for MJPEG stream (FastAPI StreamingResponse).
    Yields multipart JPEG frames.
    """
    global _streaming
    _streaming = True
    interval = 1.0 / fps
    consecutive_failures = 0
    
    try:
        while _streaming:
            t0 = time.monotonic()
            data = capture_jpeg(quality=70)
            if data:
                consecutive_failures = 0
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + data + b"\r\n"
                )
            else:
                consecutive_failures += 1
                if consecutive_failures > 30:
                    # Too many failures — try to reopen
                    close_camera()
                    time.sleep(2)
                    open_camera()
                    consecutive_failures = 0
                time.sleep(0.5)
                continue
            
            elapsed = time.monotonic() - t0
            sleep_time = interval - elapsed
            if sleep_time > 0:
                time.sleep(sleep_time)
    finally:
        _streaming = False


def get_camera_info() -> dict:
    """Return camera status info."""
    return {
        "available": _cam is not None or open_camera(),
        "type": _cam_type,
        "last_frame": _last_frame is not None,
        "last_frame_size": len(_last_frame) if _last_frame else 0,
    }
'''

push(CAMERA_MODULE, "/opt/neurolinux/camera_service.py")

# ============================================================
# STEP 3: Write offline LLM module (Ollama + cache fallback)
# ============================================================
print("\n[3/5] Building offline LLM module...")

OFFLINE_LLM = r'''#!/usr/bin/env python3
"""
NeuroLinux Offline LLM Service
Supports:
  - Ollama (if installed) with qwen2.5:0.5b or tinyllama
  - Redis response cache (serve cached answers when offline)
  - Hardcoded robotics knowledge base for zero-dependency demo
"""
import json
import logging
import os
import subprocess
import time
from typing import Optional

log = logging.getLogger("neurolinux.offline_llm")

OLLAMA_URL = "http://127.0.0.1:11434"
OLLAMA_MODEL = os.environ.get("OFFLINE_MODEL", "qwen2.5:0.5b")
_ollama_ready = None  # None=unknown, True/False after check

# ── Robotics knowledge base (always available, no network) ─────────────────
ROBOTICS_KB = {
    "what is a servo": "A servo motor is a rotary actuator that allows precise control of angular position. The xArm uses 6 servos (IDs 1-6) for base rotation, shoulder, elbow, wrist pitch, wrist roll, and gripper.",
    "xarm joints": "xArm 1S has 6 DOF: Servo 1=Base Rotate (0-180°), Servo 2=Shoulder, Servo 3=Elbow, Servo 4=Wrist Pitch, Servo 5=Wrist Roll, Servo 6=Gripper (0=closed, 90=open).",
    "pi camera": "The Raspberry Pi Camera 3 uses the IMX708 sensor (12.3MP, 4608x2592). It connects via CSI-2 and is accessed through libcamera/picamera2. Resolution is set to 1280x720 for the agent stream.",
    "cosmos": "NVIDIA Cosmos is a world foundation model for physical AI. Cosmos Reason analyzes scenes and plans robot actions. The Pi sends camera frames to the NIS Protocol server which runs Cosmos.",
    "inverse kinematics": "Inverse kinematics (IK) calculates joint angles needed to reach a target position. For the xArm, given a 3D target point (x,y,z), IK computes the 6 servo angles.",
    "pick and place": "Pick and place sequence: 1) Move to home, 2) Open gripper, 3) Move above object (lift servo 3 to 90°), 4) Lower arm (servo 3 to 45°), 5) Close gripper, 6) Lift (servo 3 to 90°), 7) Move to target.",
    "robot safety": "Safety rules: Never exceed 180° on any servo. Return to home before disconnecting power. Use slow speeds (>300ms) near obstacles. Always test at 50% speed first.",
    "neurolinux": "NeuroLinux is an edge AI runtime for Raspberry Pi 5. It runs the NIS Protocol agent gateway, Pi Camera 3 pipeline, xArm control, and connects to NVIDIA Cosmos on the H100.",
    "nis protocol": "NIS Protocol is an AI Operating System running on the PC/H100. It manages Cosmos vision, multi-agent routing, consciousness processing, and bridges to NeuroLinux Pi for embodiment.",
    "gripper": "The xArm gripper (Servo 6): 0° = fully closed (grab), 90° = fully open (release). Use speed 400-500ms for reliable operation.",
    "camera calibration": "Pi Camera calibration: use checkerboard pattern, OpenCV findChessboardCorners(), calibrateCamera(). Store matrix in /opt/neurolinux/data/camera_calibration.json.",
    "demo": "NeuroLinux demo sequence: 1) Show system status, 2) Take camera snapshot, 3) Cosmos vision analysis, 4) xArm wave, 5) Camera → Cosmos → robot action planning.",
}

def _kb_lookup(query: str) -> Optional[str]:
    """Find best match in robotics knowledge base."""
    q = query.lower()
    for key, answer in ROBOTICS_KB.items():
        if any(word in q for word in key.split()):
            return answer
    return None


def check_ollama() -> bool:
    """Check if Ollama is running and has the model."""
    global _ollama_ready
    if _ollama_ready is not None:
        return _ollama_ready
    try:
        import urllib.request
        r = urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=3)
        data = json.loads(r.read())
        models = [m["name"] for m in data.get("models", [])]
        _ollama_ready = any(OLLAMA_MODEL.split(":")[0] in m for m in models)
        if not _ollama_ready:
            log.info(f"Ollama running but model {OLLAMA_MODEL} not found. Models: {models}")
        else:
            log.info(f"Ollama ready with {OLLAMA_MODEL}")
        return _ollama_ready
    except Exception:
        _ollama_ready = False
        return False


async def pull_model_if_needed():
    """Pull the offline model in background (non-blocking)."""
    if check_ollama():
        return True
    try:
        import urllib.request
        # Check if Ollama is running (even without the model)
        urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=2)
        # Pull model in background
        log.info(f"Pulling {OLLAMA_MODEL} (background)...")
        subprocess.Popen(
            ["ollama", "pull", OLLAMA_MODEL],
            stdout=open("/tmp/ollama_pull.log", "w"),
            stderr=subprocess.STDOUT
        )
        return False
    except Exception:
        return False


async def offline_chat(prompt: str, system: str = None) -> Optional[str]:
    """
    Chat using offline LLM (Ollama or knowledge base).
    Returns response string or None if offline mode unavailable.
    """
    # 1. Try knowledge base first (fast, always available)
    kb = _kb_lookup(prompt)
    
    # 2. Try Ollama if available
    if check_ollama():
        try:
            import urllib.request
            system_prompt = system or (
                "You are NeuroLinux, an edge AI assistant for a Raspberry Pi 5 "
                "controlling a Hiwonder xArm robot. Give concise, practical answers "
                "about robotics, the xArm, camera vision, and the NIS Protocol. "
                "You are running OFFLINE on the Pi itself."
            )
            payload = json.dumps({
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "system": system_prompt,
                "stream": False,
                "options": {"num_predict": 200, "temperature": 0.7},
            }).encode()
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/generate",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            r = urllib.request.urlopen(req, timeout=30)
            data = json.loads(r.read())
            response = data.get("response", "").strip()
            if response:
                log.info(f"Ollama response ({len(response)} chars)")
                return response
        except Exception as e:
            log.warning(f"Ollama chat failed: {e}")
            _ollama_ready = None  # Reset so we recheck next time
    
    # 3. Return knowledge base answer if found
    if kb:
        return f"[Offline KB] {kb}"
    
    # 4. Final fallback
    return (
        f"[Offline] I'm running in offline mode. I can answer questions about: "
        f"{', '.join(list(ROBOTICS_KB.keys())[:6])}. "
        f"Or connect to NIS Protocol for full AI capabilities."
    )


def get_offline_status() -> dict:
    global _ollama_ready
    _ollama_ready = None  # Force recheck
    ollama_ok = check_ollama()
    
    # Check if Ollama is installed at all
    ollama_installed = subprocess.run(["which", "ollama"], capture_output=True).returncode == 0
    
    # Check pull progress
    pull_log = ""
    try:
        with open("/tmp/ollama_pull.log") as f:
            pull_log = f.read()[-200:]
    except Exception:
        pass
    
    return {
        "ollama_installed": ollama_installed,
        "ollama_running": ollama_ok or ollama_installed,
        "model_ready": ollama_ok,
        "model": OLLAMA_MODEL,
        "kb_entries": len(ROBOTICS_KB),
        "pull_progress": pull_log if not ollama_ok else None,
    }
'''

push(OFFLINE_LLM, "/opt/neurolinux/offline_llm.py")

# ============================================================
# STEP 4: Write the complete updated agent
# ============================================================
print("\n[4/5] Writing complete updated agent...")

AGENT_V2 = r'''#!/usr/bin/env python3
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
VERSION    = "2.1.0"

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
    devs = ["/dev/" + x for x in os.listdir("/dev")
            if x.startswith("ttyUSB") or x.startswith("ttyACM") or x == "ttyXARM"]
    return devs[0] if devs else None

def xarm_do(servo_id, angle: float, speed: int = 500):
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - plug in USB cable"
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if str(servo_id) == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return True, port
    except Exception as e:
        return False, str(e)

def sysinfo() -> dict:
    usb = ["/dev/" + x for x in os.listdir("/dev")
           if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
    svcs = {}
    for s in ["neurolinux-agent", "neurolinux-core", "neurolinux-camera",
              "neurohub-ui", "redis-server", "docker", "ollama"]:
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
    return {
        "hostname": sh("hostname").strip(),
        "version": "0.7.0",
        "uptime": sh("uptime -p").strip(),
        "ip": (sh("hostname -I").strip().split() or ["unknown"])[0],
        "cpu_pct": float(sh("top -bn1 | grep 'Cpu' | awk '{print $2}'").replace(",","").strip() or 0),
        "mem_pct": mem_pct,
        "mem_str": sh("free -h | awk '/^Mem:/{print $3\"/\"$2}'").strip(),
        "disk": sh("df -h / | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}' ").strip(),
        "temp": temp,
        "xarm": {"detected": bool(usb), "port": usb[0] if usb else None},
        "camera": {"detected": cam_info.get("available", bool(cams)),
                   "type": cam_info.get("type", "none"), "count": len(cams)},
        "services": svcs,
        "skills_loaded": len(skills.get_all()),
        "nis_url": NIS_URL,
        "offline_llm": offline,
    }

# ── Cosmos vision with real camera frame ─────────────────────────────────────
async def cosmos_analyze(query: str = "What do you see? What should the robot arm do?") -> dict:
    """Capture frame + send to NIS Protocol Cosmos."""
    b64 = capture_b64(quality=75)
    if not b64:
        return {"error": "camera_unavailable", "response": "Camera not available for Cosmos analysis."}
    
    try:
        async with httpx.AsyncClient(timeout=25.0) as c:
            r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={
                "image_base64": b64,
                "query": query,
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
        "response": "Snapshot captured. NIS Protocol Cosmos unreachable — check connection.",
    }

# ── Main chat handler ─────────────────────────────────────────────────────────
async def handle_chat(message: str, session_id: str = "main",
                      context: dict = None, offline: bool = False) -> dict:
    ml = message.lower().strip()
    ctx = context or {}

    # ── xArm ──
    if any(x in ml for x in ["home", "xarm home", "reset arm"]):
        ok, res = xarm_do("all", 0, 500)
        await bus.broadcast("hardware", {"type": "xarm", "action": "home", "ok": ok})
        return {"response": "xArm at home position." if ok else f"xArm error: {res}",
                "action": "xarm_home", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["wave", "hello arm", "say hi"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found — plug in USB.", "action": "xarm_wave", "ok": False}
        try:
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            for a in [0, 90, 30, 90, 30, 90, 0]:
                arm.move_servo(2, a, 800)
                time.sleep(0.4)
            arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "wave"})
            return {"response": "xArm waved hello!", "action": "xarm_wave", "ok": True, "skill": "xarm-control"}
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
        ok, res = xarm_do(3, 90, 600)
        return {"response": "Arm raised." if ok else f"Error: {res}", "action": "xarm_lift", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["lower", "arm down"]):
        ok, res = xarm_do(3, 0, 600)
        return {"response": "Arm lowered." if ok else f"Error: {res}", "action": "xarm_lower", "ok": ok, "skill": "xarm-control"}

    # ── Camera + Cosmos ──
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

    if any(x in ml for x in ["devices", "hardware", "list"]):
        usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        cam = get_camera_info()
        parts = (["xArm: " + usb[0]] if usb else []) + ([f"Camera: {cam['type']}"] if cam.get("available") else [])
        return {"response": "Hardware: " + (", ".join(parts) or "None detected"),
                "action": "list_devices", "xarm": usb, "camera": cam, "skill": "system-monitor"}

    if any(x in ml for x in ["skills", "what can you do", "help"]):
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

    # ── NIS Protocol AI routing ──
    for endpoint in ["/v4/agents/chat", "/api/chat"]:
        try:
            async with httpx.AsyncClient(timeout=20.0) as c:
                r = await c.post(f"{NIS_URL}{endpoint}", json={
                    "message": message,
                    "context": {**ctx, "device": "neurolinux-pi",
                                "skills": [s["name"] for s in skills.get_all()]},
                })
                if r.status_code == 200:
                    d = r.json()
                    resp = d.get("response") or d.get("message") or str(d)[:400]
                    return {"response": str(resp), "action": "nis_agent",
                            "agent": d.get("agent_used", "general"), "skill": "nis-protocol"}
        except Exception:
            continue

    # ── Offline fallback ──
    if OFFLINE_LLM_OK:
        resp = await offline_chat(message)
        if resp:
            return {"response": f"[Offline] {resp}", "action": "offline_llm", "skill": "nis-protocol"}

    return {
        "response": "Try: 'status', 'snapshot', 'cosmos', 'wave', 'xarm home', 'open gripper', 'close gripper', 'lift', 'lower', 'offline'.",
        "action": "help", "skills": [s["name"] for s in skills.get_all()],
    }

# ── HTTP Routes ───────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cam = get_camera_info()
    offline = get_offline_status() if OFFLINE_LLM_OK else {}
    return {
        "status": "ok", "version": VERSION, "service": "neurolinux-agent",
        "nis_url": NIS_URL, "xarm": usb[0] if usb else None,
        "camera": cam, "skills_loaded": len(skills.get_all()),
        "ws_clients": len(bus._clients), "offline_llm": offline,
    }

@app.get("/system")
async def system_status():
    return sysinfo()

@app.get("/skills")
async def list_skills():
    return {"count": len(skills.get_all()),
            "skills": [{"name": s["name"], "description": s.get("description",""),
                        "metadata": s.get("metadata",{})} for s in skills.get_all()]}

@app.post("/skills/reload")
async def reload_skills():
    skills.load()
    return {"reloaded": len(skills.get_all()), "skills": [s["name"] for s in skills.get_all()]}

@app.get("/sessions")
async def list_sessions():
    return {"sessions": session_mgr.list_sessions()}

@app.get("/session/{session_id}/history")
async def session_history(session_id: str, limit: int = 50):
    return {"session": session_id, "messages": session_mgr.history(session_id, limit)}

@app.post("/agent/chat")
async def agent_chat(request: Request):
    body = await request.json()
    message = body.get("message", "").strip()
    session_id = body.get("session", "main")
    context = body.get("context", {})
    offline = body.get("offline", False)
    if not message:
        raise HTTPException(status_code=400, detail="message required")
    session_mgr.append(session_id, "user", message)
    await bus.broadcast("agent", {"sessionId": session_id, "role": "user", "content": message})
    result = await handle_chat(message, session_id, context, offline)
    resp = result.get("response", "")
    session_mgr.append(session_id, "assistant", resp, action=result.get("action"), data=result.get("data"))
    await bus.broadcast("agent", {"sessionId": session_id, "role": "assistant",
                                   "content": resp, "action": result.get("action"), "data": result.get("data")})
    return result

@app.post("/skill/invoke")
async def invoke_skill(request: Request):
    body = await request.json()
    skill_name = body.get("skill")
    params = body.get("params", {})
    skill = skills.get(skill_name)
    if not skill:
        raise HTTPException(status_code=404, detail=f"Skill '{skill_name}' not found")
    message = params.get("message", f"invoke {skill_name}")
    result = await handle_chat(message, "skill_invoke", params)
    return {"skill": skill_name, "result": result}

# ── Camera endpoints ──────────────────────────────────────────────────────────
@app.get("/camera/stream")
async def camera_stream():
    """MJPEG stream — open in browser or <img src='...'>."""
    if not CAMERA_OK:
        raise HTTPException(status_code=503, detail="Camera module not available")
    return StreamingResponse(
        mjpeg_generator(fps=15),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )

@app.get("/camera/snapshot")
async def camera_snapshot_endpoint():
    """Single JPEG snapshot — returns raw JPEG bytes."""
    data = capture_jpeg(quality=85)
    if not data:
        raise HTTPException(status_code=503, detail="Camera not available")
    from fastapi.responses import Response
    return Response(content=data, media_type="image/jpeg")

@app.get("/camera/snapshot.json")
async def camera_snapshot_json():
    """Single frame as base64 JSON."""
    b64 = capture_b64(quality=80)
    if not b64:
        raise HTTPException(status_code=503, detail="Camera not available")
    return {"image_base64": b64, "format": "jpeg", "ts": datetime.utcnow().isoformat()}

@app.get("/camera/info")
async def camera_info_endpoint():
    return get_camera_info()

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
    ok, res = xarm_do(body.get("servo_id", "all"),
                      float(body.get("angle", 0)), int(body.get("speed", 500)))
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    await bus.broadcast("hardware", {"type": "xarm", "action": "move",
                                      "servo": body.get("servo_id"), "angle": body.get("angle")})
    return {"status": "ok", "servo_id": body.get("servo_id"), "angle": body.get("angle"), "port": res}

@app.post("/xarm/gripper")
async def xarm_gripper(request: Request):
    body = await request.json()
    action = body.get("action", "open")
    ok, res = xarm_do(6, 90 if action == "open" else 0, 500)
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    await bus.broadcast("hardware", {"type": "xarm", "action": f"gripper_{action}"})
    return {"status": "ok", "action": action}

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
    
    resp = await offline_chat(message, body.get("system"))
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
    allowed = ["neurolinux-agent", "neurolinux-core", "neurolinux-camera",
                "neurohub-ui", "redis-server", "docker", "ollama"]
    if service not in allowed:
        raise HTTPException(status_code=400, detail=f"Unknown service. Allowed: {allowed}")
    subprocess.Popen(["sudo", "systemctl", "restart", service])
    await bus.broadcast("system", {"type": "service_restart", "service": service})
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
        log.warning(f"WS error: {e}")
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
    # Start offline model pull in background
    if OFFLINE_LLM_OK:
        asyncio.create_task(pull_model_if_needed())
    log.info("NeuroLinux Agent Gateway v%s started", VERSION)
    log.info("Camera: %s", get_camera_info())
    log.info("Skills: %s", [s["name"] for s in skills.get_all()])
    log.info("NIS Protocol: %s", NIS_URL)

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
'''

push(AGENT_V2, "/opt/neurolinux/neurolinux_agent.py", "(v2.1 - camera+cosmos+offline)")

# ============================================================
# STEP 5: Write the updated dashboard with camera stream + BitNet
# ============================================================
print("\n[5/5] Writing updated dashboard...")

# Read the dashboard template from disk and enhance it
DASHBOARD_ADDITIONS = """
  // ── Camera stream via WebSocket frames ────────────────────────────────────
  // Also receive camera_frame events from WebSocket
  // (handle in handleEvent already - see camera_frame event)

  // Live stream img tag (MJPEG direct)
  function showLiveStream() {
    const frame = document.getElementById('camFrame');
    const img = document.createElement('img');
    img.src = BASE + '/camera/stream';
    img.style.cssText = 'width:100%;height:100%;object-fit:cover';
    img.onerror = () => { frame.innerHTML = '<span>Stream unavailable</span>'; };
    frame.innerHTML = '';
    frame.appendChild(img);
  }
"""

# Read current dashboard
sftp2 = ssh.open_sftp()
with sftp2.open('/opt/neurolinux/static/index.html', 'r') as f:
    current_html = f.read().decode('utf-8', errors='replace')
sftp2.close()

# Patch: add camera stream button, offline mode, and ws camera_frame handling
# 1. Add live stream button to camera controls
current_html = current_html.replace(
    '<button class="btn" onclick="window.open(BASE+\'/camera/stream\',\'_blank\')">📺 Live Stream</button>',
    '<button class="btn" onclick="showLiveStream()">📺 Live Stream</button>\n'
    '          <button class="btn" id="offlineBtn" onclick="switchTab(\'offline\')">🔌 Offline AI</button>'
)

# 2. Add offline tab to main tabs
current_html = current_html.replace(
    '<div class="tab" id="tabEvents" onclick="switchTab(\'events\')">📡 Events</div>',
    '<div class="tab" id="tabEvents" onclick="switchTab(\'events\')">📡 Events</div>\n'
    '      <div class="tab" id="tabOffline" onclick="switchTab(\'offline\')">🔌 Offline AI</div>'
)

# 3. Add offline panel before closing layout div
OFFLINE_PANEL = '''
    <!-- Offline AI Panel -->
    <div id="panelOffline" style="display:none;flex:1;overflow:hidden">
      <div style="padding:16px;flex:1;overflow-y:auto;display:flex;flex-direction:column;gap:12px">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
          <span style="font-size:.85rem;font-weight:600">Offline AI (Ollama)</span>
          <span class="badge idle" id="offlineStatus">Checking...</span>
          <button class="btn" onclick="checkOfflineStatus()">Refresh</button>
          <button class="btn primary" onclick="pullOfflineModel()">Download Model</button>
        </div>
        <div id="offlineInfo" style="font-size:.75rem;color:var(--muted);padding:8px;background:var(--surface2);border-radius:6px"></div>
        <div style="font-size:.8rem;font-weight:600;margin-top:4px">Chat (works without internet)</div>
        <div id="offlineMsgs" style="flex:1;overflow-y:auto;min-height:200px;padding:8px;background:var(--surface2);border-radius:8px;display:flex;flex-direction:column;gap:8px"></div>
        <div style="display:flex;gap:8px">
          <input id="offlineIn" style="flex:1;background:var(--bg);border:1px solid var(--border);color:var(--text);padding:8px;border-radius:6px;font-size:.8rem" 
            placeholder="Ask robotics questions (works offline)..." onkeydown="if(event.key==='Enter')offlineSend()">
          <button class="btn primary" onclick="offlineSend()">Send</button>
        </div>
        <div style="font-size:.7rem;color:var(--muted)">
          Model: <span id="offlineModel">qwen2.5:0.5b</span> (~500MB) · 
          Robotics KB: <span id="offlineKB">—</span> entries always available
        </div>
      </div>
    </div>
'''

current_html = current_html.replace(
    '</div>\n<script>',
    OFFLINE_PANEL + '\n  </div>\n</div>\n<script>'
)

# 4. Add offline JS + camera_frame WS handler + live stream + tab support
OFFLINE_JS = '''
  // ── Offline AI ────────────────────────────────────────────────────────────
  async function checkOfflineStatus(){
    try{
      const r = await fetch(BASE+'/offline/status',{signal:AbortSignal.timeout(5000)});
      const d = await r.json();
      const badge = document.getElementById('offlineStatus');
      const info = document.getElementById('offlineInfo');
      const mdl = document.getElementById('offlineModel');
      const kb = document.getElementById('offlineKB');
      badge.textContent = d.model_ready?'Ready':d.ollama_installed?'Model loading':'Installing...';
      badge.className = 'badge '+(d.model_ready?'active':d.ollama_installed?'idle':'error');
      mdl.textContent = d.model||'qwen2.5:0.5b';
      kb.textContent = d.kb_entries||'—';
      let infoText = `Ollama: ${d.ollama_installed?'installed':'installing'} | Model: ${d.model_ready?'ready':'not ready'}`;
      if(d.pull_progress) infoText += `\nDownload: ${d.pull_progress}`;
      info.textContent = infoText;
    }catch(e){
      document.getElementById('offlineStatus').textContent='Error';
    }
  }

  async function pullOfflineModel(){
    try{
      const r = await fetch(BASE+'/offline/pull',{method:'POST',signal:AbortSignal.timeout(5000)});
      const d = await r.json();
      document.getElementById('offlineInfo').textContent = 
        `Pulling ${d.model||'model'}... Check /tmp/ollama_pull.log on Pi for progress.`;
      setTimeout(checkOfflineStatus, 3000);
    }catch(e){}
  }

  async function offlineSend(){
    const input = document.getElementById('offlineIn');
    const msgs = document.getElementById('offlineMsgs');
    const msg = input.value.trim();
    if(!msg) return;
    input.value = '';
    // Add user message
    const userDiv = document.createElement('div');
    userDiv.style.cssText = 'text-align:right;font-size:.78rem;padding:6px 10px;background:var(--accent);border-radius:6px;margin-left:40px';
    userDiv.textContent = msg;
    msgs.appendChild(userDiv);
    msgs.scrollTop = msgs.scrollHeight;
    // Send to offline endpoint
    const loading = document.createElement('div');
    loading.style.cssText = 'font-size:.78rem;padding:6px 10px;background:var(--border);border-radius:6px;margin-right:40px;color:var(--muted)';
    loading.textContent = '...';
    msgs.appendChild(loading);
    try{
      const r = await fetch(BASE+'/offline/chat',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({message:msg}),signal:AbortSignal.timeout(35000)});
      const d = await r.json();
      loading.textContent = d.response||'No response';
      loading.style.color = d.offline?'var(--text)':'var(--muted)';
      if(!d.offline){
        loading.textContent += ' (using NIS Protocol)';
      }
    }catch(e){
      loading.textContent = 'Error: '+e;
      loading.style.color='var(--red)';
    }
    msgs.scrollTop = msgs.scrollHeight;
  }

  // ── Camera stream ─────────────────────────────────────────────────────────
  function showLiveStream(){
    const frame = document.getElementById('camFrame');
    const img = document.createElement('img');
    img.src = BASE+'/camera/stream?t='+Date.now();
    img.style.cssText = 'width:100%;height:100%;object-fit:cover';
    img.onerror = () => {
      frame.innerHTML = '<span style="color:var(--muted)">Live stream unavailable - try Capture instead</span>';
    };
    frame.innerHTML = '';
    frame.appendChild(img);
    document.getElementById('autoBtn').textContent = '⏹ Stop stream';
    autoTimer = true; // Flag to prevent auto capture from starting
  }

  // Handle camera_frame WS events (push live frames from heartbeat)
  // Already handled in handleEvent - needs camera_frame case

  // ── Extended tab support ──────────────────────────────────────────────────
  const _origSwitchTab = switchTab;
  switchTab = function(tab) {
    // Handle offline tab
    ['chat','camera','arm','events','offline'].forEach(t => {
      const cap = t.charAt(0).toUpperCase()+t.slice(1);
      const panel = document.getElementById('panel'+cap);
      const tabEl = document.getElementById('tab'+cap);
      if(panel) panel.style.display = 'none';
      if(tabEl) tabEl.className = 'tab';
    });
    const cap = tab.charAt(0).toUpperCase()+tab.slice(1);
    const panel = document.getElementById('panel'+cap);
    const tabEl = document.getElementById('tab'+cap);
    if(panel) panel.style.display = 'flex';
    if(tabEl) tabEl.className = 'tab active';
    if(tab === 'offline') checkOfflineStatus();
  };

  // ── camera_frame event handler extension ─────────────────────────────────
  const _origHandleEvent = handleEvent;
  handleEvent = function(event, payload, ts) {
    if(event === 'camera_frame' && payload.image_base64) {
      // Update camera panel if visible
      const camPanel = document.getElementById('panelCamera');
      if(camPanel && camPanel.style.display !== 'none'){
        const frame = document.getElementById('camFrame');
        // Only update if not showing live stream
        if(!frame.querySelector('img[src*="stream"]')){
          frame.innerHTML = `<img src="data:image/jpeg;base64,${payload.image_base64}" 
            style="width:100%;height:100%;object-fit:cover">`;
        }
      }
      return;
    }
    _origHandleEvent(event, payload, ts);
  };

  // Init offline status on load
  setTimeout(checkOfflineStatus, 2000);
'''

# Inject before closing </script>
current_html = current_html.replace('</script>\n</body>', OFFLINE_JS + '\n</script>\n</body>')

# Push updated dashboard
push(current_html, "/opt/neurolinux/static/index.html", "(with camera stream + offline AI)")
sftp.close()

# ============================================================
# Compile and restart
# ============================================================
print("\nCompile check...")
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK', show=False)
print(f"  Agent: {r[:80]}")

r2 = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/camera_service.py 2>&1 && echo COMPILE_OK', show=False)
print(f"  Camera: {r2[:80]}")

r3 = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/offline_llm.py 2>&1 && echo COMPILE_OK', show=False)
print(f"  OfflineLLM: {r3[:80]}")

if 'COMPILE_OK' in r:
    print("\nRestarting neurolinux-agent...")
    run('sudo systemctl restart neurolinux-agent', timeout=10)
    time.sleep(6)
    status = run('systemctl is-active neurolinux-agent', show=False)
    print(f"  Status: {status}")
    
    if status != 'active':
        logs = run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat 2>/dev/null', show=False)
        print(f"  Logs: {logs[:500]}")
    else:
        # Quick tests
        time.sleep(2)
        r = run('curl -s --max-time 8 http://127.0.0.1:8085/health 2>/dev/null', show=False)
        try:
            h = json.loads(r)
            print(f"  Health: v{h.get('version')} cam={h.get('camera')} skills={h.get('skills_loaded')} offline={h.get('offline_llm',{}).get('model_ready')}")
        except Exception:
            print(f"  Health: {r[:100]}")
        
        r = run("curl -s --max-time 6 http://127.0.0.1:8085/camera/info 2>/dev/null", show=False)
        print(f"  Camera info: {r[:150]}")
        
        r = run("curl -s --max-time 6 http://127.0.0.1:8085/offline/status 2>/dev/null", show=False)
        print(f"  Offline status: {r[:150]}")
else:
    print("COMPILE FAILED — check errors above")

print()
print("="*60)
print("  Overnight build complete!")
print("="*60)
print()
print("Camera stream:  http://192.168.1.163:8085/camera/stream")
print("Camera snap:    http://192.168.1.163:8085/camera/snapshot")
print("Cosmos vision:  POST http://192.168.1.163:8085/camera/cosmos")
print("Offline chat:   POST http://192.168.1.163:8085/offline/chat")
print("Offline status: http://192.168.1.163:8085/offline/status")
print("Dashboard:      http://192.168.1.163:8085/")
print()
print("Ollama model pull is running in background (~500MB).")
print("Check progress: ssh pi@192.168.1.163 'cat /tmp/ollama_pull.log'")

ssh.close()
