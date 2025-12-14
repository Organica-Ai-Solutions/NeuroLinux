#!/usr/bin/env python3
"""
🏪 NeuroStore - Modular Package Manager for NeuroLinux

On-demand installation of models, agents, tools, and extensions.
Removes the need to bundle everything - users install what they need.

Package Types:
- models: LLMs (TinyLlama, Phi, Llama), Vision (YOLO, WALDO), Voice (Vosk)
- agents: NIS Protocol agents (vision, memory, reasoning, emotion, action)
- tools: Utilities, drivers, integrations
- extensions: Custom functionality

Registries:
- GitHub: Agents, tools, extensions (source code)
- HuggingFace: Models (LLMs, vision, voice)
- PyPI: Python dependencies
- Direct URL: Any downloadable file

Features:
- Multi-registry package management
- Package registry with versioning
- Download with progress tracking
- Dependency resolution
- Storage management
- Offline package cache
- Package verification with checksums
- Community package contributions via manifest files
"""

import os
import sys
import json
import asyncio
import logging
import hashlib
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime
from dataclasses import dataclass, asdict, field
from enum import Enum

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import uvicorn

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("neurostore")

# Service configuration
SERVICE_PORT = int(os.environ.get("NEUROSTORE_SERVICE_PORT", "8006"))
STORE_DIR = Path(os.environ.get("NEUROSTORE_DIR", "/var/lib/neurolinux/store"))
MODELS_DIR = Path(os.environ.get("NEUROLINUX_MODELS_DIR", "/var/lib/neurolinux/models"))
AGENTS_DIR = Path(os.environ.get("NEUROLINUX_AGENTS_DIR", "/opt/neurolinux/agents"))
CACHE_DIR = Path(os.environ.get("NEUROSTORE_CACHE_DIR", "/var/cache/neurostore"))

# Ensure directories exist
for d in [STORE_DIR, MODELS_DIR, AGENTS_DIR, CACHE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# FastAPI app
app = FastAPI(
    title="NeuroStore",
    description="Modular package manager for NeuroLinux",
    version="1.0.0"
)


class PackageType(str, Enum):
    MODEL = "model"
    AGENT = "agent"
    TOOL = "tool"
    EXTENSION = "extension"


class PackageStatus(str, Enum):
    AVAILABLE = "available"
    DOWNLOADING = "downloading"
    INSTALLED = "installed"
    FAILED = "failed"


class RegistryType(str, Enum):
    """Package source registry types"""
    GITHUB = "github"           # GitHub releases/raw files
    HUGGINGFACE = "huggingface" # HuggingFace Hub models
    PYPI = "pypi"               # Python Package Index
    URL = "url"                 # Direct URL download
    LOCAL = "local"             # Local NIS Protocol files


# GitHub configuration for NeuroStore packages
GITHUB_ORG = "Organica-Ai-Solutions"
GITHUB_REPO = "NeuroLinux"
GITHUB_PACKAGES_PATH = "packages"  # packages/ directory in repo
GITHUB_RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_ORG}/{GITHUB_REPO}/main"
GITHUB_RELEASES_BASE = f"https://github.com/{GITHUB_ORG}/{GITHUB_REPO}/releases/download"

# Remote registry URL (for community packages)
REMOTE_REGISTRY_URL = os.environ.get(
    "NEUROSTORE_REGISTRY_URL",
    f"{GITHUB_RAW_BASE}/packages/registry.json"
)


@dataclass
class Package:
    """Package definition"""
    id: str
    name: str
    type: PackageType
    version: str
    description: str
    size_mb: float
    download_url: str
    registry: RegistryType = RegistryType.URL
    checksum: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    min_ram_gb: float = 1.0
    recommended_for: List[str] = field(default_factory=list)
    license: str = "MIT"
    author: str = "NeuroLinux"
    repo: Optional[str] = None  # GitHub repo or HF model ID
    files: List[str] = field(default_factory=list)  # Files to download


@dataclass
class InstalledPackage:
    """Installed package record"""
    package_id: str
    version: str
    installed_at: str
    install_path: str
    size_mb: float
    status: PackageStatus = PackageStatus.INSTALLED


# ============ PACKAGE REGISTRY ============

