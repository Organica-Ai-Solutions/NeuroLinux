#!/usr/bin/env python3
"""
🌐 NeuroLinux Offline Manager
Automatic internet detection and BitNet fallback

This service:
1. Monitors internet connectivity in real-time
2. Automatically switches to BitNet when offline
3. Collects training data when online
4. Manages offline readiness score
5. Seamless transition between online/offline modes

Copyright 2026 Organica AI Solutions
"""

import os
import asyncio
import logging
import time
import socket
import json
from datetime import datetime
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("offline_manager")


class ConnectivityStatus(Enum):
    """Network connectivity status"""
    ONLINE = "online"
    OFFLINE = "offline"
    LIMITED = "limited"  # DNS works but APIs don't
    CHECKING = "checking"


@dataclass
class OfflineConfig:
    """Configuration for offline manager"""
    # Connectivity check settings
    check_interval_seconds: float = 30.0
    check_timeout_seconds: float = 5.0
    
    # Hosts to check (in order)
    check_hosts: List[str] = field(default_factory=lambda: [
        ("8.8.8.8", 53),      # Google DNS
        ("1.1.1.1", 53),      # Cloudflare DNS
        ("208.67.222.222", 53)  # OpenDNS
    ])
    
    # API endpoints to verify (for LIMITED detection)
    api_endpoints: List[str] = field(default_factory=lambda: [
        "https://api.openai.com/v1/models",
        "https://api.anthropic.com/v1/messages"
    ])
    
    # BitNet settings
    bitnet_port: int = 8091
    bitnet_model_path: str = "/opt/neurolinux/models/bitnet"
    
    # Training data collection
    collect_training_data: bool = True
    training_data_path: str = "/opt/neurolinux/training_data"
    min_quality_score: float = 0.7
    
    # Offline readiness thresholds
    min_training_examples: int = 100
    target_training_examples: int = 500


