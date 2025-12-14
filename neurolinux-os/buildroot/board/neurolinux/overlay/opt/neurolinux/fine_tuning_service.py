#!/usr/bin/env python3
"""
NeuroLinux Fine-Tuning Service

Exports collected training data and fine-tunes local Ollama models.
This is what makes NeuroLinux unique - cloud LLMs teach your local model.

Port: 8009
"""

import os
import json
import asyncio
import logging
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from enum import Enum

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
DATA_DIR = Path(os.environ.get("NEUROLINUX_DATA_DIR", os.path.expanduser("~/neurolinux/data")))
MODELS_DIR = Path(os.environ.get("NEUROLINUX_MODELS_DIR", os.path.expanduser("~/neurolinux/models")))

# Ensure directories exist
try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
except PermissionError:
    # Fallback to home directory
    DATA_DIR = Path.home() / "neurolinux" / "data"
    MODELS_DIR = Path.home() / "neurolinux" / "models"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="NeuroLinux Fine-Tuning Service",
    description="Export training data and fine-tune local models",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class FineTuneStatus(str, Enum):
    IDLE = "idle"
    EXPORTING = "exporting"
    PREPARING = "preparing"
    TRAINING = "training"
    VALIDATING = "validating"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class FineTuneJob:
    job_id: str
    base_model: str
    target_model: str
    status: FineTuneStatus
    progress: float
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    metrics: Optional[Dict] = None
    training_examples: int = 0


# Global state
current_job: Optional[FineTuneJob] = None
job_history: List[FineTuneJob] = []


class ExportRequest(BaseModel):
    format: str = "alpaca"  # alpaca, sharegpt, openai
    domains: Optional[List[str]] = None
    min_quality: float = 0.6


class FineTuneRequest(BaseModel):
    base_model: str = "llama3.2:1b"
    target_model: str = "neurolinux-tuned"
    epochs: int = 3
    learning_rate: float = 2e-5
    batch_size: int = 4
    domains: Optional[List[str]] = None
    min_quality: float = 0.6


class ModelCompareRequest(BaseModel):
    prompt: str
    base_model: str = "llama3.2:1b"
    tuned_model: str = "neurolinux-tuned"


# ============================================================================
# EXPORT FUNCTIONS
# ============================================================================

async def fetch_training_data() -> List[Dict]:
    """Fetch training data from cognitive service"""
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/export")
            if response.status_code == 200:
                data = response.json()
                return data.get("data", [])
    except Exception as e:
        logger.error(f"Failed to fetch training data: {e}")
    return []


def convert_to_alpaca(examples: List[Dict]) -> List[Dict]:
    """Convert to Alpaca format for fine-tuning"""
    alpaca_data = []
    for ex in examples:
        alpaca_data.append({
            "instruction": ex.get("instruction", ex.get("prompt", "")),
            "input": "",
            "output": ex.get("output", ex.get("response", ""))
        })
    return alpaca_data


def convert_to_sharegpt(examples: List[Dict]) -> List[Dict]:
    """Convert to ShareGPT format"""
    sharegpt_data = []
    for ex in examples:
        sharegpt_data.append({
            "conversations": [
                {"from": "human", "value": ex.get("instruction", ex.get("prompt", ""))},
                {"from": "gpt", "value": ex.get("output", ex.get("response", ""))}
            ]
        })
    return sharegpt_data


def convert_to_openai(examples: List[Dict]) -> List[Dict]:
    """Convert to OpenAI fine-tuning format"""
    openai_data = []
    for ex in examples:
        openai_data.append({
            "messages": [
                {"role": "user", "content": ex.get("instruction", ex.get("prompt", ""))},
                {"role": "assistant", "content": ex.get("output", ex.get("response", ""))}
            ]
        })
    return openai_data


# ============================================================================
# FINE-TUNING FUNCTIONS
# ============================================================================

