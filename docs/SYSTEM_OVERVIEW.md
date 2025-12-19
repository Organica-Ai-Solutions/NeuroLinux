# NeuroLinux System Overview

**Version:** 0.5.3-alpha  
**Last Updated:** December 17, 2025  
**NIS Protocol:** v4.0.1

---

## 🎯 What is NeuroLinux?

NeuroLinux is an **Agentic AI Operating Layer** for Linux-based edge systems. It turns edge devices (Raspberry Pi 5, Jetson, etc.) into AI-operable systems where cognition is a first-class runtime.

**The honest elevator pitch:**
> Linux runs the machine. NeuroLinux runs *why* the machine does things.

---

## 📁 Project Structure

```
NeuroLinux/
├── phase0-foundation/          # NIS Protocol v4.0 (AI backend)
│   └── nis_protocol/           # 240+ API endpoints, 25 route modules
│       ├── main.py             # FastAPI application
│       ├── routes/             # 25 modular route files
│       └── src/                # Core services (symlink to nis-integration)
│
├── phase1-runtime/             # OS Build System
│   ├── meta-neurolinux/        # Yocto layers
│   └── meta-neurolinux-distributed/  # Distributed components
│
├── phase2-neurokernel/         # Rust Agent Manager
│   ├── src/                    # Rust source code
│   │   ├── main.rs             # Entry point
│   │   ├── agent_manager.rs    # Process lifecycle
│   │   ├── scheduler.rs        # Resource allocation
│   │   ├── hal.rs              # Hardware abstraction
│   │   └── ipc/                # ZeroMQ, shared memory
│   └── agents/                 # Python cognitive agents
│       ├── base_agent.py       # Agent base class
│       ├── zmq_bridge.py       # ZMQ↔HTTP bridge
│       ├── vision/             # Vision agent
│       ├── memory/             # Memory agent
│       ├── reasoning/          # Reasoning agent
│       ├── emotion/            # Emotion agent
│       └── action/             # Action agent
│
├── phase3-system/              # System Tools
│   ├── neuroctl/               # CLI control tool
│   ├── first-contact/          # Initial setup wizard
│   └── systemd-services/       # Service definitions
│
├── phase4-distributed/         # Distributed Components
│   ├── neurohub-ui/            # Next.js Web Dashboard
│   │   └── src/app/            # Pages: agents, camera, can, chat, etc.
│   ├── nis-integration/        # Full NIS Protocol source
│   │   └── src/
│   │       ├── core/           # Orchestrator, state, pipeline
│   │       ├── services/       # Consciousness, cognitive, voice
│   │       └── agents/         # 101 agent implementations
│   ├── neurogrid/              # Mesh networking
│   ├── neurohub/               # Cloud controller
│   └── neurostore/             # Package registry
│
├── neurolinux-os/              # Buildroot OS Image
│   ├── buildroot/
│   │   └── board/neurolinux/overlay/opt/neurolinux/
│   │       ├── neurolinux_core.py      # Main API (76KB)
│   │       ├── cognitive_service.py    # 9 AI capabilities (84KB)
│   │       ├── vision_service.py       # YOLO detection (45KB)
│   │       ├── voice_service.py        # TTS/STT (16KB)
│   │       ├── federation_service.py   # mDNS discovery (24KB)
│   │       └── ...                     # 20+ service files
│   └── arduino/                # CAN bridge firmware
│
├── deployments/                # Deployment Profiles
│   ├── drone/                  # UAV/swarm
│   ├── automotive/             # OBD-II, ADAS, fleet
│   ├── smart-city/             # Traffic, sensors
│   └── droid/                  # Humanoid robot
│
├── scripts/                    # Utility scripts
├── docker/                     # Docker configurations
└── docs/                       # Documentation
```

---

## 🏗️ Service Architecture

### Running Services on Raspberry Pi 5

