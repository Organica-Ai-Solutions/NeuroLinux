# NeuroLinux Modular Docker Images

## Size Comparison

| Image | Size | Use Case |
|-------|------|----------|
| **Monolithic (old)** | ~20GB | ❌ Don't use |
| `neurolinux/core` | ~500MB | API gateway, orchestration |
| `neurolinux/vision` | ~3GB | Object detection (YOLO) |
| `neurolinux/voice` | ~4GB | Speech recognition (Whisper) |
| `neurolinux/reasoning` | ~5GB | LLM inference |
| `neurolinux/full` | ~12GB | Development/testing only |

## Quick Start

### 1. Build Images

```bash
# Build core only (minimal)
./docker/build-modular.sh core

# Build core + vision
./docker/build-modular.sh core vision

# Build everything
./docker/build-modular.sh all
```

### 2. Download Models (Mounted as Volumes)

```bash
# Download YOLO models (~50MB)
./scripts/download-models.sh vision

# Download Whisper models (~500MB)
./scripts/download-models.sh voice --small

# Download embedding models (~90MB)
./scripts/download-models.sh embeddings --small
```

### 3. Deploy

```bash
# Core only (API + orchestration)
docker compose -f docker/docker-compose.modular.yml up core

# Core + Vision agent
docker compose -f docker/docker-compose.modular.yml --profile vision up

# Core + Voice agent  
docker compose -f docker/docker-compose.modular.yml --profile voice up

# All agents
docker compose -f docker/docker-compose.modular.yml --profile full up
```

## Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                    neurolinux/core (~500MB)                 │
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

## Raspberry Pi 5 Deployment

For a 2GB Pi, deploy only what you need:

```bash
# Minimal: Core only
docker compose -f docker/docker-compose.modular.yml up core
# RAM: ~200MB

# Vision: Core + YOLO
docker compose -f docker/docker-compose.modular.yml --profile vision up
# RAM: ~1.5GB

# Voice: Core + Whisper (tiny model)
./scripts/download-models.sh voice --small
docker compose -f docker/docker-compose.modular.yml --profile voice up
# RAM: ~1GB
```

## Key Benefits

1. **Lazy Loading** - Only install dependencies for agents you deploy
2. **Model Caching** - Models mounted as volumes, not baked into images
3. **Faster Builds** - Rebuild only changed agent images
4. **Lower Memory** - Each agent runs in isolated container with limits
5. **Horizontal Scaling** - Scale individual agents independently
