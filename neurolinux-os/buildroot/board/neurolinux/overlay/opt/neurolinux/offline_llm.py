#!/usr/bin/env python3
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
        "kb_entries": len(ROBOTICS_KB), "kb_topics": list(ROBOTICS_KB.keys()),
        "pull_progress": pull_log if not ollama_ok else None,
    }
