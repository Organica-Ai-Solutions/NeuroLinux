#!/usr/bin/env python3
"""
🔗 NeuroLinux Integration Service

Wires together all NeuroLinux components:
- Key Manager (LLM API keys)
- LLM Client (unified LLM access)
- Cognitive Service (9 AI capabilities)
- NIS Hub (cloud sync)

This service provides a unified API that coordinates all components.

Port: 8008
"""

import os
import sys
import json
import asyncio
import logging
from typing import Optional, Dict, Any, List
from datetime import datetime
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import httpx

# Import auth module
try:
    from auth import (
        get_current_user, require_auth, require_admin, require_role,
        rate_limit_dependency, SecurityHeadersMiddleware,
        create_access_token, create_refresh_token, generate_api_key,
        User, UserRole
    )
    AUTH_AVAILABLE = True
except ImportError:
    AUTH_AVAILABLE = False
    User = None

# Add path for local modules
sys.path.insert(0, "/opt/neurolinux")

from key_manager import LLMKeyManager, LLMProvider, KeySource
from llm_client import LLMClient, get_llm_client

# Cognitive service is accessed via HTTP, not import
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")
COGNITIVE_AVAILABLE = True  # Will check at runtime via HTTP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("integration_service")

SERVICE_PORT = int(os.environ.get("INTEGRATION_SERVICE_PORT", "8008"))


# ============================================================================
# MODELS
# ============================================================================

class ChatRequest(BaseModel):
    message: str
    provider: Optional[str] = None
    model: Optional[str] = None
    max_tokens: int = 1000
    temperature: float = 0.7
    system_prompt: Optional[str] = None
    use_cognitive: bool = False  # Enable cognitive processing


class ChatResponse(BaseModel):
    response: str
    provider: str
    model: str
    tokens_used: int
    cognitive_analysis: Optional[Dict] = None


class KeyAddRequest(BaseModel):
    provider: str
    key: str


class HubSyncRequest(BaseModel):
    token: Optional[str] = None


class CognitiveRequest(BaseModel):
    capability: str  # consciousness, ethics, physics, simulate, etc.
    params: Dict[str, Any] = {}


# ============================================================================
# APPLICATION
# ============================================================================

async def check_cognitive_service(retries: int = 3) -> bool:
    """Check if cognitive service is available via HTTP with retries"""
    for i in range(retries):
        try:
            async with httpx.AsyncClient(timeout=2.0) as client:
                response = await client.get(f"{COGNITIVE_SERVICE_URL}/health")
                if response.status_code == 200:
                    return True
        except:
            pass
        if i < retries - 1:
            await asyncio.sleep(1)  # Wait before retry
    return False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("🔗 Integration Service starting...")
    
    # Initialize components
    app.state.key_manager = LLMKeyManager()
    app.state.llm_client = get_llm_client()
    
    # Check cognitive service availability
    cognitive_available = await check_cognitive_service()
    app.state.cognitive_available = cognitive_available
    if cognitive_available:
        logger.info("✓ Cognitive Service available at " + COGNITIVE_SERVICE_URL)
    else:
        logger.warning("⚠ Cognitive Service not available at " + COGNITIVE_SERVICE_URL)
    
    # Background sync with hub
    asyncio.create_task(periodic_hub_sync(app.state.key_manager))
    
    logger.info(f"✓ Integration Service ready on port {SERVICE_PORT}")
    
    yield
    
    # Cleanup
    await app.state.llm_client.close()
    logger.info("Integration Service stopped")