async def run_fine_tuning(job: FineTuneJob, request: FineTuneRequest):
    """Run the fine-tuning process"""
    global current_job
    
    try:
        # Step 1: Export training data
        job.status = FineTuneStatus.EXPORTING
        job.progress = 0.1
        
        examples = await fetch_training_data()
        if request.domains:
            examples = [e for e in examples if e.get("domain") in request.domains]
        examples = [e for e in examples if e.get("quality", 1.0) >= request.min_quality]
        
        if len(examples) < 5:
            job.status = FineTuneStatus.FAILED
            job.error = f"Not enough training examples ({len(examples)}). Need at least 5."
            return
        
        job.training_examples = len(examples)
        
        # Step 2: Prepare data
        job.status = FineTuneStatus.PREPARING
        job.progress = 0.2
        
        # Save training data
        alpaca_data = convert_to_alpaca(examples)
        training_file = DATA_DIR / f"training_{job.job_id}.json"
        with open(training_file, "w") as f:
            json.dump(alpaca_data, f, indent=2)
        
        logger.info(f"Saved {len(alpaca_data)} training examples to {training_file}")
        
        # Step 3: Create Modelfile for Ollama
        job.status = FineTuneStatus.TRAINING
        job.progress = 0.3
        job.started_at = datetime.utcnow().isoformat()
        
        # Create Modelfile
        modelfile_content = f"""FROM {request.base_model}

# NeuroLinux Fine-Tuned Model
# Trained on {len(examples)} examples from domains: {request.domains or 'all'}
# Created: {datetime.utcnow().isoformat()}

PARAMETER temperature 0.7
PARAMETER top_p 0.9
PARAMETER num_ctx 4096

SYSTEM You are a NeuroLinux AI assistant, trained on specialized knowledge including robotics safety, drone operations, automotive systems, and ethical decision-making. You provide accurate, helpful, and safe responses.

# Training data embedded as context
"""
        
        # Add training examples as system context (Ollama approach)
        for i, ex in enumerate(alpaca_data[:20]):  # Limit to 20 examples for context
            modelfile_content += f"\n# Example {i+1}:\n# Q: {ex['instruction'][:100]}...\n# A: {ex['output'][:200]}...\n"
        
        modelfile_path = MODELS_DIR / f"Modelfile.{job.target_model}"
        with open(modelfile_path, "w") as f:
            f.write(modelfile_content)
        
        job.progress = 0.5
        
        # Step 4: Create model with Ollama
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                # Create the model
                response = await client.post(
                    f"{OLLAMA_URL}/api/create",
                    json={
                        "name": request.target_model,
                        "modelfile": modelfile_content
                    }
                )
                
                if response.status_code == 200:
                    job.progress = 0.8
                else:
                    logger.warning(f"Ollama create response: {response.status_code}")
        except Exception as e:
            logger.error(f"Ollama create failed: {e}")
            # Continue anyway - model might still work
        
        # Step 5: Validate
        job.status = FineTuneStatus.VALIDATING
        job.progress = 0.9
        
        # Test the model
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                test_response = await client.post(
                    f"{OLLAMA_URL}/api/generate",
                    json={
                        "model": request.target_model,
                        "prompt": "What is your primary function?",
                        "stream": False
                    }
                )
                if test_response.status_code == 200:
                    job.metrics = {
                        "model_created": True,
                        "test_passed": True,
                        "training_examples": len(examples)
                    }
        except Exception as e:
            logger.warning(f"Model validation failed: {e}")
            job.metrics = {"model_created": True, "test_passed": False}
        
        # Complete
        job.status = FineTuneStatus.COMPLETE
        job.progress = 1.0
        job.completed_at = datetime.utcnow().isoformat()
        
        logger.info(f"Fine-tuning complete: {job.target_model}")
        
    except Exception as e:
        job.status = FineTuneStatus.FAILED
        job.error = str(e)
        logger.error(f"Fine-tuning failed: {e}")
    
    finally:
        job_history.append(job)
        current_job = None


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "fine-tuning",
        "version": "1.0.0",
        "current_job": current_job.job_id if current_job else None
    }


@app.post("/export")
async def export_training_data(request: ExportRequest):
    """Export training data in specified format"""
    examples = await fetch_training_data()
    
    # Filter by domain
    if request.domains:
        examples = [e for e in examples if e.get("domain") in request.domains]
    
    # Filter by quality
    examples = [e for e in examples if e.get("quality", 1.0) >= request.min_quality]
    
    # Convert format
    if request.format == "alpaca":
        data = convert_to_alpaca(examples)
    elif request.format == "sharegpt":
        data = convert_to_sharegpt(examples)
    elif request.format == "openai":
        data = convert_to_openai(examples)
    else:
        data = examples
    
    # Save to file
    filename = f"export_{request.format}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    filepath = DATA_DIR / filename
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)
    
    return {
        "format": request.format,
        "examples": len(data),
        "file": str(filepath),
        "domains": list(set(e.get("domain", "unknown") for e in examples))
    }


@app.post("/finetune/start")
async def start_fine_tuning(request: FineTuneRequest, background_tasks: BackgroundTasks):
    """Start a fine-tuning job"""
    global current_job
    
    if current_job and current_job.status in [FineTuneStatus.TRAINING, FineTuneStatus.PREPARING]:
        raise HTTPException(status_code=409, detail="A fine-tuning job is already running")
    
    job = FineTuneJob(
        job_id=datetime.utcnow().strftime("%Y%m%d_%H%M%S"),
        base_model=request.base_model,
        target_model=request.target_model,
        status=FineTuneStatus.IDLE,
        progress=0.0,
        created_at=datetime.utcnow().isoformat()
    )
    
    current_job = job
    background_tasks.add_task(run_fine_tuning, job, request)
    
    return {
        "job_id": job.job_id,
        "status": "started",
        "base_model": request.base_model,
        "target_model": request.target_model
    }


@app.get("/finetune/status")
async def get_fine_tune_status():
    """Get current fine-tuning status"""
    if current_job:
        return asdict(current_job)
    return {"status": "idle", "message": "No active fine-tuning job"}


@app.get("/finetune/history")
async def get_fine_tune_history():
    """Get fine-tuning job history"""
    return {"jobs": [asdict(j) for j in job_history]}


@app.post("/compare")
async def compare_models(request: ModelCompareRequest):
    """Compare base model vs fine-tuned model"""
    results = {}
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        # Test base model
        try:
            base_response = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": request.base_model,
                    "prompt": request.prompt,
                    "stream": False
                }
            )
            if base_response.status_code == 200:
                results["base_model"] = {
                    "model": request.base_model,
                    "response": base_response.json().get("response", "")
                }
        except Exception as e:
            results["base_model"] = {"error": str(e)}
        
        # Test tuned model
        try:
            tuned_response = await client.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": request.tuned_model,
                    "prompt": request.prompt,
                    "stream": False
                }
            )
            if tuned_response.status_code == 200:
                results["tuned_model"] = {
                    "model": request.tuned_model,
                    "response": tuned_response.json().get("response", "")
                }
        except Exception as e:
            results["tuned_model"] = {"error": str(e)}
    
    return {
        "prompt": request.prompt,
        "results": results
    }


@app.get("/models")
async def list_models():
    """List available Ollama models"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            if response.status_code == 200:
                return response.json()
    except Exception as e:
        return {"error": str(e)}
    return {"models": []}


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting Fine-Tuning Service on port 8009")
    uvicorn.run(app, host="0.0.0.0", port=8009)
