"""
OpenClaw Bridge Service for NeuroLinux

Calls NIS Protocol's OpenClaw bridge (/openclaw/invoke) when NeuroLinux
needs to delegate to OpenClaw or when OpenClaw routes to NIS Protocol.
Useful for Cosmos Cookoff, chat, and skill discovery from edge devices.
"""

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger("openclaw-bridge")

# Optional httpx for async; fallback to requests/sync
try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    HAS_HTTPX = False

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def get_nis_url() -> str:
    """Resolve NIS Protocol base URL."""
    import os
    return os.environ.get("NIS_PROTOCOL_URL", "http://localhost:8000")


def invoke_nis_tool(tool: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Invoke NIS Protocol via OpenClaw bridge.
    Sync fallback when httpx not available.
    """
    url = f"{get_nis_url().rstrip('/')}/openclaw/invoke"
    payload = {"tool": tool, "args": args or {}}
    if HAS_HTTPX:
        with httpx.Client(timeout=30.0) as client:
            r = client.post(url, json=payload)
            r.raise_for_status()
            return r.json()
    if HAS_REQUESTS:
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Need httpx or requests for OpenClaw bridge")


async def invoke_nis_tool_async(tool: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Async invoke NIS Protocol via OpenClaw bridge."""
    if not HAS_HTTPX:
        # Fallback to sync in thread
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, invoke_nis_tool, tool, args
        )
    url = f"{get_nis_url().rstrip('/')}/openclaw/invoke"
    payload = {"tool": tool, "args": args or {}}
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.post(url, json=payload)
        r.raise_for_status()
        return r.json()


def list_nis_tools() -> Dict[str, Any]:
    """Fetch NIS Protocol tools available for OpenClaw."""
    url = f"{get_nis_url().rstrip('/')}/openclaw/tools"
    if HAS_HTTPX:
        with httpx.Client(timeout=10.0) as client:
            r = client.get(url)
            r.raise_for_status()
            return r.json()
    if HAS_REQUESTS:
        r = requests.get(url, timeout=10)
        r.raise_for_status()
        return r.json()
    raise RuntimeError("Need httpx or requests for OpenClaw bridge")
