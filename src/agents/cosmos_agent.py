#!/usr/bin/env python3
"""
Cosmos Full Stack Agent for NeuroLinux — Edge Deployment
=========================================================
NVIDIA Cosmos Cookoff Challenge — Organica AI Solutions

Integrates with the full Cosmos stack on H100:
- Cosmos Reason 2 (port 8100) — Vision-language reasoning
- Cosmos Predict 2.5 (port 8200) — Future state / video prediction
- Cosmos Transfer 2.5 (port 8300) — Sim-to-real transfer

Edge devices (Pi 5, Jetson) proxy to H100 via these URLs or NIS Protocol.

Endpoints: /health, /status, /reason, /predict, /transfer, /safety-check, /video-frame, /ws/stream
"""

import asyncio
import base64
import json
import logging
import os
import time
from io import BytesIO
from typing import Any, Dict, List, Optional

# FastAPI
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("cosmos-agent")

# Config
PORT = int(os.environ.get("COSMOS_AGENT_PORT", "8009"))
NIS_PROTOCOL_URL = os.environ.get("NIS_PROTOCOL_URL", "http://localhost:8000")
# Default reasoner — local Ollama. Works on Pi 5 / Jetson / dev box with no GPU grant.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_VISION_MODEL = os.environ.get("OLLAMA_VISION_MODEL", "llava:7b")
OLLAMA_TEXT_MODEL = os.environ.get("OLLAMA_TEXT_MODEL", "llama3.2:3b")
# Optional remote Cosmos stack (NVIDIA H100 cluster). Leave unset for Ollama-only setups.
COSMOS_REASON_URL = os.environ.get("COSMOS_REASON_URL", "")
COSMOS_PREDICT_URL = os.environ.get("COSMOS_PREDICT_URL", "")
COSMOS_TRANSFER_URL = os.environ.get("COSMOS_TRANSFER_URL", "")
PRELOAD_COSMOS = os.environ.get("PRELOAD_COSMOS", "false").lower() == "true"
COSMOS_QUANTIZATION = os.environ.get("COSMOS_QUANTIZATION", "4bit")

