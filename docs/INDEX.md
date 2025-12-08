# NeuroLinux Documentation Index

**Version:** 0.5.0-alpha  
**Last Updated:** December 8, 2025

---

## Quick Navigation

| Section | Description |
|---------|-------------|
| [Architecture](architecture/) | System design and component overview |
| [Deployment](deployment/) | Docker, Pi, Jetson deployment guides |
| [Agents](agents/) | AI agent documentation |
| [API Reference](api/) | REST API documentation |
| [Guides](guides/) | How-to guides and tutorials |

---

## What's New (Dec 8, 2025)

### Modular Docker Architecture

- Reduced image size from 20GB to 500MB (core)
- Separate images for vision, voice, reasoning agents
- Model caching via volumes

### Automotive Features

- **ADAS Agent** - Lane departure, collision warning, pedestrian detection
- **Fleet Manager** - Multi-vehicle tracking and management
- **Predictive Maintenance** - Oil life, brake wear, battery health
- **LTE Agent** - 4G connectivity with offline queue

### Platform Support

- **Jetson Orin Nano** - GPU-accelerated edge AI
- **Power Management** - UPS HAT integration
- **OTA Updates** - Atomic updates with rollback

### Mobile App

- React Native/Expo app for iOS/Android
- Real-time telemetry dashboard
- GPS tracking and alerts

---

## Documentation Structure

```
docs/
├── INDEX.md                    # This file
├── README.md                   # Original documentation index
├── architecture/
│   ├── overview.md             # System architecture
│   ├── modular-docker.md       # Docker image architecture
│   └── data-flow.md            # Data flow diagrams
├── deployment/
│   ├── docker-quickstart.md    # Quick Docker setup
│   ├── raspberry-pi.md         # Pi 5 deployment
│   ├── jetson-orin.md          # Jetson deployment
│   └── production.md           # Production checklist
├── agents/
│   ├── overview.md             # Agent architecture
│   ├── vision-agent.md         # YOLO object detection
│   ├── voice-agent.md          # Whisper STT
│   ├── reasoning-agent.md      # LLM inference
│   ├── adas-agent.md           # Driver assistance
│   ├── obd2-agent.md           # Vehicle telemetry
│   ├── gps-agent.md            # Location tracking
│   ├── lte-agent.md            # Cellular connectivity
│   └── fleet-manager.md        # Fleet management
├── api/
│   ├── core-api.md             # Core gateway API
│   ├── vision-api.md           # Vision endpoints
│   ├── voice-api.md            # Voice endpoints
│   ├── reasoning-api.md        # LLM endpoints
│   └── fleet-api.md            # Fleet management API
├── guides/
│   ├── getting-started.md      # First steps
│   ├── building-agents.md      # Custom agent development
│   ├── can-bus-setup.md        # CAN/OBD-II setup
│   └── mobile-app.md           # Mobile app setup
└── ENCLOSURE_DESIGN.md         # Hardware enclosure specs
```