app = FastAPI(
    title="NeuroLinux Integration Service",
    description="Unified API for all NeuroLinux components",
    version="0.5.3",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add security headers middleware
if AUTH_AVAILABLE:
    app.add_middleware(SecurityHeadersMiddleware)


async def periodic_hub_sync(key_manager: LLMKeyManager):
    """Periodically sync with NIS Hub"""
    while True:
        await asyncio.sleep(3600)  # Every hour
        if key_manager.config.hub_enabled and key_manager.config.auto_sync:
            try:
                await key_manager.sync_with_hub()
                logger.info("Hub sync completed")
            except Exception as e:
                logger.error(f"Hub sync failed: {e}")


# ============================================================================
# HEALTH & STATUS
# ============================================================================

@app.get("/health")
async def health():
    # Check cognitive service dynamically
    cognitive_status = "active" if await check_cognitive_service(retries=1) else "unavailable"
    return {
        "status": "healthy",
        "version": "0.5.3",
        "timestamp": datetime.utcnow().isoformat(),
        "components": {
            "key_manager": "active",
            "llm_client": "active",
            "cognitive": cognitive_status,
            "auth": "active" if AUTH_AVAILABLE else "unavailable"
        }
    }


# ============================================================================
# AUTHENTICATION ENDPOINTS
# ============================================================================

class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = 3600


@app.post("/auth/login", response_model=TokenResponse)
async def login(request: LoginRequest):
    """Login and get JWT tokens"""
    if not AUTH_AVAILABLE:
        raise HTTPException(status_code=503, detail="Auth not available")
    
    # Simple demo auth (replace with proper user validation)
    if request.username in ["admin", "demo"] and request.password == "neurolinux":
        from auth import _users, UserRole
        user = _users.get(request.username)
        
        access_token = create_access_token(
            subject=request.username,
            role=user.role if user else UserRole.USER
        )
        refresh_token = create_refresh_token(subject=request.username)
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token
        )
    
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.post("/auth/refresh", response_model=TokenResponse)
async def refresh_token(refresh_token: str):
    """Refresh access token"""
    if not AUTH_AVAILABLE:
        raise HTTPException(status_code=503, detail="Auth not available")
    
    from auth import decode_token
    
    try:
        payload = decode_token(refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        
        access_token = create_access_token(subject=payload["sub"])
        new_refresh = create_refresh_token(subject=payload["sub"])
        
        return TokenResponse(
            access_token=access_token,
            refresh_token=new_refresh
        )
    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))


@app.post("/auth/api-key")
async def create_api_key_endpoint(user: User = Depends(require_auth) if AUTH_AVAILABLE else None):
    """Generate a new API key for the current user"""
    if not AUTH_AVAILABLE:
        raise HTTPException(status_code=503, detail="Auth not available")
    
    api_key = generate_api_key(user.id)
    return {"api_key": api_key, "note": "Save this key - it won't be shown again"}


@app.get("/auth/me")
async def get_current_user_info(user: User = Depends(require_auth) if AUTH_AVAILABLE else None):
    """Get current user info"""
    if not AUTH_AVAILABLE:
        return {"user": "anonymous", "auth": "disabled"}
    
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role.value
    }


@app.get("/status")
async def status():
    km = app.state.key_manager
    llm = app.state.llm_client
    
    # Check cognitive service dynamically and get capabilities
    cognitive_available = False
    capabilities = []
    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/health")
            if response.status_code == 200:
                cognitive_available = True
                capabilities = response.json().get("capabilities", [])
    except:
        pass
    
    return {
        "key_manager": {
            "tier": km.config.subscription_tier.value,
            "hub_enabled": km.config.hub_enabled,
            "local_keys": len(km.keys),
            "hub_keys": len(km.hub_keys),
            "preferred_provider": km.config.preferred_provider.value
        },
        "llm_client": llm.get_status(),
        "cognitive": {
            "available": cognitive_available,
            "capabilities": capabilities
        }
    }


