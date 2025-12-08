# NeuroLinux System Architecture

## Overview

NeuroLinux is an edge AI runtime designed to deploy NIS Protocol agents on embedded hardware. The architecture follows a modular, microservices-based design optimized for resource-constrained devices.

## Core Principles

1. **Modularity** - Each component can be deployed independently
2. **Hardware Agnostic** - 90%+ code runs on any platform
3. **Lazy Loading** - Heavy dependencies loaded only when needed
4. **Graceful Degradation** - System continues with reduced functionality if components fail

## System Layers

```text
┌─────────────────────────────────────────────────────────────────┐
│                      Applications Layer                          │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │
│  │  ADAS   │ │  Fleet  │ │  Voice  │ │ Vision  │ │Reasoning│   │
│  │  Agent  │ │ Manager │ │  Agent  │ │  Agent  │ │  Agent  │   │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                      Core Services Layer                         │
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐   │
│  │   API Gateway   │ │  Message Broker │ │   Data Store    │   │
│  │   (FastAPI)     │ │    (Kafka)      │ │    (Redis)      │   │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                      Platform Layer                              │
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐   │
│  │  Docker Runtime │ │  NeuroKernel    │ │  Hardware BSP   │   │
│  │                 │ │  (Rust)         │ │  (Pi/Jetson)    │   │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘   │
├─────────────────────────────────────────────────────────────────┤
│                      Hardware Layer                              │
│  ┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐   │
│  │  Raspberry Pi 5 │ │ Jetson Orin Nano│ │    x86-64       │   │
│  │  (Primary)      │ │ (GPU/Industrial)│ │  (Enterprise)   │   │
│  └─────────────────┘ └─────────────────┘ └─────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Component Overview

### Core Gateway (`src/main.py`)

The API gateway that routes requests to appropriate agents.

- **Port:** 8000
- **Endpoints:** `/health`, `/status`, `/agent/{name}/{path}`
- **Role:** Request routing, health aggregation, CORS handling

### AI Agents

| Agent | Port | Purpose | Dependencies |
|-------|------|---------|--------------|
| Vision | 8001 | Object detection | YOLO, OpenCV |
| Voice | 8002 | Speech recognition | Whisper |
| Reasoning | 8003 | LLM inference | Transformers |
| ADAS | 8011 | Driver assistance | Vision + OBD |
| Fleet | 8012 | Vehicle management | Redis, API |

### Infrastructure

| Service | Port | Purpose |
|---------|------|---------|
| Redis | 6379 | Caching, pub/sub |
| Kafka | 9092 | Message streaming |
| Prometheus | 9090 | Metrics collection |

## Data Flow

### Telemetry Pipeline

```text
Vehicle Sensors → OBD-II Agent → Kafka → Redis → Dashboard
                      ↓
              Predictive Maintenance
                      ↓
                Fleet Manager → Cloud (LTE)
```

### Vision Pipeline

```text
Camera → Vision Agent → YOLO → Detections
              ↓
         ADAS Agent → Alerts → Dashboard/Audio
```

### Voice Pipeline

```text
Microphone → Voice Agent → Whisper → Text
                  ↓
           Reasoning Agent → Response → TTS → Speaker
```

## Deployment Models

### Standalone (Single Device)

All components run on one device (Pi 5 or Jetson).

```text
┌─────────────────────────────────┐
│         Single Device           │
│  ┌─────┐ ┌─────┐ ┌─────┐       │
│  │Core │ │Redis│ │Kafka│       │
│  └─────┘ └─────┘ └─────┘       │
│  ┌─────┐ ┌─────┐ ┌─────┐       │
│  │Vision│ │Voice│ │ADAS │       │
│  └─────┘ └─────┘ └─────┘       │
└─────────────────────────────────┘
```

### Distributed (Fleet)

Multiple vehicles connected to central hub.

```text
┌─────────────┐     ┌─────────────┐
│  Vehicle 1  │     │  Vehicle 2  │
│  (Pi + LTE) │     │  (Pi + LTE) │
└──────┬──────┘     └──────┬──────┘
       │                   │
       └─────────┬─────────┘
                 │
         ┌───────▼───────┐
         │   NIS Hub     │
         │   (Cloud)     │
         └───────┬───────┘
                 │
         ┌───────▼───────┐
         │ Fleet Manager │
         │  Dashboard    │
         └───────────────┘
```

## Security Model

### Authentication

- JWT tokens for API access
- Device certificates for fleet registration
- API keys for cloud sync

### Network Security

- All internal communication over localhost
- External APIs require authentication
- TLS for cloud connections

### Data Protection

- Sensitive data encrypted at rest
- Telemetry anonymization options
- GDPR compliance features

## Resource Requirements

### Raspberry Pi 5 (2GB)

| Component | RAM | CPU | Notes |
|-----------|-----|-----|-------|
| Core | 50MB | 5% | Always running |
| Redis | 100MB | 2% | Always running |
| Vision | 1.5GB | 80% | On demand |
| Voice | 800MB | 60% | On demand |

### Jetson Orin Nano (8GB)

| Component | RAM | GPU | Notes |
|-----------|-----|-----|-------|
| Core | 100MB | 0% | Always running |
| Vision | 2GB | 50% | GPU accelerated |
| Reasoning | 4GB | 80% | Local LLM |

## Configuration

All components are configured via environment variables:

```bash
# Core
REDIS_HOST=localhost
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# Agents
YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt
WHISPER_MODEL_SIZE=base
LLM_MODEL_PATH=/app/models/llm

# Cloud
NIS_HUB_URL=https://hub.neurolinux.io
NIS_HUB_API_KEY=your-api-key
```

## Next Steps

- [Modular Docker Architecture](modular-docker.md)
- [Deployment Guide](../deployment/docker-quickstart.md)
- [Agent Development](../guides/building-agents.md)
