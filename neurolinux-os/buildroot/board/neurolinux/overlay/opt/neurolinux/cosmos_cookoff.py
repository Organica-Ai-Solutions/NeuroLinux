#!/usr/bin/env python3
"""
Cosmos Cookoff — Full-Stack Vision + Video + Agentic Pipeline
=============================================================
- Video input capture (multi-frame sequences from Pi camera)
- NIS Protocol Cosmos routing (initialize, reason, generate, transfer)
- Live-time Cosmos reasoning via WebSocket
- Video output generation (Cosmos world foundation model)
- Cosmos transfer (scene/style transfer)
- Agentic autonomy loop: observe → reason → plan → act → verify
"""

import asyncio
import base64
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

log = logging.getLogger("cosmos-cookoff")

# ── Config ────────────────────────────────────────────────────────────────────
# NIS Protocol runs on the Pi by default. Override if NIS is on another host.
NIS_URL = os.environ.get("NIS_PROTOCOL_URL", "http://localhost:8000")
# Remote NVIDIA Cosmos stack (H100). Opt-in — leave empty to skip the H100 path
# entirely and fall through to the local Ollama backend documented below.
H100_REASON_URL   = os.environ.get("H100_REASON_URL",   "")
H100_PREDICT_URL  = os.environ.get("H100_PREDICT_URL",  "")
H100_TRANSFER_URL = os.environ.get("H100_TRANSFER_URL", "")
COSMOS_TIMEOUT = 30.0
VIDEO_FPS = 5
VIDEO_MAX_FRAMES = 60  # 12 seconds at 5fps
AUTONOMY_INTERVAL = 3.0  # seconds between autonomous cycles


# ── Enums ─────────────────────────────────────────────────────────────────────
class CookoffMode(str, Enum):
    IDLE = "idle"
    LIVE_REASON = "live_reason"
    VIDEO_CAPTURE = "video_capture"
    VIDEO_GENERATE = "video_generate"
    TRANSFER = "transfer"
    AUTONOMOUS = "autonomous"


class AgentPhase(str, Enum):
    OBSERVE = "observe"
    REASON = "reason"
    PLAN = "plan"
    ACT = "act"
    VERIFY = "verify"
    IDLE = "idle"


# ── State ─────────────────────────────────────────────────────────────────────
@dataclass
class CosmosState:
    mode: CookoffMode = CookoffMode.IDLE
    initialized: bool = False
    cosmos_model: str = ""
    # Video capture
    video_frames: List[str] = field(default_factory=list)  # base64 jpegs
    video_capture_active: bool = False
    video_fps: int = VIDEO_FPS
    # Live reasoning
    live_active: bool = False
    live_interval: float = 2.0
    live_history: List[dict] = field(default_factory=list)
    # Generated video
    generated_video: Optional[str] = None  # base64 mp4
    generation_status: str = "idle"
    # Transfer
    transfer_result: Optional[dict] = None
    # Agentic
    agent_phase: AgentPhase = AgentPhase.IDLE
    agent_active: bool = False
    agent_goal: str = ""
    agent_plan: List[dict] = field(default_factory=list)
    agent_history: List[dict] = field(default_factory=list)
    agent_cycles: int = 0
    # Stats
    total_frames_analyzed: int = 0
    total_actions_executed: int = 0
    total_reasoning_calls: int = 0
    last_scene: str = ""
    last_confidence: float = 0.0
    errors: List[str] = field(default_factory=list)


state = CosmosState()

# Callbacks (set by agent on init)
_broadcast: Optional[Callable] = None
_capture_b64: Optional[Callable] = None
_arm_execute: Optional[Callable] = None
_arm_preset: Optional[Callable] = None
_offline_chat: Optional[Callable] = None


def init_cookoff(
    broadcast_fn: Callable,
    capture_fn: Callable,
    arm_execute_fn: Callable,
    arm_preset_fn: Callable,
    offline_chat_fn: Callable = None,
):
    """Wire cookoff module to agent callbacks."""
    global _broadcast, _capture_b64, _arm_execute, _arm_preset, _offline_chat
    _broadcast = broadcast_fn
    _capture_b64 = capture_fn
    _arm_execute = arm_execute_fn
    _arm_preset = arm_preset_fn
    _offline_chat = offline_chat_fn
    log.info("Cosmos Cookoff initialized")


