#!/usr/bin/env python3
"""
NeuroKernel Base Agent - Foundation for all cognitive agents

This base class provides:
- ZeroMQ communication with NeuroKernel
- HTTP communication with NIS Protocol (AI/ML)
- HTTP communication with neurolinux-core (Hardware)
- Lifecycle management (start, stop, health checks)
- Event publishing/subscribing
"""

import asyncio
import json
import logging
import os
import signal
import sys
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
from datetime import datetime

import aiohttp
import zmq
import zmq.asyncio

try:
    sys.path.insert(0, '/opt/neurolinux')
    from llm_client import get_llm_client, LLMClient
    LLM_CLIENT_AVAILABLE = True
except ImportError:
    LLM_CLIENT_AVAILABLE = False

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)s | %(name)s | %(message)s'
)


class BaseAgent(ABC):
    """Base class for all NeuroKernel cognitive agents"""
    
    # Service endpoints
    # NIS Protocol: port 8000 | NeuroLinux Agent (hardware/arm API): port 8085
    # NeuroKernel itself exposes monitoring on port 8080 (see neurokernel.toml)
    NIS_PROTOCOL_URL = os.environ.get('NIS_PROTOCOL_URL', 'http://localhost:8000')
    HARDWARE_API_URL = os.environ.get('HARDWARE_API_URL', 'http://localhost:8085')
    NEUROKERNEL_PUB  = os.environ.get('NEUROKERNEL_PUB', 'tcp://localhost:5559')
    NEUROKERNEL_SUB  = os.environ.get('NEUROKERNEL_SUB', 'tcp://localhost:5560')
    
    def __init__(self, agent_name: str, agent_type: str):
        self.agent_name = agent_name
        self.agent_type = agent_type
        self.logger = logging.getLogger(f"NeuroLinux.{agent_name}")
        
        # State
        self.running = False
        self.start_time = None
        self.metrics = {
            'requests_processed': 0,
            'errors': 0,
            'last_activity': None
        }
        
        # ZeroMQ context
        self.zmq_context = zmq.asyncio.Context()
        self.pub_socket = None
        self.sub_socket = None
        
        # HTTP session
        self.http_session: Optional[aiohttp.ClientSession] = None
        
        # Subscribed topics
        self.subscribed_topics: List[str] = ['system.shutdown', 'system.health_check']
        
    async def setup_zmq(self):
        """Initialize ZeroMQ sockets for NeuroKernel communication"""
        try:
            # Publisher socket - send events to NeuroKernel
            self.pub_socket = self.zmq_context.socket(zmq.PUB)
            self.pub_socket.connect(self.NEUROKERNEL_PUB)
            
            # Subscriber socket - receive events from NeuroKernel
            self.sub_socket = self.zmq_context.socket(zmq.SUB)
            self.sub_socket.connect(self.NEUROKERNEL_SUB)
            
            # Subscribe to topics
            for topic in self.subscribed_topics:
                self.sub_socket.setsockopt_string(zmq.SUBSCRIBE, topic)
            
            self.logger.info(f"ZeroMQ connected: PUB={self.NEUROKERNEL_PUB}, SUB={self.NEUROKERNEL_SUB}")
            return True
        except Exception as e:
            self.logger.warning(f"ZeroMQ setup failed (will continue without): {e}")
            return False
    
    async def setup_http(self):
        """Initialize HTTP session for API calls"""
        self.http_session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=30)
        )
        self.logger.info("HTTP session initialized")
    
    async def cleanup(self):
        """Cleanup resources"""
        if self.http_session:
            await self.http_session.close()
        if self.pub_socket:
            self.pub_socket.close()
        if self.sub_socket:
            self.sub_socket.close()
        self.zmq_context.term()
    
    def _get_llm_client(self) -> Optional[Any]:
        """Get the local LLM client as fallback when NIS is unavailable."""
        if not LLM_CLIENT_AVAILABLE:
            return None
        try:
            return get_llm_client()
        except Exception:
            return None

    # ==================== NIS Protocol (AI/ML) API ====================

    async def nis_chat(self, message: str, context: str = "") -> Dict[str, Any]:
        """Send a chat message to NIS Protocol AI, falling back to local LLM."""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/chat/simple",
                json={"message": message, "context": context},
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception:
            pass

        # Fallback: use local LLM client
        llm = self._get_llm_client()
        if llm:
            try:
                prompt = f"{context}\n\n{message}" if context else message
                response = await llm.generate(
                    prompt=prompt,
                    system_prompt="You are a helpful AI assistant embedded in a robotics system."
                )
                return {"response": response.text, "provider": response.provider, "fallback": True}
            except Exception as e:
                self.metrics['errors'] += 1
                return {"error": str(e), "fallback": True}

        return {"error": "NIS Protocol unavailable and no local LLM configured"}
    
    async def nis_consciousness_status(self) -> Dict[str, Any]:
        """Get consciousness system status from NIS Protocol"""
        try:
            async with self.http_session.get(
                f"{self.NIS_PROTOCOL_URL}/v4/consciousness/status"
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                return {"status": "unavailable"}
        except Exception as e:
            return {"error": str(e)}
    
    async def nis_reasoning(self, query: str, context: Dict = None) -> Dict[str, Any]:
        """Request reasoning from NIS Protocol, falling back to local LLM."""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/reasoning/analyze",
                json={"query": query, "context": context or {}},
                timeout=aiohttp.ClientTimeout(total=5)
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
        except Exception:
            pass

        # Fallback: use local LLM
        llm = self._get_llm_client()
        if llm:
            try:
                ctx_str = json.dumps(context or {})
                response = await llm.generate(
                    prompt=f"Query: {query}\nContext: {ctx_str}",
                    system_prompt=(
                        "You are a logical reasoning system. Analyze the query and context, "
                        "then provide a structured answer with: reasoning steps, conclusion, "
                        "and confidence score (0-1). Be concise and factual."
                    )
                )
                return {
                    "result": response.text,
                    "provider": response.provider,
                    "model": response.model,
                    "fallback": True
                }
            except Exception as e:
                self.metrics['errors'] += 1
                return {"error": str(e), "fallback": True}

        return {"error": "Reasoning unavailable — NIS Protocol down, no local LLM"}
    
    async def llm_stream(
        self,
        prompt: str,
        system_prompt: str = "",
        provider: Optional[str] = None
    ):
        """Stream text from local LLM or NIS Protocol. Yields text chunks."""
        # Try NIS Protocol streaming first
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/chat/stream",
                json={"message": prompt, "context": system_prompt},
                timeout=aiohttp.ClientTimeout(total=2)
            ) as resp:
                if resp.status == 200:
                    async for line in resp.content:
                        chunk = line.decode('utf-8').strip()
                        if chunk:
                            yield chunk
                    return
        except Exception:
            pass

        # Fallback: local LLM streaming
        llm = self._get_llm_client()
        if llm:
            try:
                async for chunk in llm.stream(
                    prompt=prompt,
                    system_prompt=system_prompt or None,
                    provider=provider
                ):
                    yield chunk
            except Exception as e:
                yield f"[LLM Error: {e}]"
        else:
            yield "[No AI backend available]"

    async def nis_memory_store(self, key: str, value: Any, memory_type: str = "short_term") -> bool:
        """Store data in NIS Protocol memory"""
        try:
            async with self.http_session.post(
                f"{self.NIS_PROTOCOL_URL}/memory/store",
                json={"key": key, "value": value, "type": memory_type}
            ) as resp:
                return resp.status == 200
        except Exception as e:
            self.logger.error(f"Memory store failed: {e}")
            return False
    
    async def nis_memory_retrieve(self, key: str) -> Optional[Any]:
        """Retrieve data from NIS Protocol memory"""
        try:
            async with self.http_session.get(
                f"{self.NIS_PROTOCOL_URL}/memory/retrieve/{key}"
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get('value')
                return None
        except Exception as e:
            return None
    
    # ==================== Hardware API (neurolinux-agent on port 8085) ====================

    async def hardware_can_status(self) -> Dict[str, Any]:
        """Get system info (includes CAN info if present) from neurolinux-agent."""
        try:
            async with self.http_session.get(
                f"{self.HARDWARE_API_URL}/system"
            ) as resp:
                if resp.status == 200:
                    d = await resp.json()
                    return d.get("can", {"connected": False, "detected": d.get("can_detected", False)})
                return {"connected": False, "error": f"Status {resp.status}"}
        except Exception as e:
            return {"connected": False, "error": str(e)}

    async def hardware_can_send(self, msg_id: int, data: str) -> bool:
        """CAN send not exposed via agent API — stub returns False."""
        self.logger.warning("hardware_can_send: no CAN-send endpoint on neurolinux-agent")
        return False

    async def hardware_camera_status(self) -> Dict[str, Any]:
        """Get camera status from neurolinux-agent."""
        try:
            async with self.http_session.get(
                f"{self.HARDWARE_API_URL}/camera/status"
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                return {"available": False}
        except Exception as e:
            return {"available": False, "error": str(e)}

    async def hardware_system_metrics(self) -> Dict[str, Any]:
        """Get system metrics from neurolinux-agent /system endpoint."""
        try:
            async with self.http_session.get(
                f"{self.HARDWARE_API_URL}/system"
            ) as resp:
                if resp.status == 200:
                    return await resp.json()
                return {}
        except Exception as e:
            return {"error": str(e)}
    
    # ==================== ZeroMQ Events ====================
    
    async def publish_event(self, topic: str, data: Dict[str, Any]):
        """Publish event to NeuroKernel via ZeroMQ"""
        if self.pub_socket:
            try:
                message = json.dumps({
                    "topic": topic,
                    "agent": self.agent_name,
                    "timestamp": datetime.now().isoformat(),
                    "data": data
                })
                await self.pub_socket.send_string(f"{topic} {message}")
            except Exception as e:
                self.logger.error(f"Failed to publish event: {e}")
    
    async def listen_events(self):
        """Listen for events from NeuroKernel"""
        if not self.sub_socket:
            return
            
        while self.running:
            try:
                message = await asyncio.wait_for(
                    self.sub_socket.recv_string(),
                    timeout=1.0
                )
                parts = message.split(' ', 1)
                if len(parts) == 2:
                    topic, payload = parts
                    data = json.loads(payload)
                    await self.handle_event(topic, data)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                self.logger.error(f"Event listener error: {e}")
    
    async def handle_event(self, topic: str, data: Dict[str, Any]):
        """Handle incoming event from NeuroKernel"""
        if topic == "system.shutdown":
            self.logger.info("Received shutdown signal")
            self.running = False
        elif topic == "system.health_check":
            await self.publish_event(f"{self.agent_name}.health", {
                "status": "healthy",
                "uptime": time.time() - self.start_time if self.start_time else 0,
                "metrics": self.metrics
            })
        else:
            # Let subclass handle other events
            await self.on_event(topic, data)
    
    # ==================== Lifecycle ====================
    
    async def start(self):
        """Start the agent"""
        self.logger.info(f"Starting {self.agent_name} agent...")
        self.running = True
        self.start_time = time.time()
        
        # Setup connections
        await self.setup_http()
        await self.setup_zmq()
        
        # Initialize agent-specific setup
        await self.on_start()

        # Log LLM fallback availability
        llm = self._get_llm_client()
        if llm:
            available = llm.get_available_providers()
            self.logger.info(f"Local LLM fallback available: {available}")
        else:
            self.logger.info("No local LLM fallback (NIS Protocol only)")

        # Announce startup
        await self.publish_event(f"{self.agent_name}.started", {
            "type": self.agent_type,
            "pid": os.getpid()
        })
        
        self.logger.info(f"{self.agent_name} agent started (PID: {os.getpid()})")
        
        # Start event listener
        event_task = asyncio.create_task(self.listen_events())
        
        # Run main loop
        try:
            await self.run()
        finally:
            event_task.cancel()
            await self.stop()
    
    async def stop(self):
        """Stop the agent"""
        self.logger.info(f"Stopping {self.agent_name} agent...")
        self.running = False
        
        # Agent-specific cleanup
        await self.on_stop()
        
        # Announce shutdown
        await self.publish_event(f"{self.agent_name}.stopped", {
            "uptime": time.time() - self.start_time if self.start_time else 0,
            "metrics": self.metrics
        })
        
        # Cleanup resources
        await self.cleanup()
        self.logger.info(f"{self.agent_name} agent stopped")
    
    # ==================== Abstract Methods ====================
    
    @abstractmethod
    async def on_start(self):
        """Called when agent starts - implement initialization"""
        pass
    
    @abstractmethod
    async def on_stop(self):
        """Called when agent stops - implement cleanup"""
        pass
    
    @abstractmethod
    async def run(self):
        """Main agent loop - implement agent logic"""
        pass
    
    async def on_event(self, topic: str, data: Dict[str, Any]):
        """Handle custom events - override in subclass"""
        pass


def run_agent(agent_class):
    """Helper to run an agent with proper signal handling"""
    agent = None
    
    def signal_handler(sig, frame):
        if agent:
            agent.running = False
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    agent = agent_class()
    asyncio.run(agent.start())
