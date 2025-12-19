#!/usr/bin/env python3
"""
NeuroLinux NIS Protocol Integration
Connects to full NIS Protocol (port 8000) for advanced AI capabilities
"""

import asyncio
import json
import time
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
import requests
import httpx

NIS_PROTOCOL_URL = "http://localhost:8000"

@dataclass
class NISConfig:
    url: str = "http://localhost:8000"
    timeout: int = 30
    retry_count: int = 3

class NISProtocolClient:
    """Client for NIS Protocol advanced AI features"""
    
    def __init__(self, config: NISConfig = None):
        self.config = config or NISConfig()
        self.url = self.config.url
        self._available = False
        self._check_availability()
    
    def _check_availability(self):
        """Check if NIS Protocol is available"""
        try:
            resp = requests.get(f"{self.url}/health", timeout=5)
            self._available = resp.status_code == 200
            if self._available:
                print(f"✅ NIS Protocol connected at {self.url}")
        except:
            print(f"⚠️ NIS Protocol not available at {self.url}")
            self._available = False
    
    @property
    def available(self) -> bool:
        return self._available
    
    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make request to NIS Protocol"""
        kwargs.setdefault('timeout', self.config.timeout)
        try:
            if method == 'GET':
                resp = requests.get(f"{self.url}{endpoint}", **kwargs)
            else:
                resp = requests.post(f"{self.url}{endpoint}", **kwargs)
            return resp.json()
        except Exception as e:
            return {"error": str(e), "available": False}
    
    # === CONSCIOUSNESS ===
    def get_consciousness_state(self) -> Dict[str, Any]:
        """Get current consciousness state"""
        return self._request('GET', '/v4/consciousness/state')
    
    def set_consciousness_level(self, level: int) -> Dict[str, Any]:
        """Set consciousness level (1-5)"""
        return self._request('POST', f'/v4/consciousness/level?level={level}')
    
    def introspect(self, query: str) -> Dict[str, Any]:
        """Perform introspection"""
        return self._request('POST', '/v4/consciousness/introspect', json={"query": query})
    
    def detect_bias(self, statement: str) -> Dict[str, Any]:
        """Detect cognitive bias in statement"""
        return self._request('POST', '/v4/consciousness/bias/detect', json={"statement": statement})
    
    def ethical_evaluate(self, action: str, context: str = "") -> Dict[str, Any]:
        """Evaluate action ethically"""
        return self._request('POST', '/v4/consciousness/ethics/evaluate', 
                           json={"action": action, "context": context})
    
    # === REASONING ===
    def reason(self, question: str, depth: int = 3) -> Dict[str, Any]:
        """Perform reasoning on a question"""
        return self._request('POST', '/reasoning/analyze', 
                           json={"question": question, "depth": depth})
    
    def debate(self, topic: str) -> Dict[str, Any]:
        """Multi-perspective debate"""
        return self._request('POST', '/reasoning/debate', json={"topic": topic})
    
    def plan(self, goal: str, constraints: List[str] = None) -> Dict[str, Any]:
        """Generate action plan"""
        return self._request('POST', '/reasoning/plan', 
                           json={"goal": goal, "constraints": constraints or []})
    
    # === CHAT / LLM ===
    def chat(self, message: str, context: List[Dict] = None) -> Dict[str, Any]:
        """Chat with AI"""
        return self._request('POST', '/chat/completions', 
                           json={"messages": [{"role": "user", "content": message}]})
    
    def generate(self, prompt: str, max_tokens: int = 500) -> Dict[str, Any]:
        """Generate text"""
        return self._request('POST', '/v4/llm/generate', 
                           json={"prompt": prompt, "max_tokens": max_tokens})
    
    # === MEMORY ===
    def store_memory(self, content: str, memory_type: str = "episodic") -> Dict[str, Any]:
        """Store memory"""
        return self._request('POST', '/memory/store', 
                           json={"content": content, "type": memory_type})
    
    def recall_memory(self, query: str, limit: int = 5) -> Dict[str, Any]:
        """Recall memories"""
        return self._request('POST', '/memory/recall', 
                           json={"query": query, "limit": limit})
    
    # === VISION ===
    def analyze_image(self, image_path: str) -> Dict[str, Any]:
        """Analyze image"""
        with open(image_path, 'rb') as f:
            return self._request('POST', '/vision/analyze', files={"image": f})
    
    def describe_scene(self) -> Dict[str, Any]:
        """Describe current camera scene"""
        return self._request('POST', '/vision/describe')
    
    # === VOICE ===
    def transcribe(self, audio_path: str) -> Dict[str, Any]:
        """Transcribe audio to text"""
        with open(audio_path, 'rb') as f:
            return self._request('POST', '/voice/transcribe', files={"audio": f})
    
    def synthesize(self, text: str) -> Dict[str, Any]:
        """Synthesize speech"""
        return self._request('POST', '/voice/synthesize', json={"text": text})
    
    # === ROBOTICS ===
    def compute_ik(self, x: float, y: float, z: float) -> Dict[str, Any]:
        """Compute inverse kinematics"""
        return self._request('POST', '/robotics/ik', json={"x": x, "y": y, "z": z})
    
    def compute_fk(self, angles: List[float]) -> Dict[str, Any]:
        """Compute forward kinematics"""
        return self._request('POST', '/robotics/fk', json={"angles": angles})
    
    def plan_trajectory(self, start: List[float], end: List[float]) -> Dict[str, Any]:
        """Plan motion trajectory"""
        return self._request('POST', '/robotics/trajectory', 
                           json={"start": start, "end": end})
    
    # === AGENTS ===
    def list_agents(self) -> Dict[str, Any]:
        """List available agents"""
        return self._request('GET', '/agents/list')
    
    def invoke_agent(self, agent: str, task: str) -> Dict[str, Any]:
        """Invoke an agent"""
        return self._request('POST', f'/agents/{agent}/invoke', json={"task": task})
    
    # === RESEARCH ===
    def deep_research(self, topic: str) -> Dict[str, Any]:
        """Perform deep research"""
        return self._request('POST', '/research/deep', json={"topic": topic}, timeout=120)
    
    # === SYSTEM ===
    def get_system_status(self) -> Dict[str, Any]:
        """Get NIS system status"""
        return self._request('GET', '/system/status')
    
    def get_capabilities(self) -> Dict[str, Any]:
        """Get available capabilities"""
        return self._request('GET', '/system/capabilities')


class NISBridge:
    """Bridge between NeuroLinux Core and NIS Protocol"""
    
    def __init__(self):
        self.nis = NISProtocolClient()
        self._context = []
    
    def process_command(self, command: str) -> Dict[str, Any]:
        """Process natural language command via NIS"""
        if not self.nis.available:
            return {"error": "NIS Protocol not available", "fallback": True}
        
        # Use reasoning to understand command
        understanding = self.nis.reason(f"What action should be taken for: {command}")
        
        # Generate response
        response = self.nis.chat(command, self._context)
        
        # Store in memory
        self.nis.store_memory(f"User: {command}", "episodic")
        
        return {
            "understanding": understanding,
            "response": response,
            "context_length": len(self._context)
        }
    
    def autonomous_decision(self, situation: str, options: List[str]) -> Dict[str, Any]:
        """Make autonomous decision"""
        if not self.nis.available:
            return {"decision": options[0] if options else None, "fallback": True}
        
        # Ethical evaluation
        evaluations = []
        for option in options:
            eval_result = self.nis.ethical_evaluate(option, situation)
            evaluations.append({"option": option, "evaluation": eval_result})
        
        # Reason about best choice
        reasoning = self.nis.reason(
            f"Given situation: {situation}, which option is best: {options}?"
        )
        
        return {
            "evaluations": evaluations,
            "reasoning": reasoning,
            "recommended": evaluations[0]["option"] if evaluations else None
        }


# Singleton
_nis_client = None
_nis_bridge = None

def get_nis_client() -> NISProtocolClient:
    global _nis_client
    if _nis_client is None:
        _nis_client = NISProtocolClient()
    return _nis_client

def get_nis_bridge() -> NISBridge:
    global _nis_bridge
    if _nis_bridge is None:
        _nis_bridge = NISBridge()
    return _nis_bridge