# ── NIS Protocol Cosmos Client ────────────────────────────────────────────────
class CosmosClient:
    """Async client for NIS Protocol Cosmos endpoints."""

    def __init__(self, base_url: str = NIS_URL):
        self.base = base_url

    async def _post(self, path: str, body: dict, timeout: float = COSMOS_TIMEOUT) -> dict:
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.post(f"{self.base}{path}", json=body)
                if r.status_code == 200:
                    return r.json()
                elif r.status_code == 429:
                    return {"error": "rate_limited", "retry_after": r.json().get("retry_after", 30)}
                else:
                    return {"error": f"http_{r.status_code}", "detail": r.text[:200]}
        except Exception as e:
            return {"error": "connection_failed", "detail": str(e)[:200]}

    async def _get(self, path: str, timeout: float = 10.0) -> dict:
        try:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.get(f"{self.base}{path}")
                if r.status_code == 200:
                    return r.json()
                return {"error": f"http_{r.status_code}"}
        except Exception as e:
            return {"error": "connection_failed", "detail": str(e)[:200]}

    # ── Cosmos endpoints ──
    async def initialize(self, config: dict = None) -> dict:
        """Initialize Cosmos pipeline on NIS."""
        return await self._post("/cosmos/initialize", config or {
            "model": "cosmos-1.0",
            "device": "neurolinux-pi",
            "capabilities": ["vision", "reasoning", "generation", "transfer"],
        })

    async def status(self) -> dict:
        """Get Cosmos pipeline status."""
        return await self._get("/cosmos/status")

    async def reason(self, image_b64: str, query: str, context: dict = None) -> dict:
        """Send frame to Cosmos for reasoning.
        Priority: NIS /cosmos/reason (with image_data) → H100 direct port 8100
        """
        # 1. NIS /cosmos/reason — correct schema: task (required) + image_data (optional)
        body_reason = {
            "task": query,
            "image_data": image_b64,
            "constraints": [f"device:neurolinux-pi", "arm:hiwonder-xarm-1.6"],
        }
        result = await self._post("/cosmos/reason", body_reason)
        if not result.get("error"):
            plan_steps = result.get("plan", result.get("steps", []))
            actions = [s.get("action", s.get("description", "")) for s in plan_steps if s]
            scene = result.get("scene_description", result.get("description", query))
            return {
                "scene_description": scene,
                "action_recommendations": [a for a in actions if a][:5] or ["inspect"],
                "confidence": result.get("confidence", 0.65),
                "objects": result.get("objects", []),
                "source": "nis_cosmos_reason",
                "raw": result,
            }
        # 2. NIS /vision/analyze — correct schema: image_data field
        body_vision = {
            "image_data": image_b64,
            "analysis_type": "scene_understanding",
            "context": {"query": query, "device": "neurolinux-pi"},
        }
        result2 = await self._post("/vision/analyze", body_vision)
        if not result2.get("error"):
            analysis = result2.get("analysis", result2)
            desc = analysis.get("description", analysis.get("scene", str(analysis)[:200]))
            recs = analysis.get("recommendations", analysis.get("actions", []))
            return {
                "scene_description": desc,
                "action_recommendations": recs[:5] if isinstance(recs, list) else ["inspect"],
                "confidence": analysis.get("confidence", 0.6),
                "objects": analysis.get("objects", []),
                "source": "nis_vision_analyze",
                "raw": result2,
            }
        # 3. H100 direct fallback — only if H100_REASON_URL is configured
        if not H100_REASON_URL:
            log.debug("H100 fallback skipped (H100_REASON_URL not set)")
            return {"error": "all_backends_failed", "detail": result.get("detail", "NIS unreachable; no H100 configured")}
        log.info("NIS unreachable, falling back to H100 direct at %s", H100_REASON_URL)
        try:
            async with httpx.AsyncClient(timeout=45.0) as c:
                r = await c.post(f"{H100_REASON_URL}/reason", json={
                    "query": query,
                    "image_base64": image_b64,
                    "max_tokens": 400,
                    "temperature": 0.3,
                })
                if r.status_code == 200:
                    d = r.json()
                    text = d.get("reasoning", d.get("response", ""))
                    actions = []
                    for line in text.split("\n"):
                        line = line.strip()
                        if line and (line[0].isdigit() or line.startswith("-")):
                            actions.append(line[:80])
                    return {
                        "scene_description": text[:300] if text else "H100 reasoning complete",
                        "action_recommendations": actions[:5] or ["inspect_scene"],
                        "confidence": d.get("confidence", 0.7),
                        "objects": [],
                        "source": "h100_direct",
                        "raw": d,
                    }
        except Exception as e:
            log.warning("H100 direct fallback failed: %s", e)
        return {"error": "all_backends_failed", "detail": result.get("detail", "NIS and H100 both unreachable")}

    async def reason_video(self, frames_b64: List[str], query: str, fps: int = 5) -> dict:
        """Send video frames for temporal reasoning. Uses key frame + NIS /cosmos/reason."""
        task = (
            f"{query} (video sequence: {len(frames_b64)} frames at {fps}fps — "
            f"analyze temporal changes and recommend robot arm actions)"
        )
        # Use middle frame as representative image
        key_frame = frames_b64[len(frames_b64) // 2] if frames_b64 else None
        body = {
            "task": task,
            "image_data": key_frame,
            "constraints": [f"frame_count:{len(frames_b64)}", f"fps:{fps}", "device:neurolinux-pi"],
        }
        result = await self._post("/cosmos/reason", body, timeout=45.0)
        if not result.get("error"):
            plan_steps = result.get("plan", result.get("steps", []))
            actions = [s.get("action", s.get("description", "")) for s in plan_steps if s]
            return {
                "scene_description": result.get("scene_description", f"Video analysis: {len(frames_b64)} frames"),
                "action_recommendations": [a for a in actions if a][:5] or ["inspect"],
                "confidence": result.get("confidence", 0.6),
                "objects": result.get("objects", []),
                "source": "nis_reason_video",
                "raw": result,
            }
        # H100 fallback with key frame — only if configured
        if key_frame and H100_REASON_URL:
            try:
                async with httpx.AsyncClient(timeout=45.0) as c:
                    r = await c.post(f"{H100_REASON_URL}/reason", json={
                        "query": task,
                        "image_base64": key_frame,
                        "max_tokens": 300,
                    })
                    if r.status_code == 200:
                        d = r.json()
                        text = d.get("reasoning", d.get("response", ""))
                        return {
                            "scene_description": text[:300] or f"Video analysis: {len(frames_b64)} frames",
                            "action_recommendations": _parse_actions_from_text(text)[:5] or ["inspect"],
                            "confidence": d.get("confidence", 0.6),
                            "objects": [],
                            "source": "h100_reason_video",
                        }
            except Exception as e:
                log.warning("H100 reason_video fallback failed: %s", e)
        return result

    async def generate_video(self, prompt: str, seed_frames: List[str] = None,
                              duration: float = 3.0, style: str = "realistic") -> dict:
        """Request video generation. Tries NIS first, then H100 predict direct."""
        body = {
            "prompt": prompt,
            "seed_frames": seed_frames or [],
            "duration_seconds": duration,
            "style": style,
            "resolution": "640x360",
            "fps": 15,
        }
        result = await self._post("/vision/generate", body, timeout=60.0)
        if not result.get("error"):
            return result
        # H100 direct fallback — only if configured
        if not H100_PREDICT_URL:
            log.debug("video2world fallback skipped (H100_PREDICT_URL not set)")
            return {"error": "predict_unavailable", "detail": "NIS vision/generate failed and no H100 Predict configured"}
        log.info("NIS vision/generate failed, trying H100 predict at %s", H100_PREDICT_URL)
        try:
            async with httpx.AsyncClient(timeout=120.0) as c:
                image_b64 = seed_frames[0] if seed_frames else None
                r = await c.post(f"{H100_PREDICT_URL}/video2world", json={
                    "prompt": prompt,
                    "image_b64": image_b64,
                    "num_frames": 25,
                    "fps": 10,
                    "num_inference_steps": 35,
                })
                if r.status_code == 200:
                    d = r.json()
                    return {
                        "video_base64": d.get("video_b64", ""),
                        "image_base64": d.get("image_b64", ""),
                        "source": "h100_predict_direct",
                        "latency_ms": d.get("latency_ms", 0),
                    }
        except Exception as e:
            log.warning("H100 predict fallback failed: %s", e)
        return result

    async def generate_training_data(self, frames_b64: List[str], labels: List[dict]) -> dict:
        """Generate training data from captured frames."""
        body = {
            "frames": frames_b64,
            "labels": labels,
            "augment": True,
        }
        return await self._post("/cosmos/generate/training_data", body, timeout=30.0)

    async def generation_status(self) -> dict:
        """Check video generation status."""
        return await self._get("/cosmos/generate/status")

    async def transfer(self, source_b64: str, target_b64: str,
                       transfer_type: str = "scene", strength: float = 0.7) -> dict:
        """Cosmos scene/style transfer between frames."""
        body = {
            "source_image": source_b64,
            "target_image": target_b64,
            "transfer_type": transfer_type,  # scene, style, object, lighting
            "strength": strength,
            "preserve_structure": True,
        }
        return await self._post("/vision/generate", body, timeout=45.0)

    async def robot_plan(self, image_b64: str, query: str, robot_state: dict = None) -> dict:
        """Full robot planning — uses NIS /cosmos/reason with image_data."""
        return await self.reason(image_b64, query)

    async def trajectory(self, task: str, image_b64: str = None) -> dict:
        """2D gripper trajectory prediction — routes through NIS /cookoff/robot-plan.
        Returns list of {point_2d: [x,y], label: 'gripper trajectory'} in 0-1000 pixel space.
        """
        try:
            body = {"query": task}
            if image_b64:
                body["image_base64"] = image_b64
            async with httpx.AsyncClient(timeout=60.0) as c:
                r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json=body)
                if r.status_code == 200:
                    d = r.json()
                    traj = (d.get("cosmos_reasoning", {}).get("trajectory")
                            or d.get("trajectory", []))
                    return {"trajectory": traj, "source": "nis_robot_plan",
                            "ok": True, **d}
        except Exception as e:
            log.warning("NIS robot-plan for trajectory failed: %s", e)
        result = await self.reason(image_b64 or "", f"Plan trajectory for: {task}")
        return {"trajectory": [], "source": "reason_fallback",
                "ok": not result.get("error"), **result}

    async def goal_verify(self, goal: str, image_b64: str = None, last_action: str = None) -> dict:
        """Goal verification with CoT — calls H100 /goal-verify (cookbook Goal Verification).
        Returns {goal_complete: bool, reasoning: str, verification: str, next_action: str}.
        """
        # Route through NIS /cosmos/reason (NIS proxies to H100 — Pi can't reach H100 directly)
        return await self.reason(image_b64 or "", f"Has the goal '{goal}' been achieved? Last action: {last_action}")

    async def embodiment_action(self, action: str, context: dict = None) -> dict:
        """Execute embodied action through consciousness API."""
        body = {
            "action": action,
            "context": context or {},
            "robot_id": "neurolinux-pi",
        }
        return await self._post("/v4/consciousness/embodiment/action/execute", body)

    async def autonomous_plan(self, goal: str, observations: List[dict] = None) -> dict:
        """Create autonomous plan through consciousness API."""
        body = {
            "goal": goal,
            "observations": observations or [],
            "constraints": {
                "max_steps": 10,
                "safety_first": True,
                "available_actions": [
                    "inspect", "reach", "grab", "release", "lift", "lower",
                    "rotate_left", "rotate_right", "home", "wave", "pick", "drop",
                ],
            },
        }
        return await self._post("/v4/consciousness/plan", body)

    async def collaborative_reason(self, query: str, context: dict = None) -> dict:
        """Multi-agent collaborative reasoning. NIS schema: problem (required)."""
        body = {
            "problem": query,
            "reasoning_type": "robot_planning",
            "depth": 2,
            "require_consensus": False,
        }
        result = await self._post("/reasoning/collaborative", body)
        if not result.get("error"):
            return result
        # Fallback to /reasoning/collaborate (free-form)
        return await self._post("/reasoning/collaborate", {"query": query, "context": context or {}})


