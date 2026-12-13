#!/usr/bin/env python3
"""
NeuroLinux — On-Device Model Inference
=======================================
Loads and serves the trained models baked into the Pi image:

  - navigation_policy  (Isaac Lab, 0.64 MB) — xArm path planning
  - obstacle_avoidance (Isaac Lab, 0.76 MB) — real-time collision avoidance
  - vision_yolo        (custom,    6.54 MB) — object detection via Pi Camera
  - camera_follow      (tracking,  0.98 MB) — lock-on and track objects
  - rl_ppo             (RL policy, 0.45 MB) — adaptive arm control

All models run fully on-device — nav / obstacle / RL / tracking use the CPU
(ARM Cortex-A76 + NEON). Vision detection (yolov8n) is offloaded to the
Hailo AI HAT+ NPU via vision_service.py when the HAT is attached; check
/health here for NPU presence and /health on the vision service for the
actual delegate in use.

Large models (Cosmos, GPT transformer) are served from a cloud/remote node
via NIS Protocol (H100 grant retired — no local training path).

Copyright 2025 Organica AI Solutions
"""

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

import numpy as np
from fastapi import FastAPI
from fastapi.responses import JSONResponse
import uvicorn

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("neurolinux.inference")

# ── Config ────────────────────────────────────────────────────────────────────
MODELS_DIR = Path(os.environ.get("MODELS_DIR", "/opt/neurolinux/models"))
PORT = int(os.environ.get("INFERENCE_PORT", "8010"))
DEVICE = "cpu"  # Pi 5 CPU for nav/obstacle/RL. Vision goes through Hailo NPU.

# Hailo AI HAT+ presence check — informational for /health.
try:
    import hailo_inference  # noqa: F401
    _HAILO_INFO = hailo_inference.device_info
except Exception:
    _HAILO_INFO = None

app = FastAPI(title="NeuroLinux On-Device Inference", version="0.7.0")

# ── Model registry ────────────────────────────────────────────────────────────
_models: Dict[str, Any] = {}
_model_meta: Dict[str, dict] = {}


def _load_models():
    """Load all .pt models from MODELS_DIR at startup."""
    try:
        import torch
        torch.set_num_threads(4)  # Pi 5 has 4 cores
    except ImportError:
        logger.warning("PyTorch not installed — models will run in simulation mode")
        return

    if not MODELS_DIR.exists():
        logger.warning("Models dir not found: %s", MODELS_DIR)
        return

    logger.info("Loading models from %s ...", MODELS_DIR)
    for pt_file in sorted(MODELS_DIR.glob("*.pt")):
        name = pt_file.stem
        try:
            model = torch.load(pt_file, map_location=DEVICE, weights_only=True)
            _models[name] = model
            size_kb = pt_file.stat().st_size // 1024
            logger.info("  loaded: %s (%d KB)", name, size_kb)
            _model_meta[name] = {
                "name": name,
                "file": pt_file.name,
                "size_kb": size_kb,
                "type": _classify_model(name),
                "loaded": True,
            }
        except Exception as e:
            logger.warning("  failed to load %s: %s", name, e)
            _model_meta[name] = {"name": name, "file": pt_file.name, "loaded": False, "error": str(e)}

    logger.info("Models loaded: %d/%d", len(_models), len(list(MODELS_DIR.glob("*.pt"))))


def _classify_model(name: str) -> str:
    name_lower = name.lower()
    if "navigation" in name_lower: return "navigation"
    if "obstacle" in name_lower:   return "obstacle_avoidance"
    if "yolo" in name_lower:       return "vision_detection"
    if "camera_follow" in name_lower or "tracking" in name_lower: return "vision_tracking"
    if "rl_ppo" in name_lower or "rl_policy" in name_lower: return "rl_policy"
    if "embedding" in name_lower:  return "embeddings"
    return "unknown"


def _get_best_model(model_type: str) -> Optional[str]:
    """Return the name of the most recently trained model of a given type."""
    candidates = [
        name for name, meta in _model_meta.items()
        if meta.get("type") == model_type and meta.get("loaded")
    ]
    return sorted(candidates)[-1] if candidates else None


# ── Inference helpers ─────────────────────────────────────────────────────────