# ============================================================================
# CHAT / LLM
# ============================================================================

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Unified chat endpoint with optional cognitive processing
    """
    llm = app.state.llm_client
    cognitive_available = getattr(app.state, 'cognitive_available', False)
    
    cognitive_analysis = None
    
    # Optional cognitive pre-processing via HTTP
    if request.use_cognitive and cognitive_available:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                # Evaluate consciousness
                context = {
                    "knows_own_state": 0.7,
                    "monitors_performance": 0.8,
                    "analyzes_own_thoughts": 0.7
                }
                consciousness_resp = await client.post(
                    f"{COGNITIVE_SERVICE_URL}/consciousness/evaluate",
                    json={"context": context}
                )
                consciousness_result = consciousness_resp.json() if consciousness_resp.status_code == 200 else {}
                
                # Check safety - use permissive defaults for chat
                safety_resp = await client.post(
                    f"{COGNITIVE_SERVICE_URL}/safety/assess",
                    json={
                        "harm_probability": 0.05,
                        "reversibility": 0.95,
                        "consent": True,
                        "transparency_level": 0.9,
                        "human_oversight": True
                    }
                )
                safety_result = safety_resp.json() if safety_resp.status_code == 200 else {"proceed": True}
                
                cognitive_analysis = {
                    "consciousness_level": consciousness_result.get("level", "unknown"),
                    "safety_level": safety_result.get("safety_level", "unknown"),
                    "proceed": safety_result.get("proceed", True)
                }
                
                if not safety_result.get("proceed", True):
                    return ChatResponse(
                        response="[Request blocked by safety system]",
                        provider="safety",
                        model="alignment",
                        tokens_used=0,
                        cognitive_analysis=cognitive_analysis
                    )
        except Exception as e:
            logger.warning(f"Cognitive processing failed: {e}")
    
    # Generate response
    try:
        response = await llm.generate(
            prompt=request.message,
            provider=request.provider,
            model=request.model,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            system_prompt=request.system_prompt
        )
        
        return ChatResponse(
            response=response.text,
            provider=response.provider,
            model=response.model,
            tokens_used=response.tokens_used,
            cognitive_analysis=cognitive_analysis
        )
        
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/llm/providers")
async def list_providers():
    """List available LLM providers"""
    llm = app.state.llm_client
    return {"providers": llm.get_available_providers()}


# ============================================================================
# KEY MANAGEMENT
# ============================================================================

@app.get("/keys")
async def list_keys():
    """List configured API keys"""
    km = app.state.key_manager
    return km.list_keys()


@app.post("/keys/add")
async def add_key(request: KeyAddRequest):
    """Add an API key"""
    km = app.state.key_manager
    try:
        provider = LLMProvider(request.provider)
        km.add_key(provider, request.key, KeySource.LOCAL)
        return {"status": "success", "provider": request.provider}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid provider: {request.provider}")


@app.delete("/keys/{provider}")
async def remove_key(provider: str):
    """Remove an API key"""
    km = app.state.key_manager
    try:
        provider_enum = LLMProvider(provider)
        if km.remove_key(provider_enum):
            return {"status": "success", "provider": provider}
        raise HTTPException(status_code=404, detail="Key not found")
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid provider: {provider}")


@app.get("/keys/best")
async def get_best_provider():
    """Get best available provider"""
    km = app.state.key_manager
    provider, key = km.get_best_provider()
    return {
        "provider": provider.value,
        "has_key": key is not None,
        "is_local": provider in km.LOCAL_PROVIDERS
    }


@app.get("/keys/usage")
async def get_usage():
    """Get usage statistics"""
    km = app.state.key_manager
    return km.get_usage_stats()


@app.post("/keys/hub/sync")
async def sync_hub(request: HubSyncRequest = None):
    """Sync with NIS Hub"""
    km = app.state.key_manager
    
    if request and request.token:
        result = await km.register_with_hub(request.token)
    else:
        result = await km.sync_with_hub()
    
    return result


@app.get("/keys/config")
async def get_key_config():
    """Get key manager configuration"""
    km = app.state.key_manager
    return km.get_config()


@app.post("/keys/config/prefer/{provider}")
async def set_preferred_provider(provider: str):
    """Set preferred LLM provider"""
    km = app.state.key_manager
    try:
        provider_enum = LLMProvider(provider)
        km.set_preferred_provider(provider_enum)
        return {"status": "success", "preferred": provider}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid provider: {provider}")


# ============================================================================
# COGNITIVE SERVICE
# ============================================================================

@app.get("/cognitive/capabilities")
async def cognitive_capabilities():
    """List cognitive capabilities"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/health")
            if response.status_code == 200:
                data = response.json()
                return {
                    "capabilities": data.get("capabilities", []),
                    "status": "active",
                    "version": data.get("version", "unknown")
                }
            return {"capabilities": [], "status": "unavailable"}
    except Exception as e:
        return {"capabilities": [], "status": "error", "error": str(e)}


