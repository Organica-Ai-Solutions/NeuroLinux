# NeuroLinux Agents Overview

## What Are Agents?

Agents are modular AI services that perform specific tasks. Each agent:

- Runs as an independent process/container
- Exposes a REST API for interaction
- Communicates via Redis pub/sub or Kafka
- Can be deployed independently or together

## Agent Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                     Agent Structure                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────┐    ┌─────────────────────────────┐    │
│  │   FastAPI App   │    │      ML Model (Lazy)        │    │
│  │                 │    │                             │    │
│  │  /health        │    │  - Loaded on first request  │    │
│  │  /status        │    │  - Cached in memory         │    │
│  │  /predict       │    │  - Configurable path        │    │
│  └────────┬────────┘    └──────────────┬──────────────┘    │
│           │                            │                    │
│           └────────────┬───────────────┘                    │
│                        │                                    │
│           ┌────────────▼────────────┐                       │
│           │     Redis / Kafka       │                       │
│           │   (Message Bus)         │                       │
│           └─────────────────────────┘                       │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## Available Agents

### Core Agents

| Agent | File | Port | Purpose |
|-------|------|------|---------|
| **Core Gateway** | `src/main.py` | 8000 | API routing, health aggregation |
| **Vision** | `src/agents/vision_agent.py` | 8001 | Object detection (YOLO) |
| **Voice** | `src/agents/voice_agent.py` | 8002 | Speech recognition (Whisper) |
| **Reasoning** | `src/agents/reasoning_agent.py` | 8003 | LLM inference, embeddings |

### Automotive Agents

| Agent | File | Port | Purpose |
|-------|------|------|---------|
| **OBD-II** | `deployments/automotive/obd2_agent.py` | 8004 | Vehicle telemetry |
| **GPS** | `deployments/automotive/gps_agent.py` | 8005 | Location tracking |
| **Camera** | `deployments/automotive/camera_agent.py` | 8006 | Dashcam, lane detection |
| **Voice** | `deployments/automotive/voice_agent.py` | 8007 | Hands-free control |
| **ADAS** | `deployments/automotive/adas_agent.py` | 8011 | Driver assistance |
| **Fleet** | `deployments/automotive/fleet_manager.py` | 8012 | Multi-vehicle management |

### System Agents

| Agent | File | Port | Purpose |
|-------|------|------|---------|
| **LTE** | `deployments/automotive/lte_agent.py` | 8008 | Cellular connectivity |
| **Predictive** | `deployments/automotive/predictive_maintenance.py` | 8010 | Maintenance prediction |
| **Power** | `scripts/power_manager.py` | - | UPS/power management |
| **OTA** | `scripts/ota_updater.py` | 8020 | Over-the-air updates |

## Agent Lifecycle

### 1. Initialization

```python
# Lazy loading pattern
_model = None

def get_model():
    global _model
    if _model is None:
        _model = load_model()  # Only loads once
    return _model
```

### 2. Health Check

Every agent implements `/health`:

```python
@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "agent": "vision",
        "model_loaded": _model is not None
    }
```

### 3. Status Endpoint

Detailed status via `/status`:

```python
@app.get("/status")
async def status():
    return {
        "agent": "vision",
        "version": "0.5.0",
        "model_path": os.environ.get("YOLO_MODEL_PATH"),
        "model_loaded": _model is not None,
        "gpu_available": torch.cuda.is_available()
    }
```

### 4. Processing

Each agent has domain-specific endpoints:

```python
# Vision
@app.post("/detect")
async def detect(file: UploadFile):
    model = get_model()
    results = model(image)
    return {"detections": results}

# Voice
@app.post("/transcribe")
async def transcribe(file: UploadFile):
    model = get_model()
    text = model.transcribe(audio)
    return {"text": text}
```

## Communication Patterns

### Direct API Call

```python
import httpx

async with httpx.AsyncClient() as client:
    response = await client.post(
        "http://localhost:8001/detect",
        files={"file": image_bytes}
    )
    detections = response.json()
```

### Redis Pub/Sub

```python
import redis

r = redis.Redis()

# Publish
r.publish("neurolinux:telemetry", json.dumps(data))

# Subscribe
pubsub = r.pubsub()
pubsub.subscribe("neurolinux:alerts")
for message in pubsub.listen():
    handle_alert(message)
```

### Kafka Streaming

```python
from aiokafka import AIOKafkaProducer, AIOKafkaConsumer

# Producer
producer = AIOKafkaProducer(bootstrap_servers='localhost:9092')
await producer.send('telemetry', json.dumps(data).encode())

# Consumer
consumer = AIOKafkaConsumer('telemetry', bootstrap_servers='localhost:9092')
async for msg in consumer:
    process(msg.value)
```

## Configuration

### Environment Variables

All agents use environment variables:

```bash
# Common
REDIS_HOST=localhost
REDIS_PORT=6379
KAFKA_BOOTSTRAP_SERVERS=localhost:9092
LOG_LEVEL=INFO

# Vision
YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt
PRELOAD_MODEL=false

# Voice
WHISPER_MODEL_SIZE=base
WHISPER_MODEL_PATH=/app/models/whisper

# Reasoning
LLM_MODEL_PATH=/app/models/llm
EMBEDDING_MODEL=all-MiniLM-L6-v2
OPENAI_API_KEY=sk-xxx
```

### Model Paths

Models are loaded from configurable paths:

```python
model_path = os.environ.get("YOLO_MODEL_PATH", "yolov8n.pt")
```

## Creating Custom Agents

### Template

```python
#!/usr/bin/env python3
"""Custom Agent Template"""

import os
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="My Custom Agent", version="0.5.0")

# Lazy model loading
_model = None

def get_model():
    global _model
    if _model is None:
        # Load your model here
        _model = load_my_model()
    return _model

@app.get("/health")
async def health():
    return {"status": "healthy", "agent": "custom"}

@app.get("/status")
async def status():
    return {
        "agent": "custom",
        "model_loaded": _model is not None
    }

@app.post("/process")
async def process(data: dict):
    model = get_model()
    result = model.predict(data)
    return {"result": result}

def main():
    import uvicorn
    port = int(os.environ.get("PORT", 8099))
    uvicorn.run(app, host="0.0.0.0", port=port)

if __name__ == "__main__":
    main()
```

### Dockerfile

```dockerfile
FROM neurolinux/core:latest

# Install additional dependencies
COPY requirements.txt /tmp/
RUN pip install -r /tmp/requirements.txt

# Copy agent code
COPY my_agent.py /app/

CMD ["python", "/app/my_agent.py"]
```

## Next Steps

- [Vision Agent](vision-agent.md)
- [Voice Agent](voice-agent.md)
- [Reasoning Agent](reasoning-agent.md)
- [ADAS Agent](adas-agent.md)
