# NeuroLinux

> **An Agentic AI Operating Layer for Linux-Based Edge Systems** — A neuro-inspired, AI-native control plane built on NIS Protocol v4.0 for edge robotics, advanced edge AI computing, and autonomous AI systems.

[![Version](https://img.shields.io/badge/version-0.8.3-blue.svg)](https://github.com/Organica-Ai-Solutions/NeuroLinux)
[![NIS Protocol](https://img.shields.io/badge/NIS%20Protocol-v4.1-green.svg)](https://github.com/Organica-Ai-Solutions/NIS_Protocol)
[![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%205-red.svg)](https://www.raspberrypi.com/products/raspberry-pi-5/)

## 🎯 Vision

NeuroLinux turns Linux-based edge devices into **AI-operable systems**, where cognition is a first-class runtime, not an add-on. Control your entire system with natural language, powered by real AI (Anthropic Claude, OpenAI, Google, and more via NIS Protocol).

## 📖 What This Is / What This Is Not

### ✅ What NeuroLinux IS

| Capability | Description |
|------------|-------------|
| **Agentic Control Plane** | Natural language → system action with accountability |
| **System Supervisor** | AI-native init system that understands *why* things happen |
| **Multi-Agent Runtime** | 5 specialized agents with bounded domains |
| **Hardware Abstraction** | Unified interface to CAN bus, cameras, sensors |
| **Intent → Action Bridge** | Operator expresses intent, system executes safely |

### ❌ What NeuroLinux is NOT

| Not This | Explanation |
|----------|-------------|
| A replacement kernel | We build *on* Linux, not *instead of* it |
| A ROS2 competitor | ROS2 handles control loops; we handle cognition |
| AGI or consciousness | Just systems getting incrementally more capable |
| Magic | Every action has a trace, every decision has a rationale |

**The honest elevator pitch:**
> Linux runs the machine. NeuroLinux runs *why* the machine does things.

## ✨ Features

- 🧠 **Agentic AI Control** - Natural language system commands ("restart docker", "show cpu usage")
- 🤖 **5 AI Agents** - CAN Bus, Camera, Robotics, Vision, Data Collector
- 📊 **Real-time Dashboard** - NeuroHub web UI on port 8080 (bundled with image) or 3000 (dev mode)
- 🔧 **Terminal Panel** - Native curses UI with AI chat
- 🚗 **CAN Bus Support** - Arduino MCP2515 integration
- 📷 **Camera Integration** - Pi Camera 3 with vision AI
- 🔄 **Autonomous Tasks** - Background AI operations
- 📦 **OTA Updates** - Over-the-air update system
- 🧬 **Advanced AI Service** - 9 advanced capabilities (physics validation, path planning, simulation, etc.)
- 🔐 **Hybrid Key Management** - Local + cloud LLM API key management
- 🌐 **Mesh Networking** - UDP multicast peer discovery and leader election
- 🚁 **Deployment Profiles** - Drone, Automotive, Smart City, Droid configurations

## 🚀 Quick Start

> 📦 **What hardware do I need?** See [HARDWARE.md](HARDWARE.md) for the bill-of-materials (~$130 minimum, ~$260 for the full Cosmos Cookoff rig). Or try [Simulator Mode](HARDWARE.md#simulator-mode-no-hardware) first — no hardware required.

### For Raspberry Pi 5

```bash
# 1. Download the latest .img.xz from
#    https://github.com/Organica-Ai-Solutions/NeuroLinux/releases/latest
# 2. Flash with Raspberry Pi Imager → "Use Custom"

# 3. SSH into your Pi
ssh neurolinux@neurolinux.local   # password: neurolinux

# 4. Access the dashboard
open http://neurolinux.local:3000

# 5. Try the AI terminal (NIS Protocol on port 8000)
curl -X POST 'http://neurolinux.local:8000/chat' \
  -H "Content-Type: application/json" \
  -d '{"message":"system status"}'
```

### For Development

```bash
# Clone the repo
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux

# Start the NeuroHub UI locally
cd phase4-distributed/neurohub-ui
npm install && npm run dev
```

## 📋 Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                    NeuroLinux Stack                         │
├─────────────────────────────────────────────────────────────┤
│  NeuroHub UI (Next.js)                Port 3000            │
│  Pi Agent (xArm/camera/system API)    Port 8085            │
│  NIS Protocol v4.1                    Port 8000            │
│  Cosmos Agent                         Port 8009            │
│  Legacy Core API                      Port 8080            │
├─────────────────────────────────────────────────────────────┤
│  Agents: Cosmos | Camera | xArm | Vision | Voice | Cookoff │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure: Redis | Kafka | Docker | Ollama (local)   │
├─────────────────────────────────────────────────────────────┤
│  Hardware: Raspberry Pi 5 | Hiwonder xArm 1S | USB Camera  │
└─────────────────────────────────────────────────────────────┘
```

### Component Responsibilities

| Layer | Role |
|-------|------|
| **NeuroLinux Core** | Privileged mediation layer between Linux system resources and NIS Protocol's cognitive agents |
| **NIS Protocol** | Orchestrates cognition, routes intent to agents, maintains context and history |
| **Agents** | Bounded-domain executors (each agent has a narrow worldview, reports up, asks permission to cross domains) |
| **Infrastructure** | Message transport (Kafka), state (Redis), containerization (Docker) |

### Agent Architecture (Neuro-Inspired)

| Agent | Biological Analog | Domain |
|-------|-------------------|--------|
| CAN Bus | Peripheral nervous system | Vehicle/robot communication |
| Camera | Sensory cortex | Visual input processing |
| Vision | Visual processing | Object detection, scene understanding |
| Robotics | Motor cortex | Physical actuation commands |
| Data Collector | Memory encoding | Metrics, logs, telemetry |

> **Design principle:** Agents are isolated, report upward, and never talk sideways without permission. This prevents chaos and enables future sandboxing.

## 🛠️ Services

| Service | Port | Description |
|---------|------|-------------|
| `neurohub-ui` | 3000 | Next.js dashboard (bundled on the Pi image, also `npm run dev` locally) |
| `neurolinux-core` | 8080 | Legacy core API (older entrypoint) |
| `nis-protocol-pi` | 8000 | NIS Protocol (Anthropic-backed chat, agents) |
| `pi-agent` | 8085 | xArm, camera, system endpoints (on Pi or simulator) |
| `cosmos-agent` | 8009 | Reasoning router (H100 → NIS → Ollama → sim) |
| `nis-protocol` | 8000 | NIS Protocol v4.1 |
| `advanced-service` | 8007 | Physics validation, sensor fusion |
| `neurostore` | 8006 | Package management |
| `federation` | 8002 | Device discovery & mesh |

## 📡 API Endpoints

### Command Safety Levels

| Level | Commands | Description |
|-------|----------|-------------|
| 🟢 **Safe** | `system status`, `list services`, `help`, metrics | Read-only, no side effects |
| 🟡 **Privileged** | `restart <service>`, `run command`, OTA | Mutates state, requires confirmation |
| 🔴 **Hardware-Critical** | CAN send, robotics commands | Direct hardware control |

### Agentic AI

```bash
# Natural language commands
POST /v4/nis/chat?message=<command>

# Examples:
# "system status" - Get CPU, memory, disk, temperature
# "list services" - Show running services
# "restart docker" - Restart a service
# "run command df -h" - Execute shell command
# "help" - Show all commands
```

### System

```bash
GET  /health                    # Health check
GET  /v4/system/metrics         # System metrics
GET  /v4/dashboard/complete     # Full dashboard data
GET  /v4/agents                 # List AI agents
```

### Hardware

```bash
GET  /v4/can/status             # CAN bus status
POST /v4/can/connect            # Connect to CAN
POST /v4/can/send               # Send CAN message
GET  /v4/camera/status          # Camera status
GET  /v4/camera/stream          # MJPEG live stream
POST /v4/camera/snapshot        # Take snapshot
```

### OTA Updates

```bash
GET  /v4/ota/status             # Update status
GET  /v4/ota/check              # Check for updates
POST /v4/ota/backup/{component} # Backup component
```

### OTA Safety Guarantees

| Guarantee | Implementation |
|-----------|----------------|
| **Atomic Updates** | Components update as a unit or not at all |
| **Rollback Strategy** | Automatic rollback on health check failure |
| **Staged Deployment** | Backup → Update → Verify → Commit |
| **Health-Gated** | Updates blocked if system unhealthy |

## 📁 Project Structure

```text
NeuroLinux/
├── phase4-distributed/
│   ├── neurohub-ui/           # React/Next.js dashboard
│   ├── neurohub/              # NIS Hub (cloud controller)
│   │   └── backend/api/keys.py  # LLM key management API
│   └── nis-integration/
│       └── src/
│           ├── services/      # Cognitive service, consciousness
│           └── components/    # Vision, motor, mesh components
├── neurolinux-os/
│   └── buildroot/
│       └── board/neurolinux/
│           └── overlay/opt/neurolinux/
│               ├── neurolinux_core.py
│               ├── advanced_service.py   # 9 AI capabilities
│               ├── key_manager.py         # Hybrid key management
│               └── neurostore_service.py
├── deployments/
│   ├── drone/                 # UAV/swarm deployment
│   ├── automotive/            # V2V, OBD-II
│   ├── smart_city/            # Traffic, sensors
│   └── shared/                # Vision, motor, mesh components
├── packages/registry.json     # NeuroStore package registry
├── arduino/                   # Arduino CAN bridge firmware
├── scripts/                   # Setup and utility scripts
└── docs/                      # Documentation
```

## 🔧 Development

### Prerequisites
- Raspberry Pi 5 (2GB+ RAM)
- Node.js 18+
- Python 3.11+
- Docker

### Local Development
```bash
# Run NeuroHub UI
cd phase4-distributed/neurohub-ui
npm run dev

# Run NeuroLinux Core (on Pi)
python3 /opt/neurolinux/neurolinux_core.py
```

### Deploy to Pi
```bash
# Build and sync UI
cd phase4-distributed/neurohub-ui
npm run build
rsync -avz .next neurolinux@neurolinux.local:~/neurohub-ui/
ssh neurolinux@neurolinux.local "sudo systemctl restart neurohub-ui"
```

## 📚 Documentation

- [HARDWARE.md](HARDWARE.md) — **Bill-of-materials, wiring, flashing, verification** (start here if you're building a rig)
- [QUICKSTART.md](QUICKSTART.md) — Quick start guide
- [docs/XARM_SETUP.md](docs/XARM_SETUP.md) — Hiwonder xArm 1S (HID) and 1.6 (serial) setup
- [docs/FLASH_AND_TEST_GUIDE.md](docs/FLASH_AND_TEST_GUIDE.md) — Pi image flashing walkthrough
- [docs/API.md](docs/API.md) — API reference with safety levels
- [docs/architecture.md](docs/architecture.md) — System architecture
- [docs/SAFETY.md](docs/SAFETY.md) — Security, threat model, OTA safety

## 🗺️ Roadmap

| Phase | Feature | Status |
|-------|---------|--------|
| ✅ v0.5 | Core agentic control, dashboard, 5 agents | Complete |
| ✅ v0.6 | Cosmos Cookoff pipeline, edge hardware control | Complete |
| ✅ v0.8.0 | Full embodiment loop, Dashboard v4, Hiwonder xArm HID | Complete |
| ✅ v0.8.1 | Hardware guide, Ollama-default reasoner, simulator mode | Complete |
| ✅ v0.8.2 | Fix: dead H100/tunnel defaults on Pi cosmos_cookoff | Complete |
| ✅ v0.8.3 | Fix: same audit applied to neurolinux_agent and deploy_pi.py | Complete |
| 🔄 v0.9 | Offline-first intelligence (degraded but functional without cloud) | In Progress |
| 📋 v0.10 | Multi-device coordination (edge swarm) | Planned |
| 📋 v0.11 | Explainability hooks (every action has a trace) | Planned |
| 📋 v1.0 | Production-ready with safety certifications | Planned |

**Target platforms:** Raspberry Pi 5 (current), Pi 4 (Yocto build), Jetson Orin Nano (planned), x86 edge devices (planned).

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📄 License

Apache License 2.0 - See [LICENSE](LICENSE)

## 🏢 About

Built by **Organica AI Solutions** - Creating the future of intelligent systems.

- Website: [organica-ai.com](https://organica-ai.com)
- NIS Protocol: [github.com/Organica-Ai-Solutions/NIS_Protocol](https://github.com/Organica-Ai-Solutions/NIS_Protocol)

---

**Version**: 0.8.3 | **NIS Protocol**: v4.1 | **Last Updated**: May 17, 2026
