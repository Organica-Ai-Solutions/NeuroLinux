#!/usr/bin/env python3
"""
NIS Car - Agent Manager
Unified control and monitoring for all NIS Car agents

Features:
- Start/stop individual agents
- Health monitoring
- Centralized logging
- REST API for control
"""

import asyncio
import json
import logging
import os
import signal
import subprocess
import sys
from datetime import datetime
from typing import Dict, Optional, List
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger("agent-manager")

# Agent definitions
AGENTS = {
    "telemetry": {
        "name": "Telemetry Server",
        "script": "telemetry_server.py",
        "port": 8002,
        "description": "WebSocket telemetry bridge",
    },
    "obd2": {
        "name": "OBD-II Agent",
        "script": "obd2_agent.py",
        "port": None,
        "description": "CAN bus vehicle data reader",
    },
    "gps": {
        "name": "GPS Agent",
        "script": "gps_agent.py",
        "port": None,
        "description": "Location tracking",
    },
    "camera": {
        "name": "Camera Agent",
        "script": "camera_agent.py",
        "port": None,
        "description": "Computer vision and dashcam",
    },
    "voice": {
        "name": "Voice Agent",
        "script": "voice_agent.py",
        "port": None,
        "description": "Voice command processing",
    },
    "logger": {
        "name": "Data Logger",
        "script": "data_logger.py",
        "port": None,
        "description": "Telemetry recording and alerts",
    },
}