@app.post("/cognitive/process")
async def cognitive_process(request: CognitiveRequest):
    """
    Process request through cognitive capability
    
    Capabilities: consciousness, ethics, physics, simulate, executor, safety, contact, agent, tokens
    """
    if not COGNITIVE_AVAILABLE:
        raise HTTPException(status_code=503, detail="Cognitive service not available")
    
    cognitive = app.state.cognitive
    capability = request.capability.lower()
    params = request.params
    
    try:
        if capability == "consciousness":
            return cognitive.consciousness.evaluate_consciousness(params)
        
        elif capability == "ethics":
            return cognitive.consciousness.analyze_ethics(params)
        
        elif capability == "physics":
            return cognitive.physics.validate_physics(params)
        
        elif capability == "simulate":
            from cognitive_service import ScenarioType
            scenario_type = ScenarioType(params.get("scenario_type", "decision_making"))
            iterations = params.get("iterations", 1000)
            return cognitive.simulator.simulate(scenario_type, params, iterations)
        
        elif capability == "safety":
            return cognitive.safety.assess_safety(params)
        
        elif capability == "alignment":
            return cognitive.safety.check_value_alignment(params)
        
        elif capability == "tokens":
            context = params.get("context", "")
            max_tokens = params.get("max_tokens", 4000)
            return cognitive.tokens.optimize_context(context, max_tokens)
        
        else:
            raise HTTPException(status_code=400, detail=f"Unknown capability: {capability}")
            
    except Exception as e:
        logger.error(f"Cognitive processing error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# UNIFIED AGENT ENDPOINT
# ============================================================================

@app.post("/agent/execute")
async def agent_execute(
    goal: str,
    strategy: str = "autonomous",
    use_llm: bool = True,
    provider: Optional[str] = None
):
    """
    Execute an autonomous agent task
    
    Combines cognitive executor with LLM for intelligent task execution.
    """
    if not COGNITIVE_AVAILABLE:
        raise HTTPException(status_code=503, detail="Cognitive service not available")
    
    cognitive = app.state.cognitive
    llm = app.state.llm_client
    
    from cognitive_service import ExecutionStrategy
    
    try:
        # Create task
        strat = ExecutionStrategy(strategy)
        task_id = await cognitive.executor.create_task(goal, strat)
        
        # Plan task
        plan = await cognitive.executor.plan_task(task_id)
        
        # If using LLM, enhance the plan
        if use_llm:
            plan_prompt = f"""Given this task plan:
Goal: {goal}
Steps: {json.dumps(plan['steps'], indent=2)}

Provide a brief assessment and any improvements."""
            
            llm_response = await llm.generate(
                prompt=plan_prompt,
                provider=provider,
                max_tokens=500,
                system_prompt="You are a task planning assistant. Be concise."
            )
            
            plan["llm_assessment"] = llm_response.text
            plan["llm_provider"] = llm_response.provider
        
        return {
            "task_id": task_id,
            "plan": plan,
            "status": "planned"
        }
        
    except Exception as e:
        logger.error(f"Agent execution error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# SYSTEM INTEGRATION
# ============================================================================

@app.get("/system/services")
async def list_services():
    """List all NeuroLinux services and their status"""
    import httpx
    
    services = {
        "bitnet": {"port": 8001, "name": "BitNet LLM"},
        "federation": {"port": 8002, "name": "Federation"},
        "voice": {"port": 8003, "name": "Voice"},
        "vision": {"port": 8004, "name": "Vision"},
        "embodiment": {"port": 8005, "name": "Embodiment"},
        "neurostore": {"port": 8006, "name": "NeuroStore"},
        "cognitive": {"port": 8007, "name": "Cognitive AI"},
        "integration": {"port": 8008, "name": "Integration"},
    }
    
    results = {}
    
    async with httpx.AsyncClient(timeout=2.0) as client:
        for name, info in services.items():
            try:
                response = await client.get(f"http://localhost:{info['port']}/health")
                results[name] = {
                    "status": "running" if response.status_code == 200 else "error",
                    "port": info["port"],
                    "name": info["name"]
                }
            except:
                results[name] = {
                    "status": "stopped",
                    "port": info["port"],
                    "name": info["name"]
                }
    
    return {"services": results}


@app.post("/system/command")
async def system_command(command: str, use_llm: bool = True):
    """
    Execute a natural language system command
    
    Uses LLM to interpret and execute system commands safely.
    """
    llm = app.state.llm_client
    cognitive = app.state.cognitive
    
    # Safety check
    if cognitive:
        safety = cognitive.safety.assess_safety({
            "harm_probability": 0.3,  # Commands can be risky
            "reversibility": 0.5,
            "consent": True,
            "transparency_level": 0.8,
            "human_oversight": True
        })
        
        if not safety["proceed"]:
            return {
                "status": "blocked",
                "reason": "Safety check failed",
                "safety_level": safety["safety_level"]
            }
    
    if use_llm:
        # Use LLM to interpret command
        response = await llm.generate(
            prompt=f"Interpret this system command and explain what it would do: {command}",
            max_tokens=200,
            system_prompt="You are a system administrator assistant. Explain commands clearly and warn about risks."
        )
        
        return {
            "command": command,
            "interpretation": response.text,
            "provider": response.provider,
            "status": "interpreted",
            "note": "Command not executed - interpretation only"
        }
    
    return {
        "command": command,
        "status": "received",
        "note": "LLM interpretation disabled"
    }


# ============================================================================
# LEARNING SYSTEM INTEGRATION
# ============================================================================

class LearningGenerateRequest(BaseModel):
    domain: str
    num_examples: int = 5
    teacher_provider: str = "ollama"
    teacher_model: str = "llama3.2:1b"


class LearningAddRequest(BaseModel):
    prompt: str
    response: str
    domain: str
    teacher_provider: str = "manual"


@app.post("/learning/generate")
async def generate_training_data(request: LearningGenerateRequest):
    """
    Generate training data using teacher LLM
    
    This is what makes NeuroLinux different:
    - Cloud LLMs generate high-quality training examples
    - Cognitive service evaluates quality
    - Local model learns from that data
    """
    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/generate",
                json={
                    "domain": request.domain,
                    "num_examples": request.num_examples,
                    "teacher_provider": request.teacher_provider,
                    "teacher_model": request.teacher_model
                }
            )
            if response.status_code == 200:
                data = response.json()
                # Handle empty response
                if not data:
                    return {"error": "Empty response from cognitive service"}
                return data
            else:
                error_text = response.text
                logger.error(f"Cognitive service error {response.status_code}: {error_text}")
                return {"error": f"Cognitive service error: {response.status_code}", "details": error_text}
    except httpx.TimeoutException:
        logger.error("Learning generate timeout - LLM generation takes time")
        return {"error": "Request timeout - try fewer examples or check if Ollama is running"}
    except httpx.ConnectError:
        logger.error("Cannot connect to cognitive service")
        return {"error": "Cannot connect to cognitive service at " + COGNITIVE_SERVICE_URL}
    except Exception as e:
        logger.error(f"Learning generate error: {e}")
        return {"error": str(e), "type": type(e).__name__}


@app.post("/learning/add")
async def add_training_example(request: LearningAddRequest):
    """Manually add a training example"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/learning/add",
                json={
                    "prompt": request.prompt,
                    "response": request.response,
                    "domain": request.domain,
                    "teacher_provider": request.teacher_provider
                }
            )
            if response.status_code == 200:
                return response.json()
            return {"error": f"Cognitive service error: {response.status_code}"}
    except Exception as e:
        logger.error(f"Learning add error: {e}")
        return {"error": str(e)}


@app.get("/learning/stats")
async def get_learning_stats():
    """Get training statistics"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/stats")
            if response.status_code == 200:
                return response.json()
            return {"error": f"Cognitive service error: {response.status_code}"}
    except Exception as e:
        return {"error": str(e), "stats": {"total_examples": 0}}