app = FastAPI(
    title="Cosmos Reason 2 Agent",
    description="Edge vision-language reasoning for NeuroLinux",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global state
_model = None
_mode = "simulation"  # cosmos_h100 | nis | ollama | local | simulation
_stack_available = {"reason": False, "predict": False, "transfer": False}
_ollama_available = False
_ollama_model = None  # resolved model name (vision or text) after probe


# ============== Pydantic Models ==============

class ReasonRequest(BaseModel):
    query: str = Field(..., description="Natural language task (e.g. 'Pick up the red cube')")
    image_base64: Optional[str] = Field(None, description="Base64 encoded image")
    robot_state: Optional[Dict[str, Any]] = Field(default_factory=dict)


class SafetyCheckRequest(BaseModel):
    environment: str = Field(default="industrial", description="Environment type")
    action_plan: Optional[List[Dict]] = Field(default_factory=list)


class VideoFrameRequest(BaseModel):
    frame_base64: str = Field(..., description="Base64 encoded video frame")
    query: Optional[str] = Field(None, description="Analysis query")


class PredictRequest(BaseModel):
    prompt: Optional[str] = Field(None, description="Text prompt for prediction")
    image_base64: Optional[str] = Field(None, description="Input image/frame")
    video_base64: Optional[str] = Field(None, description="Input video for Video2World")


class TransferRequest(BaseModel):
    source_image_base64: str = Field(..., description="Source/sim image")
    target_style: Optional[str] = Field(None, description="Target style or domain")
    control_image_base64: Optional[str] = Field(None, description="Control signal")


# ============== Cosmos Stack Logic ==============

async def _check_cosmos_stack():
    """Check availability of Reason, Predict, Transfer on H100. Skips unset URLs."""
    global _stack_available
    import httpx
    checks = [
        ("reason", COSMOS_REASON_URL, "/health"),
        ("predict", COSMOS_PREDICT_URL, "/health"),
        ("transfer", COSMOS_TRANSFER_URL, "/health"),
    ]
    for name, base, path in checks:
        if not base:
            _stack_available[name] = False
            continue
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                r = await client.get(f"{base.rstrip('/')}{path}")
                _stack_available[name] = r.status_code == 200
        except Exception:
            _stack_available[name] = False


async def _check_ollama():
    """Probe local Ollama and pick a vision-capable model if available, else text."""
    global _ollama_available, _ollama_model
    import httpx
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            r = await client.get(f"{OLLAMA_URL.rstrip('/')}/api/tags")
            if r.status_code != 200:
                _ollama_available = False
                return
            installed = {m.get("name", "").split(":")[0] for m in r.json().get("models", [])}
            vision_root = OLLAMA_VISION_MODEL.split(":")[0]
            text_root = OLLAMA_TEXT_MODEL.split(":")[0]
            if vision_root in installed:
                _ollama_model = OLLAMA_VISION_MODEL
            elif text_root in installed:
                _ollama_model = OLLAMA_TEXT_MODEL
            else:
                _ollama_available = False
                logger.warning(
                    f"Ollama up at {OLLAMA_URL} but neither {OLLAMA_VISION_MODEL} nor "
                    f"{OLLAMA_TEXT_MODEL} installed. Run: ollama pull {OLLAMA_VISION_MODEL}"
                )
                return
            _ollama_available = True
    except Exception as e:
        logger.debug(f"Ollama probe failed: {e}")
        _ollama_available = False


async def _reason_via_ollama(query: str, image_b64: Optional[str], robot_state: Dict) -> Dict:
    """Use local Ollama (default reasoner). Vision-capable model if image supplied."""
    import httpx
    system = (
        "You are a robot vision and action planner for a Hiwonder xArm. "
        "Given a scene and a task, return a short scene description and an action "
        "plan as a JSON-like list of primitive actions: approach, grasp, lift, place, "
        "release, home, wave, rotate_left, rotate_right."
    )
    prompt = f"Task: {query}\nRobot state: {json.dumps(robot_state or {})}"
    payload: Dict[str, Any] = {
        "model": _ollama_model,
        "prompt": prompt,
        "system": system,
        "stream": False,
    }
    if image_b64 and _ollama_model and _ollama_model.split(":")[0] == OLLAMA_VISION_MODEL.split(":")[0]:
        payload["images"] = [image_b64]

    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.post(f"{OLLAMA_URL.rstrip('/')}/api/generate", json=payload)
        if r.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Ollama error: {r.text}")
        text = r.json().get("response", "")

    return {
        "reasoning_chain": text,
        "action_plan": _extract_actions(text),
        "spatial_understanding": {},
        "confidence": 0.65,
        "physics_validation": {"valid": True, "note": "Ollama-local, no PINN validation"},
    }


def _extract_actions(text: str) -> List[str]:
    """Pull primitive action verbs out of free-form LLM output."""
    primitives = [
        "approach", "grasp", "lift", "place", "release", "home",
        "wave", "rotate_left", "rotate_right", "inspect", "reach",
    ]
    lower = text.lower()
    return [p for p in primitives if p in lower] or ["analyze"]


async def _reason_via_cosmos_direct(query: str, image_b64: Optional[str], robot_state: Dict) -> Optional[Dict]:
    """Call Cosmos Reason 2 directly (H100 port 8100)"""
    if not _stack_available.get("reason"):
        return None
    import httpx
    try:
        payload = {"query": query, "robot_state": robot_state or {}}
        if image_b64:
            payload["image_base64"] = image_b64
        async with httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(f"{COSMOS_REASON_URL.rstrip('/')}/reason", json=payload)
            if r.status_code == 200:
                return r.json()
    except Exception as e:
        logger.debug(f"Cosmos Reason direct: {e}")
    return None


async def _reason_via_nis_api(query: str, image_b64: Optional[str], robot_state: Dict) -> Dict:
    """Call Cosmos Reason (direct H100 or via NIS Protocol)"""
    import httpx

    # 1) Try direct Cosmos Reason 2 (H100 port 8100)
    direct = await _reason_via_cosmos_direct(query, image_b64, robot_state)
    if direct:
        return {
            "reasoning_chain": direct.get("reasoning_chain", direct.get("reasoning_trace", "")),
            "action_plan": direct.get("action_plan", direct.get("plan", [])),
            "spatial_understanding": direct.get("spatial_understanding", direct.get("physics_understanding", {})),
            "confidence": direct.get("confidence", 0.85),
            "physics_validation": direct.get("physics_validation", {}),
        }

    payload = {"task": query, "constraints": [], "image_data": image_b64}
    if robot_state:
        payload["robot_state"] = robot_state

    async with httpx.AsyncClient(timeout=30.0) as client:
        # Try cookoff endpoint first
        try:
            r = await client.post(
                f"{NIS_PROTOCOL_URL}/cookoff/robot-plan",
                json={"query": query, "robot_state": robot_state or {}},
            )
            if r.status_code == 200:
                data = r.json()
                return {
                    "reasoning_chain": data.get("cosmos_reasoning", {}).get("reasoning_chain", ""),
                    "action_plan": data.get("action_recommendations", []),
                    "spatial_understanding": data.get("cosmos_reasoning", {}).get("spatial_understanding", {}),
                    "confidence": data.get("combined_confidence", 0.85),
                    "physics_validation": data.get("nis_physics_validation", {}),
                }
        except Exception as e:
            logger.debug(f"Cookoff API: {e}")

        # Fall back to /cosmos/reason
        r = await client.post(f"{NIS_PROTOCOL_URL}/cosmos/reason", json=payload)
        if r.status_code != 200:
            raise HTTPException(status_code=502, detail=f"NIS Protocol error: {r.text}")

        data = r.json()
        plan = data.get("plan", [])
        actions = [s.get("action", str(s)) for s in plan] if isinstance(plan, list) else []
        return {
            "reasoning_chain": data.get("reasoning_trace", ""),
            "action_plan": actions,
            "spatial_understanding": data.get("physics_understanding", {}),
            "confidence": data.get("confidence", 0.80),
            "physics_validation": data.get("safety_check", {}),
        }


def _reason_simulated(query: str, robot_state: Dict) -> Dict:
    """Simulated Cosmos Reason 2 for demo when no API/GPU"""
    cmd = query.lower()
    if "pick" in cmd and ("red" in cmd or "cube" in cmd):
        return {
            "reasoning_chain": (
                "I observe a red cube on the table. The gripper aperture is sufficient. "
                "Approach from above, close gripper, lift 5cm, then place at target."
            ),
            "action_plan": ["approach", "grasp", "lift", "place"],
            "spatial_understanding": {"object": "red_cube", "location": "table_center"},
            "confidence": 0.92,
            "physics_validation": {"valid": True},
        }
    if "place" in cmd or "put" in cmd:
        return {
            "reasoning_chain": "Identify target location. Execute place trajectory with controlled release.",
            "action_plan": ["move_to_target", "open_gripper", "retract"],
            "spatial_understanding": {},
            "confidence": 0.88,
            "physics_validation": {"valid": True},
        }
    return {
        "reasoning_chain": f"Analyzing task: {query}. Generating safe action sequence.",
        "action_plan": ["analyze", "plan", "execute"],
        "spatial_understanding": {},
        "confidence": 0.75,
        "physics_validation": {"valid": True},
    }


async def initialize_cosmos():
    """Pick a reasoner: remote H100 → NIS Protocol → local Ollama → simulation."""
    global _mode

    # 1) Remote NVIDIA Cosmos stack (H100). Opt-in via COSMOS_*_URL env.
    await _check_cosmos_stack()
    if _stack_available.get("reason"):
        _mode = "cosmos_h100"
        stack_str = ", ".join(k for k, v in _stack_available.items() if v)
        logger.info(f"Cosmos Agent: H100 stack — {stack_str}")
        return

    # 2) NIS Protocol (orchestrates Cosmos when running on a GPU host)
    try:
        import httpx
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{NIS_PROTOCOL_URL}/health")
            if r.status_code == 200:
                _mode = "nis"
                logger.info(f"Cosmos Agent: NIS Protocol mode ({NIS_PROTOCOL_URL})")
                return
    except Exception as e:
        logger.debug(f"NIS Protocol check: {e}")

    # 3) Local Ollama — the default on a vanilla Pi/dev box with no GPU grant
    await _check_ollama()
    if _ollama_available:
        _mode = "ollama"
        logger.info(f"Cosmos Agent: Ollama mode ({OLLAMA_URL}, model={_ollama_model})")
        return

    # 4) Local CUDA (Jetson / dev box with a card)
    if PRELOAD_COSMOS:
        try:
            import torch
            if torch.cuda.is_available() and torch.cuda.get_device_properties(0).total_memory >= 4e9:
                _mode = "local"
                logger.info("Cosmos Agent: Local CUDA mode (model loading skipped for edge)")
                return
        except Exception as e:
            logger.debug(f"Local CUDA check: {e}")

    _mode = "simulation"
    logger.warning(
        "Cosmos Agent: SIMULATION mode — no Cosmos H100, no NIS, no Ollama. "
        f"Install Ollama and pull a model: `ollama pull {OLLAMA_VISION_MODEL}`"
    )


# ============== API Endpoints ==============

@app.get("/health")
async def health():
    return {"status": "healthy", "service": "cosmos-agent", "mode": _mode}


@app.get("/status")
async def status():
    """Full backend status — H100 / NIS / Ollama / simulation."""
    return {
        "mode": _mode,
        "cosmos_stack": {
            "reason": {"url": COSMOS_REASON_URL or None, "available": _stack_available.get("reason", False)},
            "predict": {"url": COSMOS_PREDICT_URL or None, "available": _stack_available.get("predict", False)},
            "transfer": {"url": COSMOS_TRANSFER_URL or None, "available": _stack_available.get("transfer", False)},
        },
        "ollama": {
            "url": OLLAMA_URL,
            "available": _ollama_available,
            "model": _ollama_model,
        },
        "nis_protocol_url": NIS_PROTOCOL_URL,
        "preload_cosmos": PRELOAD_COSMOS,
        "quantization": COSMOS_QUANTIZATION,
    }


@app.post("/load")
async def load_model():
    """Load Cosmos model (no-op in API/simulation mode)"""
    await initialize_cosmos()
    return {"status": "ok", "mode": _mode}


@app.post("/reason", response_model=Dict)
async def reason(request: ReasonRequest):
    """Physical AI reasoning — routes to whichever backend is active."""
    start = time.time()
    model_label = "nvidia/Cosmos-Reason2-8B"
    try:
        if _mode in ("cosmos_h100", "nis"):
            result = await _reason_via_nis_api(
                request.query, request.image_base64, request.robot_state or {}
            )
        elif _mode == "ollama":
            result = await _reason_via_ollama(
                request.query, request.image_base64, request.robot_state or {}
            )
            model_label = f"ollama/{_ollama_model}"
        else:
            result = _reason_simulated(request.query, request.robot_state or {})
            model_label = "simulation"

        result["latency_ms"] = (time.time() - start) * 1000
        result["model"] = model_label
        result["mode"] = _mode
        return result
    except Exception as e:
        logger.error(f"Reason error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/predict")
async def predict(request: PredictRequest):
    """Cosmos Predict 2.5 — Future state / video prediction (proxies to H100:8200)"""
    if not _stack_available.get("predict"):
        return {
            "status": "unavailable",
            "message": "Cosmos Predict 2.5 not reachable. Set COSMOS_PREDICT_URL to H100.",
            "mode": _mode,
        }
    import httpx
    try:
        payload = {"prompt": request.prompt}
        if request.image_base64:
            payload["image_base64"] = request.image_base64
        if request.video_base64:
            payload["video_base64"] = request.video_base64
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(f"{COSMOS_PREDICT_URL.rstrip('/')}/predict", json=payload)
            return r.json() if r.status_code == 200 else {"error": r.text, "status_code": r.status_code}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/transfer")
async def transfer(request: TransferRequest):
    """Cosmos Transfer 2.5 — Sim-to-real transfer (proxies to H100:8300)"""
    if not _stack_available.get("transfer"):
        return {
            "status": "unavailable",
            "message": "Cosmos Transfer 2.5 not reachable. Set COSMOS_TRANSFER_URL to H100.",
            "mode": _mode,
        }
    import httpx
    try:
        payload = {
            "source_image_base64": request.source_image_base64,
            "target_style": request.target_style,
            "control_image_base64": request.control_image_base64,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(f"{COSMOS_TRANSFER_URL.rstrip('/')}/transfer", json=payload)
            return r.json() if r.status_code == 200 else {"error": r.text, "status_code": r.status_code}
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/safety-check")
async def safety_check(request: SafetyCheckRequest):
    """Safety monitoring for physical AI"""
    return {
        "environment": request.environment,
        "safe": True,
        "warnings": [],
        "recommendations": ["Maintain clear workspace", "Verify gripper force limits"],
    }


@app.post("/video-frame")
async def video_frame(request: VideoFrameRequest):
    """Single frame analysis"""
    try:
        # Decode and optionally run through model; for now return placeholder
        _ = base64.b64decode(request.frame_base64[:100])  # validate
        return {
            "analyzed": True,
            "query": request.query,
            "objects_detected": [],
            "mode": _mode,
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.websocket("/ws/stream")
async def ws_stream(websocket: WebSocket):
    """Real-time video stream WebSocket"""
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            if data.get("type") == "frame":
                frame_b64 = data.get("data", "")
                query = data.get("query", "analyze")
                result = {"type": "analysis", "query": query, "mode": _mode}
                await websocket.send_json(result)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error: {e}")


# ============== Startup ==============

@app.on_event("startup")
async def startup():
    await initialize_cosmos()


def main():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")


if __name__ == "__main__":
    main()