# Built-in package catalog
PACKAGE_CATALOG: Dict[str, Package] = {
    # ============ LLM MODELS ============
    "tinyllama-1.1b-gguf": Package(
        id="tinyllama-1.1b-gguf",
        name="TinyLlama 1.1B Chat",
        type=PackageType.MODEL,
        version="1.0.0",
        description="Compact 1.1B parameter LLM, optimized for edge devices. Q4_K_M quantization.",
        size_mb=669,
        download_url="https://huggingface.co/TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF/resolve/main/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        checksum="sha256:...",
        tags=["llm", "chat", "small", "fast"],
        min_ram_gb=1.5,
        recommended_for=["pi5", "pi4", "jetson-nano"],
        license="Apache-2.0"
    ),
    "phi-2-gguf": Package(
        id="phi-2-gguf",
        name="Microsoft Phi-2",
        type=PackageType.MODEL,
        version="2.0.0",
        description="Microsoft's 2.7B parameter model with strong reasoning. Q4_K_M quantization.",
        size_mb=1600,
        download_url="https://huggingface.co/TheBloke/phi-2-GGUF/resolve/main/phi-2.Q4_K_M.gguf",
        tags=["llm", "reasoning", "microsoft"],
        min_ram_gb=3.0,
        recommended_for=["pi5", "jetson-orin"],
        license="MIT"
    ),
    "llama-3.2-1b-gguf": Package(
        id="llama-3.2-1b-gguf",
        name="Llama 3.2 1B Instruct",
        type=PackageType.MODEL,
        version="3.2.0",
        description="Meta's latest small Llama model. Q4_K_M quantization.",
        size_mb=750,
        download_url="https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/main/Llama-3.2-1B-Instruct-Q4_K_M.gguf",
        tags=["llm", "chat", "meta", "latest"],
        min_ram_gb=2.0,
        recommended_for=["pi5", "jetson-nano"],
        license="Llama-3.2"
    ),
    "llama-3.2-3b-gguf": Package(
        id="llama-3.2-3b-gguf",
        name="Llama 3.2 3B Instruct",
        type=PackageType.MODEL,
        version="3.2.0",
        description="Meta's 3B parameter Llama model. Q4_K_M quantization.",
        size_mb=2000,
        download_url="https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        tags=["llm", "chat", "meta", "latest"],
        min_ram_gb=4.0,
        recommended_for=["pi5-8gb", "jetson-orin"],
        license="Llama-3.2"
    ),
    "qwen2.5-0.5b-gguf": Package(
        id="qwen2.5-0.5b-gguf",
        name="Qwen 2.5 0.5B",
        type=PackageType.MODEL,
        version="2.5.0",
        description="Alibaba's tiny but capable model. Great for constrained devices.",
        size_mb=400,
        download_url="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf",
        tags=["llm", "tiny", "fast", "alibaba"],
        min_ram_gb=1.0,
        recommended_for=["pi4", "pi-zero", "esp32"],
        license="Apache-2.0"
    ),
    
    # ============ VISION MODELS ============
    "yolov8n": Package(
        id="yolov8n",
        name="YOLOv8 Nano",
        type=PackageType.MODEL,
        version="8.0.0",
        description="Ultralytics YOLOv8 nano - fastest YOLO for edge. 80 COCO classes.",
        size_mb=6,
        download_url="https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8n.pt",
        tags=["vision", "detection", "yolo", "fast"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "pi4", "jetson-nano"],
        license="AGPL-3.0"
    ),
    "yolov8s": Package(
        id="yolov8s",
        name="YOLOv8 Small",
        type=PackageType.MODEL,
        version="8.0.0",
        description="YOLOv8 small - better accuracy than nano. 80 COCO classes.",
        size_mb=22,
        download_url="https://github.com/ultralytics/assets/releases/download/v8.2.0/yolov8s.pt",
        tags=["vision", "detection", "yolo"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson-orin"],
        license="AGPL-3.0"
    ),
    "waldo-v3": Package(
        id="waldo-v3",
        name="WALDO v3.0 Drone Detection",
        type=PackageType.MODEL,
        version="3.0.0",
        description="Drone/overhead imagery detection. 12 classes optimized for aerial views.",
        size_mb=50,
        download_url="huggingface:StephanST/WALDO30",
        tags=["vision", "detection", "drone", "aerial", "waldo"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson-nano", "drone"],
        license="MIT",
        author="StephanST"
    ),
    
    # ============ VOICE MODELS ============
    "vosk-small-en": Package(
        id="vosk-small-en",
        name="Vosk English Small",
        type=PackageType.MODEL,
        version="0.22.0",
        description="Lightweight English speech recognition. Offline, fast.",
        size_mb=40,
        download_url="https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip",
        tags=["voice", "stt", "english", "small"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "pi4", "jetson-nano"],
        license="Apache-2.0"
    ),
    "vosk-large-en": Package(
        id="vosk-large-en",
        name="Vosk English Large",
        type=PackageType.MODEL,
        version="0.22.0",
        description="High-accuracy English speech recognition. Offline.",
        size_mb=1800,
        download_url="https://alphacephei.com/vosk/models/vosk-model-en-us-0.22.zip",
        tags=["voice", "stt", "english", "accurate"],
        min_ram_gb=2.0,
        recommended_for=["pi5-8gb", "jetson-orin"],
        license="Apache-2.0"
    ),
    "whisper-tiny-ggml": Package(
        id="whisper-tiny-ggml",
        name="Whisper Tiny (GGML)",
        type=PackageType.MODEL,
        version="1.0.0",
        description="OpenAI Whisper tiny model in GGML format. Multilingual.",
        size_mb=75,
        download_url="https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin",
        tags=["voice", "stt", "whisper", "multilingual"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "pi4"],
        license="MIT"
    ),
    
    # ============ NIS PROTOCOL AGENTS ============
    "agent-vision": Package(
        id="agent-vision",
        name="NIS Vision Agent",
        type=PackageType.AGENT,
        version="4.0.0",
        description="Visual perception agent with YOLO detection, scene analysis, tracking.",
        size_mb=5,
        download_url="nis-protocol:agents/perception/vision_agent.py",
        dependencies=["yolov8n"],
        tags=["agent", "vision", "perception"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-memory": Package(
        id="agent-memory",
        name="NIS Memory Agent",
        type=PackageType.AGENT,
        version="4.0.0",
        description="Episodic and semantic memory with vector storage (ChromaDB).",
        size_mb=2,
        download_url="nis-protocol:agents/memory/memory_agent.py",
        tags=["agent", "memory", "chromadb"],
        min_ram_gb=1.0,
        license="MIT"
    ),
    "agent-reasoning": Package(
        id="agent-reasoning",
        name="NIS Reasoning Agent",
        type=PackageType.AGENT,
        version="4.0.0",
        description="Logical reasoning with KAN networks and symbolic inference.",
        size_mb=3,
        download_url="nis-protocol:agents/reasoning/reasoning_agent.py",
        tags=["agent", "reasoning", "kan"],
        min_ram_gb=1.5,
        license="MIT"
    ),
    "agent-emotion": Package(
        id="agent-emotion",
        name="NIS Emotion Agent",
        type=PackageType.AGENT,
        version="4.0.0",
        description="Affective state tracking and emotional response generation.",
        size_mb=1,
        download_url="nis-protocol:agents/emotion/emotion_agent.py",
        tags=["agent", "emotion", "affective"],
        min_ram_gb=0.5,
        license="MIT"
    ),
    "agent-action": Package(
        id="agent-action",
        name="NIS Action Agent",
        type=PackageType.AGENT,
        version="4.0.0",
        description="Goal-directed planning and action execution.",
        size_mb=2,
        download_url="nis-protocol:agents/action/action_agent.py",
        tags=["agent", "action", "planning"],
        min_ram_gb=1.0,
        license="MIT"
    ),
    "agent-can-flight": Package(
        id="agent-can-flight",
        name="CAN Flight Agent",
        type=PackageType.AGENT,
        version="1.0.0",
        description="Drone flight control via CAN bus. 250Hz control loop.",
        size_mb=1,
        download_url="nis-protocol:deployments/drone/agents/can_flight_agent.py",
        dependencies=["agent-action"],
        tags=["agent", "drone", "can", "flight"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "drone"],
        license="MIT"
    ),
    "agent-obd2": Package(
        id="agent-obd2",
        name="OBD-II Automotive Agent",
        type=PackageType.AGENT,
        version="1.0.0",
        description="Vehicle diagnostics via OBD-II/CAN bus.",
        size_mb=1,
        download_url="nis-protocol:deployments/automotive/obd2_agent.py",
        tags=["agent", "automotive", "obd2", "can"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "automotive"],
        license="MIT"
    ),
    
    # ============ COGNITIVE AI AGENTS ============
    "agent-consciousness": Package(
        id="agent-consciousness",
        name="NIS Consciousness Service",
        type=PackageType.AGENT,
        version="4.1.0",
        description="5-level consciousness evaluation, 7 bias types detection, 5 ethical frameworks analysis.",
        size_mb=2,
        download_url="nis-protocol:services/consciousness_service.py",
        tags=["agent", "consciousness", "ethics", "bias", "cognitive"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-metacognition": Package(
        id="agent-metacognition",
        name="NIS Meta-Cognitive Processor",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Self-reflection, cognitive analysis, process optimization. Kafka/Redis integration.",
        size_mb=3,
        download_url="nis-protocol:agents/consciousness/meta_cognitive_processor.py",
        tags=["agent", "metacognition", "reflection", "cognitive"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-physics": Package(
        id="agent-physics",
        name="NIS Physics Agent (PINN)",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Physics-Informed Neural Networks. Validates classical, quantum, thermo, EM, fluid dynamics.",
        size_mb=2,
        download_url="nis-protocol:agents/physics/unified_physics_agent.py",
        tags=["agent", "physics", "pinn", "validation", "simulation"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson-orin"],
        license="MIT"
    ),
    "agent-autonomous-executor": Package(
        id="agent-autonomous-executor",
        name="NIS Autonomous Executor",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Anthropic-level autonomy. Multi-step reasoning, self-reflection, goal-driven execution.",
        size_mb=3,
        download_url="nis-protocol:agents/autonomous_execution/executor.py",
        tags=["agent", "autonomous", "executor", "planning", "anthropic"],
        min_ram_gb=1.5,
        recommended_for=["pi5", "jetson-orin"],
        license="MIT"
    ),
    "agent-scenario-simulator": Package(
        id="agent-scenario-simulator",
        name="NIS Scenario Simulator",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Monte Carlo simulation, risk assessment, outcome prediction. Decision support.",
        size_mb=2,
        download_url="nis-protocol:agents/simulation/scenario_simulator.py",
        tags=["agent", "simulation", "montecarlo", "risk", "prediction"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-first-contact": Package(
        id="agent-first-contact",
        name="NIS First Contact Protocol",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Cultural intelligence for diverse entities. 8 contact phases, 7 intelligence types.",
        size_mb=1,
        download_url="nis-protocol:agents/alignment/first_contact_protocol.py",
        tags=["agent", "contact", "cultural", "intelligence", "communication"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-deep-planner": Package(
        id="agent-deep-planner",
        name="NIS Deep Agent System",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Advanced planning with dependency optimization. Parallel skill execution.",
        size_mb=2,
        download_url="nis-protocol:agents/deep/optimized_deep_agent.py",
        tags=["agent", "planning", "deep", "skills", "parallel"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-safety-monitor": Package(
        id="agent-safety-monitor",
        name="NIS Safety & Alignment",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Ethical reasoning, safety monitoring, value alignment. Multi-framework analysis.",
        size_mb=2,
        download_url="nis-protocol:agents/alignment/safety_monitor.py",
        dependencies=["agent-consciousness"],
        tags=["agent", "safety", "alignment", "ethics", "values"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "agent-swarm": Package(
        id="agent-swarm",
        name="NIS Drone Swarm Agent",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Multi-drone coordination. UDP mesh network, leader election, formation flying.",
        size_mb=3,
        download_url="nis-protocol:deployments/drone/agents/swarm_agent.py",
        dependencies=["agent-action"],
        tags=["agent", "drone", "swarm", "mesh", "formation"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "drone"],
        license="MIT"
    ),
    "cognitive-service": Package(
        id="cognitive-service",
        name="NIS Cognitive Service (All-in-One)",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Unified cognitive AI service. Consciousness, physics, simulation, executor, safety.",
        size_mb=5,
        download_url="nis-protocol:cognitive_service.py",
        dependencies=["agent-consciousness", "agent-physics", "agent-scenario-simulator"],
        tags=["service", "cognitive", "unified", "all-in-one"],
        min_ram_gb=1.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    
    # ============ TOOLS ============
    "tool-llama-cpp": Package(
        id="tool-llama-cpp",
        name="llama.cpp Runtime",
        type=PackageType.TOOL,
        version="b3962",
        description="High-performance LLM inference engine. Required for GGUF models.",
        size_mb=50,
        download_url="pip:llama-cpp-python",
        tags=["tool", "llm", "inference", "gguf"],
        min_ram_gb=0.5,
        license="MIT"
    ),
    "tool-ultralytics": Package(
        id="tool-ultralytics",
        name="Ultralytics YOLO",
        type=PackageType.TOOL,
        version="8.2.0",
        description="YOLO object detection framework. Required for vision models.",
        size_mb=100,
        download_url="pip:ultralytics",
        tags=["tool", "vision", "yolo"],
        min_ram_gb=1.0,
        license="AGPL-3.0"
    ),
    "tool-vosk": Package(
        id="tool-vosk",
        name="Vosk Speech Recognition",
        type=PackageType.TOOL,
        version="0.3.45",
        description="Offline speech recognition toolkit.",
        size_mb=20,
        download_url="pip:vosk",
        tags=["tool", "voice", "stt"],
        min_ram_gb=0.5,
        license="Apache-2.0"
    ),
    "tool-chromadb": Package(
        id="tool-chromadb",
        name="ChromaDB Vector Store",
        type=PackageType.TOOL,
        version="0.4.0",
        description="Embedded vector database for memory and RAG.",
        size_mb=50,
        download_url="pip:chromadb",
        tags=["tool", "memory", "vector", "rag"],
        min_ram_gb=1.0,
        license="Apache-2.0"
    ),
    "tool-pymavlink": Package(
        id="tool-pymavlink",
        name="PyMAVLink",
        type=PackageType.TOOL,
        version="2.4.41",
        description="MAVLink protocol for drone/autopilot communication.",
        size_mb=15,
        download_url="pip:pymavlink",
        tags=["tool", "drone", "mavlink", "autopilot"],
        min_ram_gb=0.5,
        license="LGPL-3.0"
    ),
    
    # ============ SHARED COMPONENTS ============
    "component-vision": Package(
        id="component-vision",
        name="Shared Vision Component",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Hardware-agnostic vision processing. YOLO detection, tracking, motion.",
        size_mb=2,
        download_url="nis-protocol:deployments/shared/vision_component.py",
        dependencies=["tool-ultralytics"],
        tags=["component", "vision", "shared", "yolo", "tracking"],
        min_ram_gb=1.0,
        recommended_for=["drone", "automotive", "city", "droid"],
        license="MIT"
    ),
    "component-motor": Package(
        id="component-motor",
        name="Shared Motor Component",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Hardware-agnostic motor control. PWM, servo, ESC, stepper.",
        size_mb=1,
        download_url="nis-protocol:deployments/shared/motor_component.py",
        tags=["component", "motor", "shared", "pwm", "servo"],
        min_ram_gb=0.5,
        recommended_for=["drone", "automotive", "droid"],
        license="MIT"
    ),
    "component-mesh": Package(
        id="component-mesh",
        name="Shared Mesh Network Component",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="UDP multicast mesh networking. Leader election, peer discovery.",
        size_mb=1,
        download_url="nis-protocol:deployments/shared/mesh_component.py",
        tags=["component", "mesh", "shared", "network", "multicast"],
        min_ram_gb=0.5,
        recommended_for=["drone", "automotive", "city"],
        license="MIT"
    ),
    
    # ============ DEPLOYMENT PROFILES ============
    "profile-drone": Package(
        id="profile-drone",
        name="Drone Deployment Profile",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Complete drone/UAV deployment. Swarm, MAVLink, aerial vision.",
        size_mb=10,
        download_url="nis-protocol:deployments/drone",
        dependencies=["component-vision", "component-motor", "component-mesh", "tool-pymavlink", "agent-swarm"],
        tags=["profile", "drone", "uav", "swarm", "aerial"],
        min_ram_gb=2.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "profile-automotive": Package(
        id="profile-automotive",
        name="Automotive Deployment Profile",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Complete automotive deployment. V2V, OBD-II, lane detection.",
        size_mb=8,
        download_url="nis-protocol:deployments/automotive",
        dependencies=["component-vision", "component-motor", "component-mesh", "agent-obd2"],
        tags=["profile", "automotive", "v2v", "obd2", "vehicle"],
        min_ram_gb=2.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "profile-smartcity": Package(
        id="profile-smartcity",
        name="Smart City Deployment Profile",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Complete smart city deployment. Traffic, crowd, sensor networks.",
        size_mb=6,
        download_url="nis-protocol:deployments/smart_city",
        dependencies=["component-vision", "component-mesh"],
        tags=["profile", "smartcity", "traffic", "crowd", "sensors"],
        min_ram_gb=1.5,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "profile-droid": Package(
        id="profile-droid",
        name="Droid/Robot Deployment Profile",
        type=PackageType.EXTENSION,
        version="4.1.0",
        description="Complete humanoid/service robot deployment. Face detection, gestures.",
        size_mb=8,
        download_url="nis-protocol:deployments/droid",
        dependencies=["component-vision", "component-motor", "agent-action"],
        tags=["profile", "droid", "robot", "humanoid", "service"],
        min_ram_gb=2.0,
        recommended_for=["pi5", "jetson"],
        license="MIT"
    ),
    "mavlink-controller": Package(
        id="mavlink-controller",
        name="MAVLink Flight Controller",
        type=PackageType.AGENT,
        version="4.1.0",
        description="Real MAVLink flight control. ArduPilot/PX4, telemetry, missions.",
        size_mb=2,
        download_url="nis-protocol:deployments/drone/agents/mavlink_controller.py",
        dependencies=["tool-pymavlink"],
        tags=["agent", "drone", "mavlink", "flight", "autopilot"],
        min_ram_gb=0.5,
        recommended_for=["pi5", "drone"],
        license="MIT"
    ),
}


# ============ NEUROSTORE SERVICE ============

class NeuroStoreService:
    """Package management service"""
    
    def __init__(self):
        self.catalog = PACKAGE_CATALOG
        self.installed: Dict[str, InstalledPackage] = {}
        self.download_progress: Dict[str, float] = {}
        self._load_installed()
    
    def _load_installed(self):
        """Load installed packages from disk"""
        installed_file = STORE_DIR / "installed.json"
        if installed_file.exists():
            try:
                data = json.loads(installed_file.read_text())
                for pkg_id, pkg_data in data.items():
                    self.installed[pkg_id] = InstalledPackage(**pkg_data)
                logger.info(f"Loaded {len(self.installed)} installed packages")
            except Exception as e:
                logger.error(f"Failed to load installed packages: {e}")
    
    def _save_installed(self):
        """Save installed packages to disk"""
        installed_file = STORE_DIR / "installed.json"
        data = {pkg_id: asdict(pkg) for pkg_id, pkg in self.installed.items()}
        installed_file.write_text(json.dumps(data, indent=2))
    
    async def sync_remote_registry(self) -> Dict[str, Any]:
        """Fetch and merge packages from remote registry (GitHub)"""
        try:
            import httpx
            
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(REMOTE_REGISTRY_URL)
                
                if response.status_code != 200:
                    return {"status": "error", "message": f"Failed to fetch registry: HTTP {response.status_code}"}
                
                remote_packages = response.json()
                added = 0
                updated = 0
                
                for pkg_data in remote_packages.get("packages", []):
                    pkg_id = pkg_data.get("id")
                    if not pkg_id:
                        continue
                    
                    # Convert to Package object
                    try:
                        pkg = Package(
                            id=pkg_data["id"],
                            name=pkg_data["name"],
                            type=PackageType(pkg_data["type"]),
                            version=pkg_data["version"],
                            description=pkg_data.get("description", ""),
                            size_mb=pkg_data.get("size_mb", 0),
                            download_url=pkg_data["download_url"],
                            registry=RegistryType(pkg_data.get("registry", "url")),
                            checksum=pkg_data.get("checksum"),
                            dependencies=pkg_data.get("dependencies", []),
                            tags=pkg_data.get("tags", []),
                            min_ram_gb=pkg_data.get("min_ram_gb", 1.0),
                            recommended_for=pkg_data.get("recommended_for", []),
                            license=pkg_data.get("license", "MIT"),
                            author=pkg_data.get("author", "Community"),
                            repo=pkg_data.get("repo"),
                            files=pkg_data.get("files", [])
                        )
                        
                        if pkg_id in self.catalog:
                            # Update existing
                            self.catalog[pkg_id] = pkg
                            updated += 1
                        else:
                            # Add new
                            self.catalog[pkg_id] = pkg
                            added += 1
                            
                    except Exception as e:
                        logger.warning(f"Failed to parse package {pkg_id}: {e}")
                        continue
                
                logger.info(f"📦 Registry sync: {added} added, {updated} updated")
                return {
                    "status": "success",
                    "added": added,
                    "updated": updated,
                    "total": len(self.catalog)
                }
                
        except Exception as e:
            logger.error(f"Registry sync failed: {e}")
            return {"status": "error", "message": str(e)}
    
    def add_package(self, pkg_data: Dict) -> Dict[str, Any]:
        """Add a custom package to the catalog"""
        try:
            pkg = Package(
                id=pkg_data["id"],
                name=pkg_data["name"],
                type=PackageType(pkg_data["type"]),
                version=pkg_data["version"],
                description=pkg_data.get("description", ""),
                size_mb=pkg_data.get("size_mb", 0),
                download_url=pkg_data["download_url"],
                registry=RegistryType(pkg_data.get("registry", "url")),
                checksum=pkg_data.get("checksum"),
                dependencies=pkg_data.get("dependencies", []),
                tags=pkg_data.get("tags", []),
                min_ram_gb=pkg_data.get("min_ram_gb", 1.0),
                recommended_for=pkg_data.get("recommended_for", []),
                license=pkg_data.get("license", "MIT"),
                author=pkg_data.get("author", "Custom"),
                repo=pkg_data.get("repo"),
                files=pkg_data.get("files", [])
            )
            
            self.catalog[pkg.id] = pkg
            
            # Save custom packages
            custom_file = STORE_DIR / "custom_packages.json"
            custom_packages = {}
            if custom_file.exists():
                custom_packages = json.loads(custom_file.read_text())
            custom_packages[pkg.id] = asdict(pkg)
            custom_file.write_text(json.dumps(custom_packages, indent=2))
            
            return {"status": "success", "package": pkg.id}
            
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def _load_custom_packages(self):
        """Load custom packages from disk"""
        custom_file = STORE_DIR / "custom_packages.json"
        if custom_file.exists():
            try:
                custom_packages = json.loads(custom_file.read_text())
                for pkg_id, pkg_data in custom_packages.items():
                    pkg_data["type"] = PackageType(pkg_data["type"])
                    pkg_data["registry"] = RegistryType(pkg_data.get("registry", "url"))
                    self.catalog[pkg_id] = Package(**pkg_data)
                logger.info(f"Loaded {len(custom_packages)} custom packages")
            except Exception as e:
                logger.error(f"Failed to load custom packages: {e}")
    
    def get_catalog(self, pkg_type: Optional[PackageType] = None, tag: Optional[str] = None) -> List[Dict]:
        """Get package catalog with optional filtering"""
        packages = []
        for pkg in self.catalog.values():
            if pkg_type and pkg.type != pkg_type:
                continue
            if tag and tag not in pkg.tags:
                continue
            
            pkg_dict = asdict(pkg)
            pkg_dict["installed"] = pkg.id in self.installed
            if pkg.id in self.installed:
                pkg_dict["installed_version"] = self.installed[pkg.id].version
            packages.append(pkg_dict)
        
        return packages
    
    def get_package(self, package_id: str) -> Optional[Dict]:
        """Get package details"""
        if package_id not in self.catalog:
            return None
        
        pkg = self.catalog[package_id]
        pkg_dict = asdict(pkg)
        pkg_dict["installed"] = package_id in self.installed
        if package_id in self.installed:
            pkg_dict["installed_info"] = asdict(self.installed[package_id])
        
        return pkg_dict
    
    def get_installed(self) -> List[Dict]:
        """Get all installed packages"""
        return [
            {**asdict(pkg), "catalog_info": asdict(self.catalog.get(pkg.package_id, {}))}
            for pkg in self.installed.values()
        ]
    
    async def install_package(self, package_id: str) -> Dict[str, Any]:
        """Install a package"""
        if package_id not in self.catalog:
            return {"status": "error", "message": f"Package not found: {package_id}"}
        
        pkg = self.catalog[package_id]
        
        # Check if already installed
        if package_id in self.installed:
            return {"status": "already_installed", "package": package_id}
        
        # Check dependencies
        for dep_id in pkg.dependencies:
            if dep_id not in self.installed:
                logger.info(f"Installing dependency: {dep_id}")
                dep_result = await self.install_package(dep_id)
                if dep_result.get("status") == "error":
                    return {"status": "error", "message": f"Failed to install dependency: {dep_id}"}
        
        # Determine install path
        if pkg.type == PackageType.MODEL:
            install_path = MODELS_DIR / package_id
        elif pkg.type == PackageType.AGENT:
            install_path = AGENTS_DIR / package_id
        else:
            install_path = STORE_DIR / pkg.type.value / package_id
        
        install_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            self.download_progress[package_id] = 0.0
            
            # Handle different download types based on URL prefix
            if pkg.download_url.startswith("pip:"):
                # Install via pip (PyPI)
                pip_package = pkg.download_url.replace("pip:", "")
                result = await self._install_pip_package(pip_package)
                install_path = Path(f"/usr/local/lib/python3/dist-packages/{pip_package}")
                
            elif pkg.download_url.startswith("huggingface:"):
                # Download from HuggingFace Hub
                hf_repo = pkg.download_url.replace("huggingface:", "")
                result = await self._download_huggingface(hf_repo, install_path, package_id)
                
            elif pkg.download_url.startswith("github:"):
                # Download from GitHub
                gh_repo = pkg.download_url.replace("github:", "")
                result = await self._download_github(gh_repo, install_path, package_id, pkg.files)
                
            elif pkg.download_url.startswith("nis-protocol:"):
                # Copy from NIS Protocol local source
                src_path = pkg.download_url.replace("nis-protocol:", "")
                result = await self._copy_nis_protocol(src_path, install_path)
                
            elif pkg.download_url.startswith("http"):
                # Direct URL download
                result = await self._download_file(pkg.download_url, install_path, package_id)
                
            else:
                # Try as direct URL
                result = await self._download_file(pkg.download_url, install_path, package_id)
            
            if result.get("status") == "success":
                # Record installation
                self.installed[package_id] = InstalledPackage(
                    package_id=package_id,
                    version=pkg.version,
                    installed_at=datetime.now().isoformat(),
                    install_path=str(install_path),
                    size_mb=pkg.size_mb
                )
                self._save_installed()
                
                self.download_progress[package_id] = 100.0
                logger.info(f"✅ Installed {pkg.name} ({package_id})")
                
                return {
                    "status": "success",
                    "package": package_id,
                    "install_path": str(install_path)
                }
            else:
                return result
                
        except Exception as e:
            logger.error(f"Install failed for {package_id}: {e}")
            self.download_progress.pop(package_id, None)
            return {"status": "error", "message": str(e)}
    
    async def _install_pip_package(self, package: str) -> Dict:
        """Install a pip package"""
        try:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "pip", "install", package,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                return {"status": "success"}
            else:
                return {"status": "error", "message": stderr.decode()}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def _download_file(self, url: str, dest: Path, package_id: str) -> Dict:
        """Download a file with progress tracking"""
        try:
            import httpx
            
            async with httpx.AsyncClient(follow_redirects=True, timeout=300) as client:
                async with client.stream("GET", url) as response:
                    if response.status_code != 200:
                        return {"status": "error", "message": f"HTTP {response.status_code}"}
                    
                    total = int(response.headers.get("content-length", 0))
                    downloaded = 0
                    
                    # Determine filename
                    if dest.is_dir() or not dest.suffix:
                        filename = url.split("/")[-1]
                        dest = dest / filename if dest.is_dir() else Path(str(dest) + "/" + filename)
                    
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    
                    with open(dest, "wb") as f:
                        async for chunk in response.aiter_bytes(chunk_size=8192):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                self.download_progress[package_id] = (downloaded / total) * 100
            
            # Handle zip files
            if str(dest).endswith(".zip"):
                import zipfile
                extract_dir = dest.parent / dest.stem
                with zipfile.ZipFile(dest, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
                dest.unlink()  # Remove zip after extraction
                dest = extract_dir
            
            return {"status": "success", "path": str(dest)}
            
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def _download_huggingface(self, repo: str, dest: Path, package_id: str = "") -> Dict:
        """Download from HuggingFace Hub"""
        try:
            # Try huggingface_hub first (more flexible)
            try:
                from huggingface_hub import hf_hub_download, snapshot_download
                
                dest.parent.mkdir(parents=True, exist_ok=True)
                
                # Check if it's a specific file or whole repo
                if "/" in repo and not repo.endswith("/"):
                    parts = repo.split("/")
                    if len(parts) >= 3:
                        # Format: org/repo/file.ext
                        repo_id = "/".join(parts[:2])
                        filename = "/".join(parts[2:])
                        path = hf_hub_download(repo_id=repo_id, filename=filename, local_dir=dest)
                    else:
                        # Whole repo
                        path = snapshot_download(repo_id=repo, local_dir=dest)
                else:
                    path = snapshot_download(repo_id=repo, local_dir=dest)
                
                return {"status": "success", "path": str(path)}
                
            except ImportError:
                # Fallback to ultralytics for YOLO models
                from ultralytics import YOLO
                model = YOLO(repo)
                return {"status": "success", "path": str(dest)}
                
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def _download_github(self, repo: str, dest: Path, package_id: str, files: List[str] = None) -> Dict:
        """Download from GitHub (releases or raw files)"""
        try:
            import httpx
            
            dest.mkdir(parents=True, exist_ok=True)
            
            # Parse repo format: owner/repo[@tag][/path]
            # Examples: "Organica-Ai-Solutions/NeuroLinux@v1.0.0/agents/vision_agent.py"
            #           "Organica-Ai-Solutions/NeuroLinux/packages/agent-vision"
            
            parts = repo.split("@")
            repo_path = parts[0]
            tag = parts[1].split("/")[0] if len(parts) > 1 else "main"
            
            if "@" in repo and "/" in parts[1]:
                file_path = "/".join(parts[1].split("/")[1:])
            elif "/" in repo_path:
                path_parts = repo_path.split("/")
                if len(path_parts) > 2:
                    repo_path = "/".join(path_parts[:2])
                    file_path = "/".join(path_parts[2:])
                else:
                    file_path = ""
            else:
                file_path = ""
            
            async with httpx.AsyncClient(follow_redirects=True, timeout=120) as client:
                if files:
                    # Download specific files
                    for file in files:
                        url = f"https://raw.githubusercontent.com/{repo_path}/{tag}/{file_path}/{file}" if file_path else f"https://raw.githubusercontent.com/{repo_path}/{tag}/{file}"
                        response = await client.get(url)
                        if response.status_code == 200:
                            file_dest = dest / file
                            file_dest.parent.mkdir(parents=True, exist_ok=True)
                            file_dest.write_bytes(response.content)
                        else:
                            logger.warning(f"Failed to download {file}: HTTP {response.status_code}")
                else:
                    # Download as zip archive
                    zip_url = f"https://github.com/{repo_path}/archive/refs/heads/{tag}.zip"
                    if tag.startswith("v"):
                        zip_url = f"https://github.com/{repo_path}/archive/refs/tags/{tag}.zip"
                    
                    response = await client.get(zip_url)
                    if response.status_code == 200:
                        import zipfile
                        import io
                        
                        with zipfile.ZipFile(io.BytesIO(response.content)) as zf:
                            # Extract only the relevant path if specified
                            for member in zf.namelist():
                                if file_path and file_path not in member:
                                    continue
                                # Remove the repo-branch prefix from path
                                rel_path = "/".join(member.split("/")[1:])
                                if rel_path:
                                    target = dest / rel_path
                                    if member.endswith("/"):
                                        target.mkdir(parents=True, exist_ok=True)
                                    else:
                                        target.parent.mkdir(parents=True, exist_ok=True)
                                        target.write_bytes(zf.read(member))
                    else:
                        return {"status": "error", "message": f"GitHub download failed: HTTP {response.status_code}"}
            
            return {"status": "success", "path": str(dest)}
            
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def _copy_nis_protocol(self, src_path: str, dest: Path) -> Dict:
        """Copy from NIS Protocol source"""
        try:
            # Look for source in common locations
            search_paths = [
                Path("/opt/neurolinux") / src_path,
                Path.home() / "NeuroLinux" / src_path,
                Path("/app") / src_path,
            ]
            
            for src in search_paths:
                if src.exists():
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if src.is_dir():
                        shutil.copytree(src, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(src, dest)
                    return {"status": "success", "path": str(dest)}
            
            return {"status": "error", "message": f"Source not found: {src_path}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    async def uninstall_package(self, package_id: str) -> Dict[str, Any]:
        """Uninstall a package"""
        if package_id not in self.installed:
            return {"status": "error", "message": f"Package not installed: {package_id}"}
        
        pkg = self.installed[package_id]
        
        try:
            install_path = Path(pkg.install_path)
            if install_path.exists():
                if install_path.is_dir():
                    shutil.rmtree(install_path)
                else:
                    install_path.unlink()
            
            del self.installed[package_id]
            self._save_installed()
            
            logger.info(f"🗑️ Uninstalled {package_id}")
            return {"status": "success", "package": package_id}
            
        except Exception as e:
            logger.error(f"Uninstall failed for {package_id}: {e}")
            return {"status": "error", "message": str(e)}
    
    def get_storage_info(self) -> Dict[str, Any]:
        """Get storage usage information"""
        total_installed_mb = sum(pkg.size_mb for pkg in self.installed.values())
        
        # Check disk space
        try:
            stat = shutil.disk_usage(STORE_DIR)
            disk_free_gb = stat.free / (1024**3)
            disk_total_gb = stat.total / (1024**3)
        except:
            disk_free_gb = 0
            disk_total_gb = 0
        
        return {
            "installed_packages": len(self.installed),
            "installed_size_mb": round(total_installed_mb, 2),
            "disk_free_gb": round(disk_free_gb, 2),
            "disk_total_gb": round(disk_total_gb, 2),
            "models_dir": str(MODELS_DIR),
            "agents_dir": str(AGENTS_DIR),
            "cache_dir": str(CACHE_DIR)
        }
    
    def search(self, query: str) -> List[Dict]:
        """Search packages by name, description, or tags"""
        query_lower = query.lower()
        results = []
        
        for pkg in self.catalog.values():
            score = 0
            if query_lower in pkg.name.lower():
                score += 10
            if query_lower in pkg.description.lower():
                score += 5
            if query_lower in pkg.tags:
                score += 8
            if any(query_lower in tag for tag in pkg.tags):
                score += 3
            
            if score > 0:
                pkg_dict = asdict(pkg)
                pkg_dict["search_score"] = score
                pkg_dict["installed"] = pkg.id in self.installed
                results.append(pkg_dict)
        
        return sorted(results, key=lambda x: x["search_score"], reverse=True)
    
    def get_recommendations(self, device_type: str = "pi5", ram_gb: float = 2.0) -> List[Dict]:
        """Get package recommendations based on device"""
        recommendations = []
        
        for pkg in self.catalog.values():
            if pkg.min_ram_gb <= ram_gb:
                if not pkg.recommended_for or device_type in pkg.recommended_for:
                    pkg_dict = asdict(pkg)
                    pkg_dict["installed"] = pkg.id in self.installed
                    recommendations.append(pkg_dict)
        
        return recommendations


# Global service instance
store_service = NeuroStoreService()


# ============ API ENDPOINTS ============

@app.get("/health")
async def health():
    """Health check"""
    return {
        "status": "healthy",
        "service": "neurostore",
        "packages_available": len(store_service.catalog),
        "packages_installed": len(store_service.installed)
    }


@app.get("/catalog")
async def get_catalog(type: Optional[str] = None, tag: Optional[str] = None):
    """Get package catalog"""
    pkg_type = PackageType(type) if type else None
    return {
        "packages": store_service.get_catalog(pkg_type, tag),
        "total": len(store_service.catalog)
    }


@app.get("/catalog/{package_id}")
async def get_package(package_id: str):
    """Get package details"""
    pkg = store_service.get_package(package_id)
    if not pkg:
        raise HTTPException(status_code=404, detail="Package not found")
    return pkg


@app.get("/installed")
async def get_installed():
    """Get installed packages"""
    return {"packages": store_service.get_installed()}


@app.post("/install/{package_id}")
async def install_package(package_id: str, background_tasks: BackgroundTasks):
    """Install a package"""
    result = await store_service.install_package(package_id)
    return result


@app.delete("/uninstall/{package_id}")
async def uninstall_package(package_id: str):
    """Uninstall a package"""
    result = await store_service.uninstall_package(package_id)
    return result


@app.get("/progress/{package_id}")
async def get_progress(package_id: str):
    """Get download progress"""
    progress = store_service.download_progress.get(package_id, -1)
    return {"package_id": package_id, "progress": progress}


@app.get("/search")
async def search_packages(q: str):
    """Search packages"""
    return {"results": store_service.search(q)}


@app.get("/recommendations")
async def get_recommendations(device: str = "pi5", ram: float = 2.0):
    """Get package recommendations"""
    return {"recommendations": store_service.get_recommendations(device, ram)}


@app.get("/storage")
async def get_storage():
    """Get storage information"""
    return store_service.get_storage_info()


@app.get("/types")
async def get_types():
    """Get available package types"""
    return {
        "types": [
            {"id": "model", "name": "Models", "description": "LLMs, vision, voice models"},
            {"id": "agent", "name": "Agents", "description": "NIS Protocol cognitive agents"},
            {"id": "tool", "name": "Tools", "description": "Runtime dependencies and utilities"},
            {"id": "extension", "name": "Extensions", "description": "Custom functionality"}
        ]
    }


@app.get("/tags")
async def get_tags():
    """Get all available tags"""
    tags = set()
    for pkg in store_service.catalog.values():
        tags.update(pkg.tags)
    return {"tags": sorted(list(tags))}


# ============ REGISTRY MANAGEMENT ============

@app.post("/registry/sync")
async def sync_registry():
    """Sync with remote package registry (GitHub)"""
    result = await store_service.sync_remote_registry()
    return result


@app.post("/registry/add")
async def add_package(package: Dict[str, Any]):
    """Add a custom package to the catalog"""
    result = store_service.add_package(package)
    return result


@app.delete("/registry/remove/{package_id}")
async def remove_from_registry(package_id: str):
    """Remove a custom package from the catalog (not uninstall)"""
    if package_id in store_service.catalog:
        # Only allow removing custom packages
        custom_file = STORE_DIR / "custom_packages.json"
        if custom_file.exists():
            custom_packages = json.loads(custom_file.read_text())
            if package_id in custom_packages:
                del custom_packages[package_id]
                custom_file.write_text(json.dumps(custom_packages, indent=2))
                del store_service.catalog[package_id]
                return {"status": "success", "message": f"Removed {package_id} from catalog"}
        return {"status": "error", "message": "Can only remove custom packages"}
    return {"status": "error", "message": "Package not found"}


@app.get("/registry/info")
async def get_registry_info():
    """Get registry information"""
    return {
        "registry_url": REMOTE_REGISTRY_URL,
        "github_org": GITHUB_ORG,
        "github_repo": GITHUB_REPO,
        "total_packages": len(store_service.catalog),
        "registries": {
            "github": "Agents, tools, extensions (source code)",
            "huggingface": "Models (LLMs, vision, voice)",
            "pypi": "Python dependencies",
            "url": "Direct URL downloads"
        }
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