@app.get("/learning/gaps")
async def get_knowledge_gaps():
    """Identify knowledge gaps"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/gaps")
            if response.status_code == 200:
                return response.json()
            return {"error": f"Cognitive service error: {response.status_code}"}
    except Exception as e:
        return {"error": str(e), "gaps": []}


@app.get("/learning/export")
async def export_training_data():
    """Export training data for fine-tuning"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/export")
            if response.status_code == 200:
                return response.json()
            return {"error": f"Cognitive service error: {response.status_code}"}
    except Exception as e:
        return {"error": str(e), "data": []}


@app.get("/learning/scenarios/{domain}")
async def get_domain_scenarios(domain: str, count: int = 5):
    """Get training scenarios for a domain"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{COGNITIVE_SERVICE_URL}/learning/scenarios/{domain}",
                params={"count": count}
            )
            if response.status_code == 200:
                return response.json()
            return {"error": f"Cognitive service error: {response.status_code}"}
    except Exception as e:
        return {"error": str(e)}


# ============================================================================
# COGNITIVE CAPABILITIES PROXY (Additional endpoints)
# ============================================================================


@app.post("/cognitive/consciousness/evaluate")
async def evaluate_consciousness(context: Dict[str, Any]):
    """Evaluate consciousness level"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/consciousness/evaluate",
                json={"context": context}
            )
            return response.json() if response.status_code == 200 else {"error": "Service unavailable"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/cognitive/physics/validate")
async def validate_physics(observation: Dict[str, Any]):
    """Validate physics constraints"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/physics/validate",
                json={"observation": observation}
            )
            return response.json() if response.status_code == 200 else {"error": "Service unavailable"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/cognitive/simulation/run")
async def run_simulation(scenario_type: str, parameters: Dict[str, Any] = {}, iterations: int = 1000):
    """Run Monte Carlo simulation"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/simulation/run",
                json={"scenario_type": scenario_type, "parameters": parameters, "iterations": iterations}
            )
            return response.json() if response.status_code == 200 else {"error": "Service unavailable"}
    except Exception as e:
        return {"error": str(e)}