cosmos = CosmosClient()


# ── Video Capture Pipeline ────────────────────────────────────────────────────
async def video_capture_start(fps: int = VIDEO_FPS, max_frames: int = VIDEO_MAX_FRAMES) -> dict:
    """Start capturing video frames from the Pi camera."""
    if not _capture_b64:
        return {"ok": False, "error": "Camera not available"}
    state.video_frames = []
    state.video_capture_active = True
    state.video_fps = fps
    state.mode = CookoffMode.VIDEO_CAPTURE
    if _broadcast:
        await _broadcast("cookoff", {"phase": "video_capture_start", "fps": fps})
    asyncio.create_task(_video_capture_loop(fps, max_frames))
    return {"ok": True, "fps": fps, "max_frames": max_frames}


async def _video_capture_loop(fps: int, max_frames: int):
    """Background task: capture frames at specified FPS."""
    interval = 1.0 / fps
    while state.video_capture_active and len(state.video_frames) < max_frames:
        try:
            b64 = _capture_b64(quality=70)
            if b64:
                state.video_frames.append(b64)
                if _broadcast and len(state.video_frames) % 5 == 0:
                    await _broadcast("cookoff", {
                        "phase": "video_frame",
                        "frame_count": len(state.video_frames),
                        "max_frames": max_frames,
                    })
        except Exception as e:
            log.warning("Video capture error: %s", e)
        await asyncio.sleep(interval)
    state.video_capture_active = False
    state.mode = CookoffMode.IDLE
    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "video_capture_complete",
            "frame_count": len(state.video_frames),
        })
    log.info("Video capture complete: %d frames", len(state.video_frames))