| Service | Port | Location | Purpose |
|---------|------|----------|---------|
| **neurolinux-core** | 8080 | `/opt/neurolinux/neurolinux_core.py` | Hardware APIs, AgenticOS |
| **NIS Protocol** | 8000 | Docker container | AI/ML APIs (240+ endpoints) |
| **neurolinux-agent** | 8001 | Docker | Agent worker |
| **MCP Server** | 8090 | `/opt/neurolinux/mcp_server.py` | Model Context Protocol |
| **BitNet Service** | 8091 | `/opt/neurolinux/bitnet_service.py` | Local LLM inference |
| **NeuroHub UI** | 3000 | Next.js | Web dashboard |
| **NeuroKernel** | 5559/5560 | `/usr/local/bin/neurokernel` | Rust agent manager |
| **ZMQ Bridge** | 5559-5561 | `/usr/lib/neurolinux/agents/zmq_bridge.py` | ZMQ↔HTTP bridge |
| **Redis** | 6379 | Docker | Cache |
| **Kafka** | 9092 | Docker | Message broker |

---

## 📊 Data Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NEUROLINUX DATA FLOW                                 │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐                                                           │
│  │  NeuroHub UI │─────────────────┐                                         │
│  │   (3000)     │                 │                                         │
│  └──────────────┘                 ▼                                         │
│                           ┌──────────────┐                                  │
│                           │ neurolinux-  │──────┐                           │
│                           │   core       │      │                           │
│                           │   (8080)     │      │ Proxy AI calls            │
│                           └──────┬───────┘      │                           │
│                                  │              ▼                           │
│         Hardware APIs            │      ┌──────────────┐                    │
│         /v4/can/*               │      │ NIS Protocol │                    │
│         /v4/camera/*            │      │   (8000)     │                    │
│         /v4/gpio/*              │      │  AI/ML APIs  │                    │
│                                  │      └──────┬───────┘                    │
│                                  │             │                            │
│                                  ▼             ▼                            │
│                           ┌──────────────────────────┐                      │
│                           │      NeuroKernel         │                      │
│                           │     (5559/5560)          │                      │
│                           │   Rust Agent Manager     │                      │
│                           └──────────┬───────────────┘                      │
│                                      │                                      │
│                           ┌──────────┴───────────┐                          │
│                           │     ZMQ Bridge       │                          │
│                           │    (5559-5561)       │                          │
│                           └──────────┬───────────┘                          │
│                                      │                                      │
│         ┌────────────────────────────┼────────────────────────────┐        │
│         │                            │                            │        │
│         ▼                            ▼                            ▼        │
│  ┌────────────┐              ┌────────────┐              ┌────────────┐    │
│  │   Vision   │              │  Reasoning │              │   Action   │    │
│  │   Agent    │              │   Agent    │              │   Agent    │    │
│  └────────────┘              └────────────┘              └────────────┘    │
│  ┌────────────┐              ┌────────────┐                                │
│  │   Memory   │              │  Emotion   │                                │
│  │   Agent    │              │   Agent    │                                │
│  └────────────┘              └────────────┘                                │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                        HARDWARE LAYER                                 │  │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │  │
│  │  │ Camera  │  │ CAN Bus │  │  GPIO   │  │  I2C    │  │  SPI    │    │  │
│  │  │(IMX708) │  │(Arduino)│  │         │  │         │  │         │    │  │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🔌 API Routing

### Hardware APIs → Port 8080 (neurolinux-core)
```
/health                    # Health check
/v4/can/status            # CAN bus status
/v4/can/connect           # Connect to CAN
/v4/can/disconnect        # Disconnect from CAN
/v4/can/send              # Send CAN message
/v4/can/messages          # Get CAN messages
/v4/camera/status         # Camera status
/v4/camera/snapshot       # Capture image
/v4/camera/stream         # MJPEG stream
/v4/system/metrics        # CPU/Memory/Temp
/v4/agents                # List agents
/v4/devices               # List devices
```

### AI/ML APIs → Port 8000 (NIS Protocol)
```
/chat/simple              # Simple chat
/chat/agentic             # Agentic chat
/v4/consciousness/*       # 28 consciousness endpoints
/voice/*                  # TTS/STT (7 endpoints)
/robotics/*               # FK/IK calculations
/memory/*                 # Memory management
/research/*               # Deep research
/reasoning/*              # Collaborative reasoning
/vision/analyze           # Image analysis
/unified/*                # Unified pipeline
```

---

## 🧠 Cognitive Agents

### Agent Architecture (Brain-Inspired)

| Agent | Biological Analog | Domain | File |
|-------|-------------------|--------|------|
| **Vision** | Sensory cortex | Camera, object detection | `vision_agent.py` |
| **Memory** | Hippocampus | Working/episodic memory | `memory_agent.py` |
| **Reasoning** | Prefrontal cortex | Planning, decisions | `reasoning_agent.py` |
| **Emotion** | Limbic system | Affective computing | `emotion_agent.py` |
| **Action** | Motor cortex | CAN bus, motor control | `action_agent.py` |

### Agent Communication
- **ZeroMQ PUB/SUB** (5559/5560): Event-based async messaging
- **HTTP to NIS Protocol** (8000): AI/ML inference
- **HTTP to neurolinux-core** (8080): Hardware access

---

## 🚀 Deployment Profiles

### Drone (`/deployments/drone/`)
- CAN flight control (250Hz loop)
- Swarm coordination
- Obstacle avoidance

### Automotive (`/deployments/automotive/`)
- OBD-II diagnostics
- ADAS (Advanced Driver Assistance)
- Fleet management
- Predictive maintenance
- Voice commands

### Smart City (`/deployments/smart-city/`)
- Traffic monitoring
- Environmental sensors

### Droid (`/deployments/droid/`)
- Humanoid robot control
- Full-body kinematics

---

## 🛠️ Build & Run

### Build OS Image
```bash
./build-neurolinux.sh --machine raspberrypi5
# or with Docker
./neurolinux-os/docker-build.sh
```

### Run NeuroHub UI (Development)
```bash
cd phase4-distributed/neurohub-ui
npm install && npm run dev
```

### Deploy to Pi
```bash
./scripts/deploy-to-pi.sh
```

### Start Services on Pi
```bash
sudo systemctl start neurolinux-core
sudo systemctl start neurokernel-bridge
docker-compose -f docker-compose-infra.yml up -d
```

---

## 📚 Key Files Reference

### Runtime Services (`/opt/neurolinux/`)
| File | Size | Purpose |
|------|------|---------|
| `neurolinux_core.py` | 76KB | Main API, safety, audit |
| `cognitive_service.py` | 84KB | 9 AI capabilities |
| `vision_service.py` | 45KB | YOLO detection |
| `voice_service.py` | 16KB | TTS/STT |
| `federation_service.py` | 24KB | mDNS discovery |
| `key_manager.py` | 25KB | LLM key management |
| `neurostore_service.py` | 55KB | Package management |

### NIS Protocol Routes (`/routes/`)
| File | Endpoints | Purpose |
|------|-----------|---------|
| `consciousness.py` | 28 | Consciousness system |
| `robotics.py` | 15 | FK/IK, motor control |
| `voice.py` | 7 | TTS/STT |
| `vision.py` | 10 | Image analysis |
| `system.py` | 20 | System management |
| `chat.py` | 9 | Chat endpoints |

---

## 🔐 Safety Features

### Command Safety Levels
| Level | Commands | Description |
|-------|----------|-------------|
| 🟢 **Safe** | `system status`, `list services` | Read-only |
| 🟡 **Privileged** | `restart <service>`, OTA | Mutates state |
| 🔴 **Hardware** | CAN send, motor commands | Direct hardware |
| ⚫ **Critical** | Reboot, shutdown | System-level |

### Audit Logging
- All commands logged with causality tracking
- Explainability hooks for AI decisions
- Log file: `/var/log/neurolinux/audit.jsonl`

---

*Generated: December 17, 2025*