@app.post("/cognitive/agent/plan")
async def create_agent_plan(objective: str, skills: List[str]):
    """Create deep agent plan"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{COGNITIVE_SERVICE_URL}/agent/plan",
                json={"objective": objective, "skills": skills}
            )
            return response.json() if response.status_code == 200 else {"error": "Service unavailable"}
    except Exception as e:
        return {"error": str(e)}


# ============================================================================
# CHAT WITH AUTO-TRAINING CAPTURE
# ============================================================================

@app.post("/chat/train", response_model=ChatResponse)
async def chat_with_training(request: ChatRequest):
    """
    Chat endpoint that automatically captures high-quality responses for training
    
    This is the key differentiator:
    - Every good conversation becomes training data
    - Cloud LLM responses train your local model
    - Over time, your local model improves
    """
    llm = app.state.llm_client
    cognitive_available = getattr(app.state, 'cognitive_available', False)
    
    # Generate response
    try:
        response = await llm.generate(
            prompt=request.message,
            provider=request.provider,
            model=request.model,
            max_tokens=request.max_tokens,
            temperature=request.temperature,
            system_prompt=request.system_prompt
        )
        
        # Auto-capture for training if using cloud provider
        training_captured = False
        if response.provider in ["anthropic", "openai", "google"] and cognitive_available:
            try:
                # Determine domain from system prompt or default
                domain = "general_assistant"
                if request.system_prompt:
                    if "robot" in request.system_prompt.lower():
                        domain = "robotics_safety"
                    elif "drone" in request.system_prompt.lower():
                        domain = "drone_operations"
                    elif "car" in request.system_prompt.lower() or "vehicle" in request.system_prompt.lower():
                        domain = "automotive"
                    elif "home" in request.system_prompt.lower():
                        domain = "smart_home"
                    elif "ethic" in request.system_prompt.lower():
                        domain = "ethical_decisions"
                
                async with httpx.AsyncClient(timeout=10.0) as client:
                    capture_response = await client.post(
                        f"{COGNITIVE_SERVICE_URL}/learning/add",
                        json={
                            "prompt": request.message,
                            "response": response.text,
                            "domain": domain,
                            "teacher_provider": response.provider
                        }
                    )
                    if capture_response.status_code == 200:
                        training_captured = True
                        logger.info(f"🎓 Training example captured from {response.provider}")
            except Exception as e:
                logger.warning(f"Failed to capture training example: {e}")
        
        return ChatResponse(
            response=response.text,
            provider=response.provider,
            model=response.model,
            tokens_used=response.tokens_used,
            cognitive_analysis={"training_captured": training_captured} if training_captured else None
        )
        
    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    logger.info(f"Starting Integration Service on port {SERVICE_PORT}")
    uvicorn.run(app, host="0.0.0.0", port=SERVICE_PORT)