def _run_navigation(obs: List[float]) -> dict:
    """Run navigation policy: obs → joint velocities for xArm."""
    model_name = _get_best_model("navigation")
    if model_name and model_name in _models:
        try:
            import torch
            model = _models[model_name]
            obs_t = torch.tensor(obs, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                if callable(model):
                    out = model(obs_t).squeeze().tolist()
                elif hasattr(model, "forward"):
                    out = model.forward(obs_t).squeeze().tolist()
                else:
                    out = [0.0] * 6
            return {"action": out, "model": model_name, "simulated": False}
        except Exception as e:
            logger.warning("Navigation inference error: %s", e)
    # Simulation fallback
    return {"action": [0.0] * 6, "model": "simulation", "simulated": True}


def _run_obstacle_avoidance(obs: List[float]) -> dict:
    """Run obstacle avoidance: proximity sensors → avoid flag + direction."""
    model_name = _get_best_model("obstacle_avoidance")
    if model_name and model_name in _models:
        try:
            import torch
            model = _models[model_name]
            obs_t = torch.tensor(obs, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                out = model(obs_t).squeeze().tolist() if callable(model) else [0.0]
            avoid = out[0] > 0.5 if isinstance(out, list) else bool(out)
            return {"avoid": avoid, "confidence": float(out[0]) if isinstance(out, list) else 0.0, "model": model_name}
        except Exception as e:
            logger.warning("Obstacle avoidance error: %s", e)
    return {"avoid": False, "confidence": 0.0, "model": "simulation", "simulated": True}


def _run_tracking(bbox: List[float], frame_wh: List[int]) -> dict:
    """Run camera tracking: bounding box → xArm joint corrections."""
    model_name = _get_best_model("vision_tracking")
    if not model_name:
        model_name = "camera_follow_best"
    if model_name and model_name in _models:
        try:
            import torch
            # Normalize bbox to [-1, 1] relative to frame center
            fw, fh = frame_wh
            cx = (bbox[0] + bbox[2]) / 2 / fw - 0.5
            cy = (bbox[1] + bbox[3]) / 2 / fh - 0.5
            obs_t = torch.tensor([cx, cy, bbox[2]-bbox[0], bbox[3]-bbox[1]], dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                out = _models[model_name](obs_t).squeeze().tolist() if callable(_models[model_name]) else [cx*0.1, cy*0.1]
            return {"corrections": out, "center_error": [cx, cy], "model": model_name}
        except Exception as e:
            logger.warning("Tracking error: %s", e)
    # Simple P-controller fallback
    fw, fh = frame_wh
    cx = (bbox[0] + bbox[2]) / 2 / fw - 0.5
    cy = (bbox[1] + bbox[3]) / 2 / fh - 0.5
    return {"corrections": [cx * 0.15, cy * 0.15], "center_error": [cx, cy], "model": "p-controller", "simulated": True}


# ── API routes ────────────────────────────────────────────────────────────────

@app.on_event("startup")
async def startup():
    _load_models()
    logger.info("Inference server ready on port %d", PORT)


@app.get("/health")
async def health():
    payload = {
        "status": "ok",
        "models_loaded": len(_models),
        "models_dir": str(MODELS_DIR),
        "device": DEVICE,
        "port": PORT,
    }
    if _HAILO_INFO is not None:
        payload["hailo"] = _HAILO_INFO()
    return payload


@app.get("/models")
async def list_models():
    """List all loaded models with type, size, and status."""
    by_type: Dict[str, list] = {}
    for meta in _model_meta.values():
        t = meta.get("type", "unknown")
        by_type.setdefault(t, []).append(meta)
    return {
        "total": len(_model_meta),
        "loaded": len(_models),
        "by_type": by_type,
        "best": {
            t: _get_best_model(t)
            for t in ["navigation", "obstacle_avoidance", "vision_detection", "vision_tracking", "rl_policy"]
        }
    }


@app.post("/navigate")
async def navigate(body: dict):
    """
    xArm navigation policy inference.
    Body: {"obs": [joint_pos x6, goal_pos x3, ...]}
    Returns: {"action": [joint_velocities x6]}
    """
    obs = body.get("obs", [0.0] * 9)
    result = _run_navigation(obs)
    result["timestamp"] = time.time()
    return result


@app.post("/avoid")
async def avoid(body: dict):
    """
    Obstacle avoidance inference.
    Body: {"obs": [proximity_sensors x4, joint_pos x6]}
    Returns: {"avoid": bool, "confidence": float}
    """
    obs = body.get("obs", [0.0] * 10)
    result = _run_obstacle_avoidance(obs)
    result["timestamp"] = time.time()
    return result


@app.post("/track")
async def track(body: dict):
    """
    Camera tracking — lock onto detected object, output xArm corrections.
    Body: {"bbox": [x1,y1,x2,y2], "frame_size": [width, height]}
    Returns: {"corrections": [pan, tilt], "center_error": [dx, dy]}
    """
    bbox = body.get("bbox", [0, 0, 100, 100])
    frame_wh = body.get("frame_size", [1280, 720])
    result = _run_tracking(bbox, frame_wh)
    result["timestamp"] = time.time()
    return result


@app.post("/rl/action")
async def rl_action(body: dict):
    """
    RL PPO policy — continuous control for adaptive arm movements.
    Body: {"state": [...], "goal": [...]}
    Returns: {"action": [...], "value": float}
    """
    state = body.get("state", [0.0] * 6)
    model_name = _get_best_model("rl_policy")
    if model_name and model_name in _models:
        try:
            import torch
            obs_t = torch.tensor(state, dtype=torch.float32).unsqueeze(0)
            with torch.no_grad():
                out = _models[model_name](obs_t)
                action = out.squeeze().tolist() if hasattr(out, "tolist") else [0.0] * 6
            return {"action": action, "model": model_name, "simulated": False, "timestamp": time.time()}
        except Exception as e:
            logger.warning("RL inference error: %s", e)
    return {"action": [0.0] * 6, "model": "simulation", "simulated": True, "timestamp": time.time()}


@app.post("/pipeline/arm-track-pick")
async def arm_track_pick(body: dict):
    """
    Full pipeline: camera detects object → tracking → navigation → pick.
    Body: {"bbox": [...], "frame_size": [...], "joint_state": [...]}
    Returns: combined action plan
    """
    bbox = body.get("bbox", [0, 0, 100, 100])
    frame_wh = body.get("frame_size", [1280, 720])
    joint_state = body.get("joint_state", [0.0] * 6)

    # Step 1: track object with camera
    track_result = _run_tracking(bbox, frame_wh)

    # Step 2: obstacle check
    avoid_result = _run_obstacle_avoidance([0.0] * 4 + joint_state)

    # Step 3: navigation to target
    goal = [track_result["center_error"][0], track_result["center_error"][1], 0.3]
    nav_result = _run_navigation(joint_state + goal)

    return {
        "tracking":   track_result,
        "avoidance":  avoid_result,
        "navigation": nav_result,
        "safe_to_move": not avoid_result["avoid"],
        "timestamp": time.time(),
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
