# Modular Docker Architecture

## Overview

NeuroLinux uses a modular Docker architecture to minimize deployment size and resource usage. Instead of a single monolithic 20GB image, we provide specialized images that can be combined as needed.

## Image Hierarchy

```text
┌─────────────────────────────────────────────────────────────┐
│                  neurolinux/core (~500MB)                   │
│  FastAPI • Redis Client • Kafka Client • Orchestration      │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        ▼                     ▼                     ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ vision (~3GB) │   │ voice (~4GB)  │   │reasoning(~5GB)│
│ YOLO/OpenCV   │   │ Whisper/TTS   │   │ Transformers  │
└───────────────┘   └───────────────┘   └───────────────┘
        │                     │                     │
        ▼                     ▼                     ▼
┌───────────────┐   ┌───────────────┐   ┌───────────────┐
│ /models/vision│   │/models/whisper│   │  /models/llm  │
│   (volume)    │   │   (volume)    │   │   (volume)    │
└───────────────┘   └───────────────┘   └───────────────┘
```

## Available Images

| Image | Size | Use Case | Base |
|-------|------|----------|------|
| `neurolinux/core` | ~500MB | API gateway, orchestration | python:3.11-slim |
| `neurolinux/vision` | ~3GB | Object detection (YOLO) | core |
| `neurolinux/voice` | ~4GB | Speech recognition (Whisper) | core |
| `neurolinux/reasoning` | ~5GB | LLM inference | core |
| `neurolinux/full` | ~12GB | All agents (dev only) | core |
| `neurolinux/jetson` | ~8GB | GPU-accelerated (Jetson) | l4t-pytorch |

## Dockerfile Locations

```text
docker/base/
├── Dockerfile.core        # Base image with FastAPI
├── Dockerfile.vision      # + YOLO, OpenCV
├── Dockerfile.voice       # + Whisper, audio libs
├── Dockerfile.reasoning   # + Transformers, LLM
├── Dockerfile.full        # All combined
└── Dockerfile.jetson      # NVIDIA Jetson optimized
```

## Requirements Files

Each image has its own requirements file to minimize dependencies:

```text
docker/requirements/
├── core.txt        # ~200MB installed
├── vision.txt      # ~2.5GB installed
├── voice.txt       # ~3GB installed
├── reasoning.txt   # ~4GB installed
├── full.txt        # ~10GB installed
└── jetson.txt      # GPU-optimized
```

### Core Requirements (`core.txt`)

```text
fastapi>=0.115.0
uvicorn[standard]>=0.30.0
pydantic>=2.9.0
aiohttp>=3.10.0
redis>=5.0.0
aiokafka>=0.11.0
prometheus-client>=0.21.0
```

### Vision Requirements (`vision.txt`)

```text
opencv-python-headless>=4.10.0
ultralytics>=8.3.0
pillow>=11.0.0
torch>=2.4.0  # CPU-only
torchvision>=0.19.0
```

### Voice Requirements (`voice.txt`)

```text
faster-whisper>=1.0.0
librosa>=0.10.0
soundfile>=0.12.0
torch>=2.4.0
torchaudio>=2.4.0
```

### Reasoning Requirements (`reasoning.txt`)

```text
transformers>=4.46.0
sentence-transformers>=3.2.0
chromadb>=0.5.0
openai>=1.50.0
langchain-core>=0.3.0
```

## Building Images

### Build Script

```bash
# Build core only (~500MB)
./docker/build-modular.sh core

# Build core + vision (~3GB)
./docker/build-modular.sh core vision

# Build all images
./docker/build-modular.sh all

# Build with no cache
./docker/build-modular.sh --no-cache core

# Build and push to registry
./docker/build-modular.sh --push core vision
```

### Manual Build

```bash
# Build core
docker build -f docker/base/Dockerfile.core -t neurolinux/core:latest .

# Build vision (requires core)
docker build -f docker/base/Dockerfile.vision -t neurolinux/vision:latest .
```

## Model Caching

Models are NOT baked into images. They're mounted as volumes at runtime.

### Download Models

```bash
# Download YOLO models (~50MB)
./scripts/download-models.sh vision --small

# Download Whisper models (~500MB)
./scripts/download-models.sh voice --small

# Download embedding models (~90MB)
./scripts/download-models.sh embeddings --small
```

