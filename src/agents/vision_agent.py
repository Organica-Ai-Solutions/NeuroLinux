#!/usr/bin/env python3
"""
NeuroLinux Vision Agent
Object detection using YOLO with lazy model loading.
"""

import os
import asyncio
import logging
from typing import Optional, Dict, Any, List
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import numpy as np

# Lazy imports - only load heavy dependencies when needed
_yolo_model = None
_cv2 = None

logger = logging.getLogger(__name__)

app = FastAPI(
    title="NeuroLinux Vision Agent",
    version="0.5.0",
    description="Object detection with YOLO"
)

class DetectionResult(BaseModel):
    class_name: str
    confidence: float
    bbox: List[float]  # [x1, y1, x2, y2]

class DetectionResponse(BaseModel):
    detections: List[DetectionResult]
    inference_time_ms: float
    model: str

def get_yolo_model():
    """Lazy load YOLO model."""
    global _yolo_model
    if _yolo_model is None:
        from ultralytics import YOLO
        model_path = os.environ.get("YOLO_MODEL_PATH", "yolov8n.pt")
        logger.info(f"Loading YOLO model from {model_path}")
        _yolo_model = YOLO(model_path)
        logger.info("YOLO model loaded")
    return _yolo_model

def get_cv2():
    """Lazy load OpenCV."""
    global _cv2
    if _cv2 is None:
        import cv2
        _cv2 = cv2
    return _cv2

@app.get("/health")
async def health():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "agent": "vision",
        "model_loaded": _yolo_model is not None
    }

@app.get("/status")
async def status():
    """Detailed status."""
    return {
        "agent": "vision",
        "version": "0.5.0",
        "model_path": os.environ.get("YOLO_MODEL_PATH", "yolov8n.pt"),
        "model_loaded": _yolo_model is not None,
        "gpu_available": False  # CPU-only for edge
    }

@app.post("/detect", response_model=DetectionResponse)
async def detect(file: UploadFile = File(...)):
    """
    Detect objects in uploaded image.
    
    Returns list of detections with class, confidence, and bounding box.
    """
    import time
    
    # Read image
    contents = await file.read()
    cv2 = get_cv2()
    nparr = np.frombuffer(contents, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None:
        raise HTTPException(status_code=400, detail="Invalid image")
    
    # Run inference
    model = get_yolo_model()
    start = time.perf_counter()
    results = model(image, verbose=False)
    inference_time = (time.perf_counter() - start) * 1000
    
    # Parse results
    detections = []
    for result in results:
        boxes = result.boxes
        for box in boxes:
            detections.append(DetectionResult(
                class_name=model.names[int(box.cls)],
                confidence=float(box.conf),
                bbox=box.xyxy[0].tolist()
            ))
    
    return DetectionResponse(
        detections=detections,
        inference_time_ms=round(inference_time, 2),
        model=os.path.basename(os.environ.get("YOLO_MODEL_PATH", "yolov8n.pt"))
    )

@app.post("/detect/batch")
async def detect_batch(files: List[UploadFile] = File(...)):
    """Batch detection for multiple images."""
    results = []
    for file in files:
        result = await detect(file)
        results.append({"filename": file.filename, **result.dict()})
    return {"results": results}

def main():
    """Run the vision agent."""
    import uvicorn
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )
    
    # Pre-load model if PRELOAD_MODEL is set
    if os.environ.get("PRELOAD_MODEL", "false").lower() == "true":
        logger.info("Pre-loading YOLO model...")
        get_yolo_model()
    
    port = int(os.environ.get("PORT", 8001))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