async def video_capture_stop() -> dict:
    """Stop video capture."""
    state.video_capture_active = False
    return {
        "ok": True,
        "frame_count": len(state.video_frames),
        "duration_seconds": len(state.video_frames) / max(state.video_fps, 1),
    }


def video_get_frames(start: int = 0, count: int = 10) -> dict:
    """Get captured video frames (paginated)."""
    frames = state.video_frames[start:start + count]
    return {
        "frames": frames,
        "total": len(state.video_frames),
        "start": start,
        "count": len(frames),
    }


# ── Live-Time Cosmos Reasoning ────────────────────────────────────────────────
async def live_reasoning_start(interval: float = 2.0, query: str = None) -> dict:
    """Start live continuous Cosmos reasoning from camera feed."""
    if not _capture_b64:
        return {"ok": False, "error": "Camera not available"}
    state.live_active = True
    state.live_interval = interval
    state.live_history = []
    state.mode = CookoffMode.LIVE_REASON
    # Official Cosmos Reason 2 egocentric prompt — per cookbook prompt guide
    default_query = (
        "The camera view is my view as a robot arm. "
        "What can be the next immediate action? "
        "Answer the question using the following format: "
        "<think> Your reasoning. </think> "
        "Write your final answer immediately after the </think> tag."
    )
    asyncio.create_task(_live_reasoning_loop(interval, query or default_query))
    if _broadcast:
        await _broadcast("cookoff", {"phase": "live_start", "interval": interval})
    return {"ok": True, "interval": interval}


