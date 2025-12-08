# Getting Started with NeuroLinux

This guide will help you get NeuroLinux running in under 10 minutes.

## What is NeuroLinux?

NeuroLinux is an edge AI runtime for deploying NIS Protocol agents on embedded hardware like Raspberry Pi and NVIDIA Jetson. It provides:

- **Modular AI Agents** - Vision, voice, reasoning capabilities
- **Automotive Features** - OBD-II, ADAS, fleet management
- **Edge Optimized** - Runs on 2GB RAM devices
- **Cloud Connected** - LTE sync, OTA updates

## Quick Start

### Option 1: Docker (Recommended)

```bash
# Clone repository
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux

# Build core image
./docker/build-modular.sh core

# Start services
docker compose -f docker/docker-compose.modular.yml up -d redis core

# Verify
curl http://localhost:8000/health
```

### Option 2: Local Development

```bash
# Clone repository
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r docker/requirements/core.txt

# Start Redis (required)
docker run -d --name redis -p 6379:6379 redis:7-alpine

# Run core
python -m uvicorn src.main:app --host 0.0.0.0 --port 8000
```

## Adding AI Capabilities

### Vision (Object Detection)

```bash
# Build vision image
./docker/build-modular.sh vision

# Download YOLO model
./scripts/download-models.sh vision --small

# Start vision agent
docker compose -f docker/docker-compose.modular.yml --profile vision up -d

# Test
curl -X POST http://localhost:8001/detect -F "file=@photo.jpg"
```

### Voice (Speech Recognition)

```bash
# Build voice image
./docker/build-modular.sh voice

# Download Whisper model
./scripts/download-models.sh voice --small

# Start voice agent
docker compose -f docker/docker-compose.modular.yml --profile voice up -d

# Test
curl -X POST http://localhost:8002/transcribe -F "file=@audio.wav"
```

### Reasoning (LLM)

```bash
# Build reasoning image
./docker/build-modular.sh reasoning

# Set OpenAI API key (for cloud LLM)
export OPENAI_API_KEY=sk-your-key

# Start reasoning agent
docker compose -f docker/docker-compose.modular.yml --profile reasoning up -d

# Test
curl -X POST http://localhost:8003/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is machine learning?"}'
```

## Project Structure

```text
NeuroLinux/
├── src/                    # Core source code
│   ├── main.py             # API gateway
│   └── agents/             # AI agents
│       ├── vision_agent.py
│       ├── voice_agent.py
│       └── reasoning_agent.py
├── docker/                 # Docker configuration
│   ├── base/               # Dockerfiles
│   ├── requirements/       # Python dependencies
│   └── docker-compose.modular.yml
├── deployments/            # Platform-specific deployments
│   └── automotive/         # NIS Car agents
├── scripts/                # Utility scripts
├── models/                 # AI models (gitignored)
├── config/                 # Configuration files
└── docs/                   # Documentation
```

## Configuration

### Environment Variables

Create a `.env` file:

```bash
# Infrastructure
REDIS_HOST=localhost
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# Vision
YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt

# Voice
WHISPER_MODEL_SIZE=base

# Reasoning
OPENAI_API_KEY=sk-your-key

# Cloud (optional)
NIS_HUB_URL=https://hub.neurolinux.io
```

### Model Sizes

Choose models based on your hardware:

| Hardware | Vision | Voice | Notes |
|----------|--------|-------|-------|
| Pi 5 (2GB) | yolov8n | tiny | Minimal config |
| Pi 5 (4GB) | yolov8n | base | Recommended |
| Pi 5 (8GB) | yolov8s | small | Full features |
| Jetson | yolov8m | medium | GPU accelerated |

## Verify Installation

```bash
# Check all services
curl http://localhost:8000/status

# Expected output:
{
  "core": "healthy",
  "agents": {
    "vision": {"status": "healthy"},
    "voice": {"status": "healthy"},
    "reasoning": {"status": "healthy"}
  }
}
```

## Common Issues

### Port Already in Use

```bash
# Find process using port
lsof -i :8000

# Kill it
kill -9 <PID>
```

### Out of Memory

```bash
# Use smaller models
export WHISPER_MODEL_SIZE=tiny
export YOLO_MODEL_PATH=yolov8n.pt

# Or add swap
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
```

### Docker Not Running

```bash
# Start Docker
sudo systemctl start docker

# Or on Mac
open -a Docker
```

## Next Steps

- [Docker Deployment Guide](../deployment/docker-quickstart.md)
- [Raspberry Pi Setup](../deployment/raspberry-pi.md)
- [Agent Development](building-agents.md)
- [Automotive Features](can-bus-setup.md)

## Getting Help

- **GitHub Issues:** [Report bugs](https://github.com/Organica-Ai-Solutions/NeuroLinux/issues)
- **Documentation:** [Full docs](../README.md)
