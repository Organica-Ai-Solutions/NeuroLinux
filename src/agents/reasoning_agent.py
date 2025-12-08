#!/usr/bin/env python3
"""
NeuroLinux Reasoning Agent
LLM inference with lazy model loading and cloud fallback.
"""

import os
import asyncio
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# Lazy imports
_llm_pipeline = None
_embedding_model = None
_openai_client = None

logger = logging.getLogger(__name__)

app = FastAPI(
    title="NeuroLinux Reasoning Agent",
    version="0.5.0",
    description="LLM inference with local and cloud support"
)

class Message(BaseModel):
    role: str = Field(..., description="'user', 'assistant', or 'system'")
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]
    max_tokens: int = 512
    temperature: float = 0.7
    stream: bool = False

class ChatResponse(BaseModel):
    content: str
    model: str
    tokens_used: int
    inference_time_ms: float

class EmbeddingRequest(BaseModel):
    texts: List[str]

class EmbeddingResponse(BaseModel):
    embeddings: List[List[float]]
    model: str
    dimensions: int

def get_openai_client():
    """Get OpenAI client for cloud fallback."""
    global _openai_client
    if _openai_client is None:
        api_key = os.environ.get("OPENAI_API_KEY")
        if api_key:
            from openai import OpenAI
            _openai_client = OpenAI(api_key=api_key)
            logger.info("OpenAI client initialized")
    return _openai_client

def get_embedding_model():
    """Lazy load embedding model."""
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        
        model_path = os.environ.get("EMBEDDING_MODEL_PATH")
        model_name = os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
        
        if model_path and Path(model_path).exists():
            logger.info(f"Loading embeddings from {model_path}")
            _embedding_model = SentenceTransformer(model_path)
        else:
            logger.info(f"Loading embedding model: {model_name}")
            _embedding_model = SentenceTransformer(model_name)
        
        logger.info("Embedding model loaded")
    return _embedding_model

def get_llm_pipeline():
    """Lazy load local LLM pipeline."""
    global _llm_pipeline
    if _llm_pipeline is None:
        model_path = os.environ.get("LLM_MODEL_PATH")
        if model_path and Path(model_path).exists():
            from transformers import pipeline
            logger.info(f"Loading LLM from {model_path}")
            _llm_pipeline = pipeline(
                "text-generation",
                model=model_path,
                device_map="auto",
                torch_dtype="auto"
            )
            logger.info("LLM pipeline loaded")
    return _llm_pipeline

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "agent": "reasoning",
        "llm_loaded": _llm_pipeline is not None,
        "embeddings_loaded": _embedding_model is not None,
        "cloud_available": get_openai_client() is not None
    }

@app.get("/status")
async def status():
    """Detailed status."""
    return {
        "agent": "reasoning",
        "version": "0.5.0",
        "llm_model": os.environ.get("LLM_MODEL_PATH", "none"),
        "embedding_model": os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        "llm_loaded": _llm_pipeline is not None,
        "embeddings_loaded": _embedding_model is not None,
        "cloud_fallback": get_openai_client() is not None
    }

@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Chat completion with local LLM or cloud fallback.
    
    Uses local model if available, falls back to OpenAI if configured.
    """
    import time
    
    start = time.perf_counter()
    
    # Try local LLM first
    local_llm = get_llm_pipeline()
    if local_llm:
        # Format messages for local model
        prompt = "\n".join([f"{m.role}: {m.content}" for m in request.messages])
        prompt += "\nassistant:"
        
        result = local_llm(
            prompt,
            max_new_tokens=request.max_tokens,
            temperature=request.temperature,
            do_sample=True
        )
        
        content = result[0]["generated_text"].split("assistant:")[-1].strip()
        inference_time = (time.perf_counter() - start) * 1000
        
        return ChatResponse(
            content=content,
            model="local",
            tokens_used=len(content.split()),
            inference_time_ms=round(inference_time, 2)
        )
    
    # Fallback to OpenAI
    openai = get_openai_client()
    if openai:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        
        response = openai.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=request.max_tokens,
            temperature=request.temperature
        )
        
        inference_time = (time.perf_counter() - start) * 1000
        
        return ChatResponse(
            content=response.choices[0].message.content,
            model="gpt-3.5-turbo",
            tokens_used=response.usage.total_tokens,
            inference_time_ms=round(inference_time, 2)
        )
    
    raise HTTPException(
        status_code=503,
        detail="No LLM available. Set LLM_MODEL_PATH or OPENAI_API_KEY"
    )

@app.post("/embed", response_model=EmbeddingResponse)
async def embed(request: EmbeddingRequest):
    """
    Generate embeddings for texts.
    
    Uses local sentence-transformers model.
    """
    import time
    
    if not request.texts:
        raise HTTPException(status_code=400, detail="No texts provided")
    
    model = get_embedding_model()
    
    start = time.perf_counter()
    embeddings = model.encode(request.texts, convert_to_numpy=True)
    inference_time = (time.perf_counter() - start) * 1000
    
    return EmbeddingResponse(
        embeddings=embeddings.tolist(),
        model=os.environ.get("EMBEDDING_MODEL", "all-MiniLM-L6-v2"),
        dimensions=embeddings.shape[1]
    )

@app.post("/similarity")
async def similarity(texts: List[str]):
    """Compute pairwise similarity between texts."""
    from sklearn.metrics.pairwise import cosine_similarity
    
    if len(texts) < 2:
        raise HTTPException(status_code=400, detail="Need at least 2 texts")
    
    model = get_embedding_model()
    embeddings = model.encode(texts, convert_to_numpy=True)
    
    sim_matrix = cosine_similarity(embeddings)
    
    return {
        "similarity_matrix": sim_matrix.tolist(),
        "texts": texts
    }

def main():
    """Run the reasoning agent."""
    import uvicorn
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    
    # Pre-load models if PRELOAD_MODEL is set
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        logger.info("Pre-loading models...")
        get_embedding_model()
        get_llm_pipeline()
    
    port = int(os.environ.get("PORT", 8003))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