async def _live_reasoning_loop(interval: float, query: str):
    """Background task: continuous Cosmos reasoning on camera frames."""
    while state.live_active:
        try:
            b64 = _capture_b64(quality=75)
            if not b64:
                await asyncio.sleep(interval)
                continue

            state.total_frames_analyzed += 1
            ts = datetime.utcnow().isoformat()

            # Try NIS Cosmos reasoning first
            result = await cosmos.reason(b64, query, {
                "frame_number": state.total_frames_analyzed,
                "mode": "live",
            })

            # Fallback to local Ollama if all backends fail
            if result.get("error"):
                if _offline_chat:
                    local_result = await _offline_chat(
                        f"You are a robot vision system. Describe what a camera sees and suggest arm actions. Query: {query}",
                        system="You are a robot vision AI. Suggest concrete arm actions: inspect, reach, grab, release, lift, lower, rotate_left, rotate_right, home, wave."
                    )
                    result = {
                        "source": "ollama_fallback",
                        "scene_description": local_result or "Scene analysis unavailable",
                        "action_recommendations": [],
                        "confidence": 0.3,
                        "objects": [],
                    }
                else:
                    result = {
                        "source": "unavailable",
                        "scene_description": "All backends unreachable",
                        "action_recommendations": [],
                        "confidence": 0.0,
                        "objects": [],
                    }

            state.total_reasoning_calls += 1
            state.last_scene = result.get("scene_description", "")
            state.last_confidence = result.get("confidence", 0)

            entry = {
                "ts": ts,
                "frame_number": state.total_frames_analyzed,
                "scene": result.get("scene_description", ""),
                "actions": result.get("action_recommendations", []),
                "confidence": result.get("confidence", 0),
                "objects": result.get("objects", []),
                "source": result.get("source", "unknown"),
                "image_b64": b64[:100] + "...",  # truncated for history
            }
            state.live_history.append(entry)
            if len(state.live_history) > 100:
                state.live_history = state.live_history[-50:]

            # Broadcast to dashboard — event name must match JS cookoffHandleLive
            if _broadcast:
                await _broadcast("cookoff_live", {
                    "ts": ts,
                    "scene": entry["scene"][:200],
                    "actions": entry["actions"],
                    "confidence": entry["confidence"],
                    "objects": entry["objects"][:10],
                    "source": entry["source"],
                    "frame_number": state.total_frames_analyzed,
                    "image_b64": b64,
                })

        except Exception as e:
            log.warning("Live reasoning error: %s", e)
            state.errors.append(f"{datetime.utcnow().isoformat()}: {str(e)[:100]}")

        await asyncio.sleep(interval)

    state.mode = CookoffMode.IDLE
    if _broadcast:
        await _broadcast("cookoff", {"phase": "live_stop", "total_analyzed": state.total_frames_analyzed})


async def live_reasoning_stop() -> dict:
    """Stop live reasoning."""
    state.live_active = False
    return {
        "ok": True,
        "frames_analyzed": state.total_frames_analyzed,
        "history_count": len(state.live_history),
    }


# ── Video Generation (Cosmos World Model) ────────────────────────────────────
async def video_generate(prompt: str, use_captured: bool = True,
                          duration: float = 3.0, style: str = "realistic") -> dict:
    """Generate video using Cosmos world foundation model."""
    state.mode = CookoffMode.VIDEO_GENERATE
    state.generation_status = "starting"

    seed_frames = []
    if use_captured and state.video_frames:
        # Sample evenly from captured frames
        step = max(1, len(state.video_frames) // 5)
        seed_frames = state.video_frames[::step][:5]
    elif _capture_b64:
        # Use single current frame as seed
        b64 = _capture_b64(quality=80)
        if b64:
            seed_frames = [b64]

    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "video_gen_start",
            "prompt": prompt,
            "seed_frames": len(seed_frames),
            "duration": duration,
        })

    state.generation_status = "generating"
    result = await cosmos.generate_video(prompt, seed_frames, duration, style)

    if result.get("error"):
        state.generation_status = "error"
        # Fallback: create a "simulated" generation response
        if _offline_chat:
            desc = await _offline_chat(
                f"Describe a short video based on this prompt: {prompt}. "
                f"Include frame-by-frame description of what happens.",
                system="You are a video description AI. Describe visual scenes frame by frame."
            )
            result = {
                "source": "ollama_simulated",
                "description": desc or "Video generation simulated",
                "video_base64": None,
                "frames_generated": 0,
                "duration": duration,
                "prompt": prompt,
                "status": "simulated",
            }
        else:
            state.mode = CookoffMode.IDLE
            return {"ok": False, "error": result["error"], "detail": result.get("detail")}
    else:
        result["source"] = "cosmos_nis"
        result["status"] = "completed"

    state.generated_video = result.get("video_base64")
    state.generation_status = result.get("status", "completed")
    state.mode = CookoffMode.IDLE

    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "video_gen_complete",
            "status": state.generation_status,
            "has_video": state.generated_video is not None,
            "video_base64": state.generated_video or "",
            "image_base64": result.get("image_base64", result.get("image_b64", "")),
            "description": result.get("description", "")[:200],
            "source": result.get("source"),
        })

    return {
        "ok": True,
        "status": state.generation_status,
        "video_base64": state.generated_video,
        "description": result.get("description", ""),
        "frames_generated": result.get("frames_generated", 0),
        "duration": duration,
        "prompt": prompt,
        "source": result.get("source"),
    }


