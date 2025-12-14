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

Features:
- Package registry with versioning
- Download with progress tracking
- Dependency resolution
- Storage management
- Offline package cache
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
    checksum: Optional[str] = None
    dependencies: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    min_ram_gb: float = 1.0
    recommended_for: List[str] = field(default_factory=list)  # e.g., ["pi5", "jetson"]
    license: str = "MIT"
    author: str = "NeuroLinux"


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
            
            # Handle different download types
            if pkg.download_url.startswith("pip:"):
                # Install via pip
                pip_package = pkg.download_url.replace("pip:", "")
                result = await self._install_pip_package(pip_package)
                install_path = Path(f"/usr/local/lib/python3/dist-packages/{pip_package}")
                
            elif pkg.download_url.startswith("huggingface:"):
                # Download from HuggingFace
                hf_repo = pkg.download_url.replace("huggingface:", "")
                result = await self._download_huggingface(hf_repo, install_path)
                
            elif pkg.download_url.startswith("nis-protocol:"):
                # Copy from NIS Protocol
                src_path = pkg.download_url.replace("nis-protocol:", "")
                result = await self._copy_nis_protocol(src_path, install_path)
                
            else:
                # Direct URL download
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
    
    async def _download_huggingface(self, repo: str, dest: Path) -> Dict:
        """Download from HuggingFace"""
        try:
            # Use ultralytics YOLO for HF models (handles WALDO)
            from ultralytics import YOLO
            model = YOLO(repo)
            # Model is cached by ultralytics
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


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
