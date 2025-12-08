# Docker Quick Start Guide

Get NeuroLinux running in 5 minutes.

## Prerequisites

- Docker 24.0+
- Docker Compose 2.0+
- 4GB+ RAM (8GB recommended)
- 20GB disk space

## Quick Start

### 1. Clone Repository

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux
```

### 2. Build Core Image

```bash
./docker/build-modular.sh core
```

### 3. Start Infrastructure

```bash
docker compose -f docker/docker-compose.modular.yml up -d redis kafka
```

### 4. Start Core

```bash
docker compose -f docker/docker-compose.modular.yml up -d core
```

### 5. Verify

```bash
curl http://localhost:8000/health
# {"status":"healthy","service":"core"}
```

## Adding Agents

### Vision Agent (Object Detection)

```bash
# Build image
./docker/build-modular.sh vision

# Download YOLO model
./scripts/download-models.sh vision --small

# Start
docker compose -f docker/docker-compose.modular.yml --profile vision up -d
```

### Voice Agent (Speech Recognition)

```bash
# Build image
./docker/build-modular.sh voice

# Download Whisper model
./scripts/download-models.sh voice --small

# Start
docker compose -f docker/docker-compose.modular.yml --profile voice up -d
```

### Reasoning Agent (LLM)

```bash
# Build image
./docker/build-modular.sh reasoning

# Download embedding model
./scripts/download-models.sh embeddings --small

# Start (requires OPENAI_API_KEY for cloud LLM)
OPENAI_API_KEY=sk-xxx docker compose -f docker/docker-compose.modular.yml --profile reasoning up -d
```

## All-in-One (Development)

```bash
# Build everything
./docker/build-modular.sh all

# Download all models
./scripts/download-models.sh all --small

# Start all services
docker compose -f docker/docker-compose.modular.yml --profile full up -d
```

## Environment Variables

Create `.env` file:

```bash
# Infrastructure
REDIS_HOST=redis
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# Vision
YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt

# Voice
WHISPER_MODEL_SIZE=base

# Reasoning
OPENAI_API_KEY=sk-your-key
EMBEDDING_MODEL=all-MiniLM-L6-v2

# Cloud (optional)
NIS_HUB_URL=https://hub.neurolinux.io
NIS_HUB_API_KEY=your-api-key
```

## Ports

| Service | Port | Description |
|---------|------|-------------|
| Core API | 8000 | Main gateway |
| Vision | 8001 | Object detection |
| Voice | 8002 | Speech recognition |
| Reasoning | 8003 | LLM inference |
| Redis | 6379 | Cache |
| Kafka | 9092 | Message broker |

## Health Checks

```bash
# Core
curl http://localhost:8000/health

# Vision
curl http://localhost:8001/health

# Voice
curl http://localhost:8002/health

# Reasoning
curl http://localhost:8003/health

# System status
curl http://localhost:8000/status
```

## Logs

```bash
# All services
docker compose -f docker/docker-compose.modular.yml logs -f

# Specific service
docker compose -f docker/docker-compose.modular.yml logs -f core

# Last 100 lines
docker compose -f docker/docker-compose.modular.yml logs --tail=100 vision
```

## Stop Services

```bash
# Stop all
docker compose -f docker/docker-compose.modular.yml down

# Stop and remove volumes
docker compose -f docker/docker-compose.modular.yml down -v
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker logs neurolinux-core

# Check if port is in use
lsof -i :8000
```

### Out of Memory

```bash
# Check memory usage
docker stats

# Use smaller models
WHISPER_MODEL_SIZE=tiny
```

### Model Not Found

```bash
# Verify model exists
ls -la models/vision/

# Re-download
./scripts/download-models.sh vision --small
```

## Next Steps

- [Raspberry Pi Deployment](raspberry-pi.md)
- [Jetson Deployment](jetson-orin.md)
- [Production Checklist](production.md)