# ── Cosmos Transfer ───────────────────────────────────────────────────────────
async def cosmos_transfer(transfer_type: str = "scene", strength: float = 0.7,
                           source_b64: str = None, target_b64: str = None) -> dict:
    """Apply Cosmos transfer between two frames/scenes."""
    state.mode = CookoffMode.TRANSFER

    # Get source from captured video or live camera
    if not source_b64 and state.video_frames:
        source_b64 = state.video_frames[0]
    elif not source_b64 and _capture_b64:
        source_b64 = _capture_b64(quality=80)

    if not target_b64 and _capture_b64:
        target_b64 = _capture_b64(quality=80)

    if not source_b64 or not target_b64:
        # Generate synthetic placeholder so Transfer2.5 can still run without a camera
        try:
            import io as _io
            from PIL import Image as _PIL
            _img = _PIL.new("RGB", (320, 240), color=(128, 128, 128))
            _buf = _io.BytesIO()
            _img.save(_buf, format="JPEG", quality=70)
            _placeholder = base64.b64encode(_buf.getvalue()).decode()
        except Exception:
            _placeholder = ""
        if not source_b64:
            source_b64 = _placeholder
        if not target_b64:
            target_b64 = _placeholder
        if not source_b64:
            state.mode = CookoffMode.IDLE
            return {"ok": False, "error": "Need both source and target frames"}

    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "transfer_start",
            "type": transfer_type,
            "strength": strength,
        })

    result = await cosmos.transfer(source_b64, target_b64, transfer_type, strength)

    if result.get("error"):
        # Route through NIS /cookoff/transfer — NIS proxies to H100 Transfer2.5 :8300
        log.info("NIS cosmos.transfer failed, routing through NIS /cookoff/transfer")
        try:
            ctrl = transfer_type if transfer_type in ("edge", "depth", "seg", "vis") else "edge"
            body = {"type": ctrl, "strength": strength}
            if source_b64:
                body["source_image"] = source_b64
            if target_b64:
                body["target_image"] = target_b64
            # Submit job — returns job_id immediately
            async with httpx.AsyncClient(timeout=httpx.Timeout(connect=5.0, read=30.0, write=30.0, pool=5.0)) as c:
                sr = await c.post(f"{NIS_URL}/cookoff/transfer", json=body)
                if sr.status_code != 200:
                    raise Exception(f"NIS /cookoff/transfer HTTP {sr.status_code}: {sr.text[:80]}")
                sd = sr.json()
                job_id = sd.get("job_id")
                if not job_id:
                    raise Exception(f"No job_id in submit response: {sd}")
            log.info("Transfer2.5 job submitted via NIS: %s — polling...", job_id)
            # Poll NIS /cookoff/transfer/status/{job_id} every 20s, up to 15 min
            for _ in range(45):
                await asyncio.sleep(20)
                async with httpx.AsyncClient(timeout=15.0) as c:
                    pr = await c.get(f"{NIS_URL}/cookoff/transfer/status/{job_id}")
                    pd = pr.json()
                status = pd.get("status", "")
                if status == "running":
                    continue
                if pd.get("video_base64") or pd.get("video_b64"):
                    result = pd
                    result.setdefault("source", "nis_transfer25")
                    break
                raise Exception(f"Transfer2.5 job failed: {pd.get('error', status)}")
            else:
                raise Exception("Transfer2.5 timed out after 15 min")
        except Exception as e:
            log.warning("H100 transfer fallback failed: %s", e)
            if _offline_chat:
                desc = await _offline_chat(
                    f"Compare two camera scenes and describe how to transfer the {transfer_type} "
                    f"from scene A to scene B. Strength: {strength}",
                    system="You are a scene transfer AI."
                )
                result = {
                    "source": "ollama_simulated",
                    "description": desc or "Transfer simulated",
                    "transferred_image": None,
                    "status": "simulated",
                }
            else:
                state.mode = CookoffMode.IDLE
                return {"ok": False, "error": result["error"]}
    else:
        result["source"] = "cosmos_nis"
        result["status"] = "completed"

    state.transfer_result = result
    state.mode = CookoffMode.IDLE

    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "transfer_complete",
            "type": transfer_type,
            "status": result.get("status"),
            "source_label": result.get("source"),
            "result_image": result.get("transferred_image", ""),
            "video_base64": result.get("video_base64", ""),
            "description": result.get("description", ""),
        })

    return {
        "ok": True,
        "transfer_type": transfer_type,
        "strength": strength,
        "result_image": result.get("transferred_image") or result.get("image_base64"),
        "description": result.get("description", ""),
        "status": result.get("status"),
        "source": result.get("source"),
    }


# ── Agentic Autonomy Loop ────────────────────────────────────────────────────
async def agent_start(goal: str, max_cycles: int = 20) -> dict:
    """Start the autonomous observe → reason → plan → act → verify loop."""
    if state.agent_active:
        return {"ok": False, "error": "Agent already running"}
    if not _capture_b64 or not _arm_execute:
        return {"ok": False, "error": "Camera or arm not available"}

    state.agent_active = True
    state.agent_goal = goal
    state.agent_plan = []
    state.agent_history = []
    state.agent_cycles = 0
    state.mode = CookoffMode.AUTONOMOUS

    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "agent_start",
            "goal": goal,
            "max_cycles": max_cycles,
        })

    asyncio.create_task(_agent_loop(goal, max_cycles))
    return {"ok": True, "goal": goal, "max_cycles": max_cycles}


async def agent_stop() -> dict:
    """Stop the autonomous agent."""
    state.agent_active = False
    return {
        "ok": True,
        "cycles": state.agent_cycles,
        "actions_executed": state.total_actions_executed,
        "history_count": len(state.agent_history),
    }