class OfflineManager:
    """
    Manages offline/online transitions and BitNet fallback
    
    Features:
    - Real-time connectivity monitoring
    - Automatic BitNet activation when offline
    - Training data collection when online
    - Seamless provider switching
    """
    
    def __init__(self, config: Optional[OfflineConfig] = None):
        self.config = config or OfflineConfig()
        
        # State
        self.status = ConnectivityStatus.CHECKING
        self.last_check = 0.0
        self.last_online = time.time()
        self.offline_since: Optional[float] = None
        
        # Statistics
        self.stats = {
            "checks_performed": 0,
            "offline_events": 0,
            "total_offline_seconds": 0,
            "bitnet_queries": 0,
            "cloud_queries": 0,
            "training_examples_collected": 0
        }
        
        # Training data buffer
        self.training_buffer: List[Dict] = []
        
        # Callbacks
        self._on_status_change: Optional[Callable] = None
        self._on_offline: Optional[Callable] = None
        self._on_online: Optional[Callable] = None
        
        # Background task
        self._monitoring_task: Optional[asyncio.Task] = None
        self._running = False
        
        # Ensure training data directory exists
        Path(self.config.training_data_path).mkdir(parents=True, exist_ok=True)
        
        logger.info("🌐 Offline Manager initialized")
    
    def _check_socket(self, host: str, port: int, timeout: float = 3.0) -> bool:
        """Check if we can connect to a host"""
        try:
            socket.setdefaulttimeout(timeout)
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host, port))
            s.close()
            return True
        except (socket.timeout, socket.error, OSError):
            return False
    
    async def check_connectivity(self) -> ConnectivityStatus:
        """Check current internet connectivity"""
        self.stats["checks_performed"] += 1
        old_status = self.status
        
        # Check DNS connectivity
        dns_ok = False
        for host, port in self.config.check_hosts:
            if self._check_socket(host, port, self.config.check_timeout_seconds):
                dns_ok = True
                break
        
        if not dns_ok:
            self.status = ConnectivityStatus.OFFLINE
        else:
            # DNS works - check if we have full connectivity
            # For now, assume online if DNS works
            # Could add API endpoint checks for LIMITED detection
            self.status = ConnectivityStatus.ONLINE
        
        self.last_check = time.time()
        
        # Handle status changes
        if old_status != self.status:
            await self._handle_status_change(old_status, self.status)
        
        return self.status
    
    async def _handle_status_change(self, old: ConnectivityStatus, new: ConnectivityStatus):
        """Handle connectivity status change"""
        logger.info(f"🔄 Connectivity changed: {old.value} → {new.value}")
        
        if new == ConnectivityStatus.OFFLINE:
            self.stats["offline_events"] += 1
            self.offline_since = time.time()
            
            # Activate BitNet
            await self._activate_bitnet()
            
            if self._on_offline:
                await self._on_offline()
                
        elif new == ConnectivityStatus.ONLINE and old == ConnectivityStatus.OFFLINE:
            if self.offline_since:
                offline_duration = time.time() - self.offline_since
                self.stats["total_offline_seconds"] += offline_duration
                logger.info(f"📶 Back online after {offline_duration:.1f}s offline")
            
            self.last_online = time.time()
            self.offline_since = None
            
            # Sync training data
            await self._sync_training_data()
            
            if self._on_online:
                await self._on_online()
        
        if self._on_status_change:
            await self._on_status_change(old, new)
    
    async def _activate_bitnet(self):
        """Activate BitNet for offline operation"""
        logger.info("🧠 Activating BitNet for offline operation...")
        
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                # Enable offline mode in BitNet service
                response = await client.post(
                    f"http://localhost:{self.config.bitnet_port}/offline/enable",
                    timeout=5.0
                )
                if response.status_code == 200:
                    logger.info("✅ BitNet offline mode enabled")
                else:
                    logger.warning(f"BitNet enable failed: {response.status_code}")
        except Exception as e:
            logger.error(f"Failed to activate BitNet: {e}")
    
    async def _sync_training_data(self):
        """Sync collected training data when back online"""
        if not self.training_buffer:
            return
        
        logger.info(f"📤 Syncing {len(self.training_buffer)} training examples...")
        
        # Save to local file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = Path(self.config.training_data_path) / f"training_{timestamp}.jsonl"
        
        with open(filepath, "w") as f:
            for example in self.training_buffer:
                f.write(json.dumps(example) + "\n")
        
        logger.info(f"✅ Saved training data to {filepath}")
        self.training_buffer.clear()
    
    async def collect_training_example(
        self,
        prompt: str,
        response: str,
        provider: str,
        quality_score: float = 0.8,
        metadata: Optional[Dict] = None
    ):
        """
        Collect a training example for BitNet
        
        Called when a cloud API returns a good response.
        This data is used to fine-tune BitNet for offline use.
        """
        if not self.config.collect_training_data:
            return
        
        if quality_score < self.config.min_quality_score:
            return
        
        example = {
            "prompt": prompt,
            "response": response,
            "provider": provider,
            "quality_score": quality_score,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        }
        
        self.training_buffer.append(example)
        self.stats["training_examples_collected"] += 1
        
        # Also send to BitNet service for immediate learning
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                await client.post(
                    f"http://localhost:{self.config.bitnet_port}/training/add_example",
                    json={
                        "prompt": prompt,
                        "response": response,
                        "quality_score": quality_score
                    },
                    timeout=5.0
                )
        except Exception:
            pass  # Non-critical
    
    async def query(
        self,
        prompt: str,
        max_tokens: int = 256,
        temperature: float = 0.7,
        prefer_local: bool = False
    ) -> Dict[str, Any]:
        """
        Intelligent query routing based on connectivity
        
        Args:
            prompt: The query prompt
            max_tokens: Maximum response tokens
            temperature: Sampling temperature
            prefer_local: If True, use BitNet even when online
            
        Returns:
            Response dict with text, provider, and metadata
        """
        # Check connectivity if stale
        if time.time() - self.last_check > self.config.check_interval_seconds:
            await self.check_connectivity()
        
        # Route based on status and preference
        if self.status == ConnectivityStatus.OFFLINE or prefer_local:
            return await self._query_bitnet(prompt, max_tokens, temperature)
        else:
            # Try cloud first, fall back to local
            try:
                return await self._query_cloud(prompt, max_tokens, temperature)
            except Exception as e:
                logger.warning(f"Cloud query failed: {e}, falling back to BitNet")
                # Mark as potentially offline
                await self.check_connectivity()
                return await self._query_bitnet(prompt, max_tokens, temperature)
    
    async def _query_bitnet(
        self,
        prompt: str,
        max_tokens: int,
        temperature: float
    ) -> Dict[str, Any]:
        """Query local BitNet model"""
        self.stats["bitnet_queries"] += 1
        
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"http://localhost:{self.config.bitnet_port}/generate",
                    json={
                        "prompt": prompt,
                        "max_tokens": max_tokens,
                        "temperature": temperature
                    },
                    timeout=60.0
                )
                data = response.json()
                
                return {
                    "text": data.get("response", ""),
                    "provider": "bitnet",
                    "model": data.get("model", "bitnet-local"),
                    "offline": True,
                    "tokens_used": 0
                }
        except Exception as e:
            logger.error(f"BitNet query failed: {e}")
            return {
                "text": f"[Offline AI unavailable: {e}]",
                "provider": "error",
                "model": None,
                "offline": True,
                "error": str(e)
            }
    
    async def _query_cloud(
        self,
        prompt: str,
        max_tokens: int,
        temperature: float
    ) -> Dict[str, Any]:
        """Query cloud LLM (via LLM client)"""
        self.stats["cloud_queries"] += 1
        
        try:
            # Import LLM client
            from llm_client import get_llm_client
            client = get_llm_client()
            
            response = await client.generate(
                prompt=prompt,
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            # Collect training example
            if response.text and response.finish_reason != "error":
                await self.collect_training_example(
                    prompt=prompt,
                    response=response.text,
                    provider=response.provider,
                    quality_score=0.8
                )
            
            return {
                "text": response.text,
                "provider": response.provider,
                "model": response.model,
                "offline": False,
                "tokens_used": response.tokens_used
            }
        except Exception as e:
            raise  # Re-raise for fallback handling
    
    async def start_monitoring(self):
        """Start background connectivity monitoring"""
        if self._running:
            return
        
        self._running = True
        self._monitoring_task = asyncio.create_task(self._monitoring_loop())
        logger.info("🔄 Started connectivity monitoring")
    
    async def stop_monitoring(self):
        """Stop background monitoring"""
        self._running = False
        if self._monitoring_task:
            self._monitoring_task.cancel()
            try:
                await self._monitoring_task
            except asyncio.CancelledError:
                pass
        logger.info("⏹️ Stopped connectivity monitoring")
    
    async def _monitoring_loop(self):
        """Background monitoring loop"""
        while self._running:
            try:
                await self.check_connectivity()
            except Exception as e:
                logger.error(f"Monitoring error: {e}")
            
            await asyncio.sleep(self.config.check_interval_seconds)
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status"""
        return {
            "connectivity": self.status.value,
            "last_check": self.last_check,
            "last_online": self.last_online,
            "offline_since": self.offline_since,
            "stats": self.stats,
            "offline_readiness": self._calculate_readiness(),
            "training_buffer_size": len(self.training_buffer)
        }
    
    def _calculate_readiness(self) -> float:
        """Calculate offline readiness score (0-1)"""
        collected = self.stats["training_examples_collected"]
        target = self.config.target_training_examples
        return min(1.0, collected / target)
    
    def on_status_change(self, callback: Callable):
        """Register callback for status changes"""
        self._on_status_change = callback
    
    def on_offline(self, callback: Callable):
        """Register callback for going offline"""
        self._on_offline = callback
    
    def on_online(self, callback: Callable):
        """Register callback for coming back online"""
        self._on_online = callback


# FastAPI integration
def create_offline_routes(app, manager: OfflineManager):
    """Add offline manager routes to FastAPI app"""
    from fastapi import APIRouter
    
    router = APIRouter(prefix="/v4/offline", tags=["Offline Manager"])
    
    @router.get("/status")
    async def get_status():
        return manager.get_status()
    
    @router.post("/check")
    async def check_now():
        status = await manager.check_connectivity()
        return {"connectivity": status.value}
    
    @router.post("/query")
    async def query(prompt: str, max_tokens: int = 256, prefer_local: bool = False):
        return await manager.query(prompt, max_tokens, prefer_local=prefer_local)
    
    @router.post("/collect")
    async def collect_example(prompt: str, response: str, quality: float = 0.8):
        await manager.collect_training_example(prompt, response, "manual", quality)
        return {"success": True}
    
    app.include_router(router)


# Singleton
_manager: Optional[OfflineManager] = None

def get_offline_manager() -> OfflineManager:
    """Get singleton offline manager"""
    global _manager
    if _manager is None:
        _manager = OfflineManager()
    return _manager


# Standalone service
if __name__ == "__main__":
    from fastapi import FastAPI
    import uvicorn
    
    app = FastAPI(title="NeuroLinux Offline Manager")
    manager = OfflineManager()
    create_offline_routes(app, manager)
    
    @app.on_event("startup")
    async def startup():
        await manager.start_monitoring()
    
    @app.on_event("shutdown")
    async def shutdown():
        await manager.stop_monitoring()
    
    uvicorn.run(app, host="0.0.0.0", port=8092)
