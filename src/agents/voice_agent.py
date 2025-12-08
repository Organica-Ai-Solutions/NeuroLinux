#!/usr/bin/env python3
"""
NeuroLinux Voice Agent
Speech-to-text using faster-whisper with lazy model loading.
"""

import os
import asyncio
import logging
import tempfile
from typing import Optional, Dict, Any, List
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

# Lazy imports
_whisper_model = None

logger = logging.getLogger(__name__)

app = FastAPI(
    title="NeuroLinux Voice Agent",
    version="0.5.0",
    description="Speech recognition with Whisper"
)

class TranscriptionSegment(BaseModel):
    start: float
    end: float
    text: str

class TranscriptionResponse(BaseModel):
    text: str
    segments: List[TranscriptionSegment]
    language: str
    inference_time_ms: float

def get_whisper_model():
    """Lazy load Whisper model."""
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        
        model_size = os.environ.get("WHISPER_MODEL_SIZE", "base")
        model_path = os.environ.get("WHISPER_MODEL_PATH")
        
        # Use local path if provided, otherwise download
        if model_path and Path(model_path).exists():
            logger.info(f"Loading Whisper from {model_path}")
            _whisper_model = WhisperModel(model_path, device="cpu", compute_type="int8")
        else:
            logger.info(f"Loading Whisper model: {model_size}")
            _whisper_model = WhisperModel(model_size, device="cpu", compute_type="int8")
        
        logger.info("Whisper model loaded")
    return _whisper_model

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "agent": "voice",
        "model_loaded": _whisper_model is not None
    }

@app.get("/status")
async def status():
    """Detailed status."""
    return {
        "agent": "voice",
        "version": "0.5.0",
        "model_size": os.environ.get("WHISPER_MODEL_SIZE", "base"),
        "model_loaded": _whisper_model is not None,
        "compute_type": "int8"
    }

@app.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe(
    file: UploadFile = File(...),
    language: Optional[str] = Query(None, description="Language code (e.g., 'en', 'es')")
):
    """
    Transcribe audio file to text.
    
    Supports: wav, mp3, m4a, flac, ogg
    """
    import time
    
    # Save uploaded file temporarily
    suffix = Path(file.filename).suffix if file.filename else ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        contents = await file.read()
        tmp.write(contents)
        tmp_path = tmp.name
    
    try:
        model = get_whisper_model()
        
        start = time.perf_counter()
        segments, info = model.transcribe(
            tmp_path,
            language=language,
            beam_size=5,
            vad_filter=True
        )
        
        # Collect segments
        segment_list = []
        full_text = []
        for segment in segments:
            segment_list.append(TranscriptionSegment(
                start=segment.start,
                end=segment.end,
                text=segment.text.strip()
            ))
            full_text.append(segment.text.strip())
        
        inference_time = (time.perf_counter() - start) * 1000
        
        return TranscriptionResponse(
            text=" ".join(full_text),
            segments=segment_list,
            language=info.language,
            inference_time_ms=round(inference_time, 2)
        )
    finally:
        # Cleanup temp file
        os.unlink(tmp_path)

@app.post("/detect-language")
async def detect_language(file: UploadFile = File(...)):
    """Detect language of audio file."""
    import time
    
    suffix = Path(file.filename).suffix if file.filename else ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        contents = await file.read()
        tmp.write(contents)
        tmp_path = tmp.name
    
    try:
        model = get_whisper_model()
        
        start = time.perf_counter()
        _, info = model.transcribe(tmp_path, beam_size=1)
        inference_time = (time.perf_counter() - start) * 1000
        
        return {
            "language": info.language,
            "language_probability": info.language_probability,
            "inference_time_ms": round(inference_time, 2)
        }
    finally:
        os.unlink(tmp_path)

def main():
    """Run the voice agent."""
    import uvicorn
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    
    # Pre-load model if PRELOAD_MODEL is set
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        logger.info("Pre-loading Whisper model...")
        get_whisper_model()
    
    port = int(os.environ.get("PORT", 8002))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