async def _agent_loop(goal: str, max_cycles: int):
    """Main agentic autonomy loop."""
    log.info("Agent starting: goal=%s max_cycles=%d", goal, max_cycles)

    while state.agent_active and state.agent_cycles < max_cycles:
        cycle_id = state.agent_cycles + 1
        cycle_start = time.time()

        try:
            # ── Phase 1: OBSERVE ──
            state.agent_phase = AgentPhase.OBSERVE
            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "observe", "goal": goal,
                })

            frame = _capture_b64(quality=75)
            if not frame:
                log.warning("Agent cycle %d: no camera frame", cycle_id)
                await asyncio.sleep(AUTONOMY_INTERVAL)
                continue

            # ── Phase 2: REASON ──
            state.agent_phase = AgentPhase.REASON
            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "reason",
                })

            # Egocentric framing per cookbook: camera view = robot's view
            prev_actions = [h.get('action') for h in state.agent_history[-3:]]
            reason_query = (
                f"The camera view is my view as a robot arm. "
                f"Goal: {goal}. Cycle: {cycle_id}/{max_cycles}. "
                f"Previous actions I took: {prev_actions}. "
                f"What can be the next immediate action closer to me to achieve the goal? "
                f"Available actions: inspect, reach, grab, release, lift, lower, "
                f"rotate_left, rotate_right, home, wave, pick, drop, high, rest. "
                f"Answer the question using the following format: "
                f"<think> Your reasoning. </think> "
                f"Write your final answer immediately after the </think> tag."
            )

            reasoning = await cosmos.reason(frame, reason_query, {
                "cycle": cycle_id,
                "goal": goal,
                "history": [h.get("action") for h in state.agent_history[-5:]],
            })

            # Fallback to Ollama
            if reasoning.get("error") and _offline_chat:
                local = await _offline_chat(reason_query,
                    system="You are a robot arm controller. Reply with exactly one action name from the available list, then a brief reason.")
                reasoning = {
                    "source": "ollama",
                    "scene_description": local or "",
                    "action_recommendations": _parse_actions_from_text(local or ""),
                    "confidence": 0.4,
                }
            else:
                reasoning["source"] = reasoning.get("source", "cosmos")

            state.total_reasoning_calls += 1
            state.last_scene = reasoning.get("scene_description", "")
            state.last_confidence = reasoning.get("confidence", 0)

            scene = reasoning.get("scene_description", "")
            recommended = reasoning.get("action_recommendations", [])
            confidence = reasoning.get("confidence", 0)

            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "reason_complete",
                    "scene": scene[:150],
                    "reasoning": reasoning.get("reasoning", "")[:300],
                    "actions": recommended,
                    "confidence": confidence,
                    "source": reasoning.get("source"),
                    "image_b64": frame,
                })

            # ── Phase 3: PLAN ──
            state.agent_phase = AgentPhase.PLAN
            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "plan",
                    "recommended": recommended,
                })

            # If no actions recommended, try NIS autonomous planner
            if not recommended:
                plan_result = await cosmos.autonomous_plan(goal, [{
                    "scene": scene, "confidence": confidence,
                    "cycle": cycle_id,
                }])
                if plan_result.get("steps"):
                    recommended = [s.get("action", "inspect") for s in plan_result["steps"][:3]]
                elif plan_result.get("error"):
                    # Final fallback: safe default
                    recommended = ["inspect"]

            # Select best action (first recommended that we can execute)
            action = recommended[0] if recommended else "inspect"

            state.agent_plan = [{"action": a, "status": "pending"} for a in recommended]

            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "plan_complete",
                    "selected_action": action,
                    "full_plan": recommended,
                })

            # ── Phase 4: ACT ──
            state.agent_phase = AgentPhase.ACT

            # Get 2D gripper trajectory from Cosmos Reason 2 (cookbook Action CoT)
            trajectory_pts = []
            try:
                traj_result = await cosmos.trajectory(
                    f"{goal} — action: {action}", frame
                )
                trajectory_pts = traj_result.get("trajectory", [])
                if trajectory_pts and _broadcast:
                    await _broadcast("cookoff_live", {
                        "type": "trajectory",
                        "task": f"{action}: {goal}",
                        "trajectory": trajectory_pts,
                        "reasoning": traj_result.get("reasoning", "")[:150],
                        "source": traj_result.get("model", "cosmos-reason2"),
                        "cycle": cycle_id,
                    })
            except Exception as _te:
                log.debug("Trajectory fetch skipped: %s", _te)

            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "act",
                    "action": action,
                    "trajectory_pts": len(trajectory_pts),
                })

            # Execute arm action; pass trajectory waypoints if available
            action_result = await _arm_execute(
                action, speed=800,
                trajectory=trajectory_pts if trajectory_pts else None,
            )
            state.total_actions_executed += 1

            executed_ok = action_result.get("executed", False)

            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "act_complete",
                    "action": action,
                    "executed": executed_ok,
                    "result": {k: v for k, v in action_result.items() if k != "image_b64"},
                })

            # Wait for arm to settle
            await asyncio.sleep(1.5)

            # ── Phase 5: VERIFY ──
            state.agent_phase = AgentPhase.VERIFY
            verify_frame = _capture_b64(quality=75)

            # Goal verification per cookbook Goal Verification pattern
            verify_query = (
                f"The camera view is my view as a robot arm. "
                f"Goal: {goal}. Last action I took: {action} (executed={executed_ok}). "
                f"Has the robot successfully completed this goal? "
                f"Explain why not if incomplete. "
                f"Answer the question using the following format: "
                f"<think> Your reasoning. </think> "
                f"Write your final answer immediately after the </think> tag."
            )

            # Use dedicated goal_verify (cookbook Goal Verification CoT pattern)
            verify_result = await cosmos.goal_verify(goal, verify_frame or frame, action)
            if verify_result.get("error") and _offline_chat:
                local_v = await _offline_chat(verify_query,
                    system="You are verifying robot actions. Say GOAL_COMPLETE if done, or suggest the next action.")
                verify_result = {
                    "source": "ollama",
                    "scene_description": local_v or "",
                    "goal_complete": "goal_complete" in (local_v or "").lower(),
                }

            goal_complete = verify_result.get("goal_complete", False)
            if not goal_complete:
                desc = verify_result.get("verification", verify_result.get("scene_description", ""))
                if "goal_complete" in desc.lower() or ("yes" in desc.lower() and "complete" in desc.lower()):
                    goal_complete = True

            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "verify",
                    "goal_complete": goal_complete,
                    "verification": verify_result.get("scene_description", "")[:150],
                    "source": verify_result.get("source", "unknown"),
                    "image_b64": verify_frame,
                })

            # Record cycle
            cycle_entry = {
                "cycle": cycle_id,
                "ts": datetime.utcnow().isoformat(),
                "scene": scene[:200],
                "action": action,
                "executed": executed_ok,
                "confidence": confidence,
                "goal_complete": goal_complete,
                "duration": round(time.time() - cycle_start, 2),
                "source": reasoning.get("source", "unknown"),
            }
            state.agent_history.append(cycle_entry)
            state.agent_cycles = cycle_id

            if goal_complete:
                log.info("Agent goal complete after %d cycles", cycle_id)
                if _broadcast:
                    await _broadcast("agent_phase", {
                        "cycle": cycle_id, "phase": "goal_complete",
                        "goal": goal, "total_cycles": cycle_id,
                        "total_actions": state.total_actions_executed,
                    })
                break

        except Exception as e:
            log.error("Agent cycle %d error: %s", cycle_id, e)
            state.errors.append(f"cycle_{cycle_id}: {str(e)[:100]}")
            state.agent_cycles = cycle_id
            if _broadcast:
                await _broadcast("agent_phase", {
                    "cycle": cycle_id, "phase": "error", "error": str(e)[:100],
                })

        await asyncio.sleep(AUTONOMY_INTERVAL)

    # Done
    state.agent_active = False
    state.agent_phase = AgentPhase.IDLE
    state.mode = CookoffMode.IDLE
    if _broadcast:
        await _broadcast("cookoff", {
            "phase": "agent_done",
            "goal": goal,
            "cycles": state.agent_cycles,
            "actions": state.total_actions_executed,
        })
    log.info("Agent loop done: %d cycles, %d actions", state.agent_cycles, state.total_actions_executed)