### Model Directories

```text
models/
├── vision/
│   └── yolov8n.pt          # YOLO nano model
├── whisper/
│   └── base/               # Whisper base model
├── llm/
│   └── (mounted from HuggingFace)
├── embeddings/
│   └── all-MiniLM-L6-v2/   # Sentence transformer
└── huggingface/
    └── (HF cache)
```

## Docker Compose

### Profile-Based Deployment

```yaml
# docker/docker-compose.modular.yml

services:
  core:
    image: neurolinux/core:latest
    ports:
      - "8000:8000"
    # Always runs

  vision:
    image: neurolinux/vision:latest
    profiles: ["vision", "full"]
    ports:
      - "8001:8001"
    volumes:
      - ./models/vision:/app/models/vision:ro

  voice:
    image: neurolinux/voice:latest
    profiles: ["voice", "full"]
    ports:
      - "8002:8002"
    volumes:
      - ./models/whisper:/app/models/whisper:ro

  reasoning:
    image: neurolinux/reasoning:latest
    profiles: ["reasoning", "full"]
    ports:
      - "8003:8003"
    volumes:
      - ./models/llm:/app/models/llm:ro
```

### Usage

```bash
# Core only
docker compose -f docker/docker-compose.modular.yml up core

# Core + Vision
docker compose -f docker/docker-compose.modular.yml --profile vision up

# Core + Voice
docker compose -f docker/docker-compose.modular.yml --profile voice up

# All agents
docker compose -f docker/docker-compose.modular.yml --profile full up
```

## Resource Limits

Each agent has memory limits to prevent OOM on constrained devices:

```yaml
services:
  vision:
    deploy:
      resources:
        limits:
          memory: 2G

  voice:
    deploy:
      resources:
        limits:
          memory: 4G

  reasoning:
    deploy:
      resources:
        limits:
          memory: 8G
```

## Raspberry Pi 5 Deployment

For a 2GB Pi, deploy only what you need:

```bash
# Minimal: Core only (~200MB RAM)
docker compose -f docker/docker-compose.modular.yml up core

# Vision: Core + YOLO (~1.5GB RAM)
docker compose -f docker/docker-compose.modular.yml --profile vision up

# Voice: Core + Whisper tiny (~1GB RAM)
./scripts/download-models.sh voice --small
docker compose -f docker/docker-compose.modular.yml --profile voice up
```

## Jetson Deployment

For GPU-accelerated inference:

```bash
# Build Jetson image
docker build -f docker/base/Dockerfile.jetson -t neurolinux/jetson:latest .

# Run with NVIDIA runtime
docker run --runtime nvidia --gpus all \
  -e NVIDIA_VISIBLE_DEVICES=all \
  neurolinux/jetson:latest
```

## Size Comparison

| Approach | Size | RAM Usage | Build Time |
|----------|------|-----------|------------|
| Monolithic (old) | ~20GB | ~4GB | ~30 min |
| Core only | ~500MB | ~200MB | ~2 min |
| Core + Vision | ~3GB | ~1.5GB | ~10 min |
| Core + Voice | ~4GB | ~1GB | ~12 min |
| Core + Reasoning | ~5GB | ~2GB | ~15 min |
| Full (dev) | ~12GB | ~4GB | ~25 min |

## Best Practices

1. **Start with Core** - Add agents only as needed
2. **Use Volumes** - Never bake models into images
3. **Set Memory Limits** - Prevent OOM crashes
4. **Use CPU PyTorch** - Saves ~3GB vs CUDA on edge devices
5. **Profile Selection** - Use compose profiles for flexibility
6. **Multi-stage Builds** - Keep final images small

## Troubleshooting

### Image Too Large

```bash
# Check what's taking space
docker history neurolinux/vision:latest

# Use dive to analyze
dive neurolinux/vision:latest
```

### Out of Memory

```bash
# Check container memory
docker stats

# Reduce model size
WHISPER_MODEL_SIZE=tiny  # Instead of base/small
```

### Slow Builds

```bash
# Use BuildKit
DOCKER_BUILDKIT=1 docker build ...

# Use build cache
docker build --cache-from neurolinux/core:latest ...
```