app = FastAPI(
    title="NIS Car Agent Manager",
    description="Control and monitor NIS Car agents",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AgentManager:
    """Manages lifecycle of all NIS Car agents"""
    
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}
        self.start_times: Dict[str, datetime] = {}
        self.base_path = Path(__file__).parent
        self.redis_client = None
        
    async def connect_redis(self):
        """Connect to Redis for inter-agent communication"""
        try:
            import redis.asyncio as redis
            self.redis_client = redis.Redis(
                host=os.getenv('REDIS_HOST', 'localhost'),
                port=int(os.getenv('REDIS_PORT', 6379)),
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis")
        except Exception as e:
            logger.warning(f"Redis not available: {e}")
    
    def start_agent(self, agent_id: str) -> bool:
        """Start an agent process"""
        if agent_id not in AGENTS:
            raise ValueError(f"Unknown agent: {agent_id}")
        
        if agent_id in self.processes and self.processes[agent_id].poll() is None:
            logger.warning(f"Agent {agent_id} already running")
            return False
        
        agent = AGENTS[agent_id]
        script_path = self.base_path / agent["script"]
        
        if not script_path.exists():
            raise FileNotFoundError(f"Script not found: {script_path}")
        
        try:
            env = os.environ.copy()
            env["PYTHONUNBUFFERED"] = "1"
            
            process = subprocess.Popen(
                [sys.executable, str(script_path)],
                cwd=str(self.base_path),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            
            self.processes[agent_id] = process
            self.start_times[agent_id] = datetime.utcnow()
            logger.info(f"Started {agent['name']} (PID: {process.pid})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start {agent_id}: {e}")
            raise
    
    def stop_agent(self, agent_id: str) -> bool:
        """Stop an agent process"""
        if agent_id not in self.processes:
            return False
        
        process = self.processes[agent_id]
        if process.poll() is not None:
            del self.processes[agent_id]
            return False
        
        try:
            process.terminate()
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        
        del self.processes[agent_id]
        if agent_id in self.start_times:
            del self.start_times[agent_id]
        
        logger.info(f"Stopped {AGENTS[agent_id]['name']}")
        return True
    
    def get_agent_status(self, agent_id: str) -> Dict:
        """Get status of an agent"""
        if agent_id not in AGENTS:
            raise ValueError(f"Unknown agent: {agent_id}")
        
        agent = AGENTS[agent_id]
        running = False
        pid = None
        uptime = None
        
        if agent_id in self.processes:
            process = self.processes[agent_id]
            if process.poll() is None:
                running = True
                pid = process.pid
                if agent_id in self.start_times:
                    uptime = (datetime.utcnow() - self.start_times[agent_id]).total_seconds()
        
        return {
            "id": agent_id,
            "name": agent["name"],
            "description": agent["description"],
            "script": agent["script"],
            "port": agent["port"],
            "running": running,
            "pid": pid,
            "uptime_seconds": uptime,
        }
    
    def get_all_status(self) -> List[Dict]:
        """Get status of all agents"""
        return [self.get_agent_status(agent_id) for agent_id in AGENTS]
    
    def start_all(self) -> Dict[str, bool]:
        """Start all agents"""
        results = {}
        for agent_id in AGENTS:
            try:
                results[agent_id] = self.start_agent(agent_id)
            except Exception as e:
                logger.error(f"Failed to start {agent_id}: {e}")
                results[agent_id] = False
        return results
    
    def stop_all(self) -> Dict[str, bool]:
        """Stop all agents"""
        results = {}
        for agent_id in list(self.processes.keys()):
            results[agent_id] = self.stop_agent(agent_id)
        return results
    
    def cleanup(self):
        """Clean up all processes on shutdown"""
        logger.info("Shutting down all agents...")
        self.stop_all()


# Global manager instance
manager = AgentManager()


@app.on_event("startup")
async def startup():
    await manager.connect_redis()
    logger.info("Agent Manager started")


@app.on_event("shutdown")
async def shutdown():
    manager.cleanup()


@app.get("/health")
async def health():
    """Health check"""
    return {"status": "healthy", "service": "agent-manager"}


@app.get("/agents")
async def list_agents():
    """List all agents and their status"""
    return {"agents": manager.get_all_status()}


@app.get("/agents/{agent_id}")
async def get_agent(agent_id: str):
    """Get status of a specific agent"""
    try:
        return manager.get_agent_status(agent_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/agents/{agent_id}/start")
async def start_agent(agent_id: str):
    """Start an agent"""
    try:
        success = manager.start_agent(agent_id)
        return {"success": success, "agent": manager.get_agent_status(agent_id)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/agents/{agent_id}/stop")
async def stop_agent(agent_id: str):
    """Stop an agent"""
    try:
        success = manager.stop_agent(agent_id)
        return {"success": success, "agent": manager.get_agent_status(agent_id)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@app.post("/agents/start-all")
async def start_all_agents():
    """Start all agents"""
    results = manager.start_all()
    return {"results": results, "agents": manager.get_all_status()}


@app.post("/agents/stop-all")
async def stop_all_agents():
    """Stop all agents"""
    results = manager.stop_all()
    return {"results": results, "agents": manager.get_all_status()}


@app.get("/metrics")
async def get_metrics():
    """Get system metrics"""
    try:
        import psutil
        
        cpu_percent = psutil.cpu_percent(interval=0.1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        # Get agent process metrics
        agent_metrics = {}
        for agent_id, process in manager.processes.items():
            if process.poll() is None:
                try:
                    p = psutil.Process(process.pid)
                    agent_metrics[agent_id] = {
                        "cpu_percent": p.cpu_percent(),
                        "memory_mb": p.memory_info().rss / 1024 / 1024,
                    }
                except:
                    pass
        
        return {
            "system": {
                "cpu_percent": cpu_percent,
                "memory_percent": memory.percent,
                "memory_available_mb": memory.available / 1024 / 1024,
                "disk_percent": disk.percent,
                "disk_free_gb": disk.free / 1024 / 1024 / 1024,
            },
            "agents": agent_metrics,
            "timestamp": datetime.utcnow().isoformat(),
        }
    except ImportError:
        return {"error": "psutil not installed"}


def main():
    port = int(os.getenv('MANAGER_PORT', 8003))
    
    # Handle shutdown signals
    def signal_handler(sig, frame):
        manager.cleanup()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info(f"Starting Agent Manager on port {port}")
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="info")


if __name__ == "__main__":
    main()
