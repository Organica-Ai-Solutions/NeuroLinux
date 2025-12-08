#!/usr/bin/env python3
"""
NeuroLinux Core API Gateway
Routes requests to appropriate agents.
"""

import os
import logging
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx

logger = logging.getLogger(__name__)

app = FastAPI(
    title="NeuroLinux Core",
    version="0.5.0",
    description="Edge AI Runtime - API Gateway"
)

# CORS for dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Agent endpoints (configurable via env)
AGENTS = {
    "vision": os.environ.get("VISION_AGENT_URL", "http://localhost:8001"),
    "voice": os.environ.get("VOICE_AGENT_URL", "http://localhost:8002"),
    "reasoning": os.environ.get("REASONING_AGENT_URL", "http://localhost:8003"),
}

@app.get("/")
async def root():
    """API root."""
    return {
        "name": "NeuroLinux Core",
        "version": "0.5.0",
        "agents": list(AGENTS.keys())
    }

@app.get("/health")
async def health():
    """Health check."""
    return {"status": "healthy", "service": "core"}

@app.get("/status")
async def status():
    """System status with agent health."""
    agent_status = {}
    
    async with httpx.AsyncClient(timeout=5.0) as client:
        for name, url in AGENTS.items():
            try:
                resp = await client.get(f"{url}/health")
                agent_status[name] = {
                    "status": "healthy" if resp.status_code == 200 else "unhealthy",
                    "url": url
                }
            except Exception as e:
                agent_status[name] = {
                    "status": "unavailable",
                    "url": url,
                    "error": str(e)
                }
    
    return {
        "core": "healthy",
        "version": "0.5.0",
        "agents": agent_status
    }

@app.api_route("/agent/{agent_name}/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy_to_agent(agent_name: str, path: str):
    """Proxy requests to specific agents."""
    if agent_name not in AGENTS:
        raise HTTPException(status_code=404, detail=f"Agent '{agent_name}' not found")
    
    # This is a simple proxy - in production, use proper request forwarding
    return {
        "message": f"Proxy to {agent_name}/{path}",
        "agent_url": AGENTS[agent_name]
    }

def main():
    """Run the core gateway."""
    import uvicorn
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