def _parse_actions_from_text(text: str) -> list:
    """Extract action names from free-form text."""
    known = {
        "inspect", "reach", "grab", "release", "lift", "lower",
        "rotate_left", "rotate_right", "home", "wave", "pick", "drop",
        "high", "rest", "open", "close", "extend", "analyze",
    }
    words = text.lower().replace(",", " ").replace(".", " ").split()
    return [w for w in words if w in known][:3] or ["inspect"]


# ── Status / State ────────────────────────────────────────────────────────────
def get_cookoff_status() -> dict:
    """Return full cookoff state for dashboard."""
    return {
        "mode": state.mode.value,
        "initialized": state.initialized,
        "cosmos_model": state.cosmos_model,
        # Video
        "video_frames": len(state.video_frames),
        "video_capture_active": state.video_capture_active,
        "video_fps": state.video_fps,
        # Live reasoning
        "live_active": state.live_active,
        "live_interval": state.live_interval,
        "live_history_count": len(state.live_history),
        # Generation
        "generation_status": state.generation_status,
        "has_generated_video": state.generated_video is not None,
        # Transfer
        "has_transfer_result": state.transfer_result is not None,
        # Agent
        "agent_active": state.agent_active,
        "agent_phase": state.agent_phase.value,
        "agent_goal": state.agent_goal,
        "agent_cycles": state.agent_cycles,
        "agent_plan": state.agent_plan,
        "agent_history": state.agent_history[-10:],
        # Stats
        "total_frames_analyzed": state.total_frames_analyzed,
        "total_actions_executed": state.total_actions_executed,
        "total_reasoning_calls": state.total_reasoning_calls,
        "last_scene": state.last_scene[:200],
        "last_confidence": state.last_confidence,
        "last_source": state.live_history[-1]["source"] if state.live_history else (state.agent_history[-1].get("source","") if state.agent_history else ""),
        "rate_limited": False,
        "nis_url": NIS_URL,
        "errors": state.errors[-5:],
    }


def get_live_history(limit: int = 20) -> list:
    """Get recent live reasoning history."""
    return state.live_history[-limit:]


def get_agent_history(limit: int = 50) -> list:
    """Get agent cycle history."""
    return state.agent_history[-limit:]
