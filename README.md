# NeuroLinux

> **The World's First Agentic AI Operating System** — A neuro-inspired OS powered by NIS Protocol v4.0 for edge robotics, cognitive computing, and autonomous AI systems.

[![Version](https://img.shields.io/badge/version-0.5.0--alpha-blue.svg)](https://github.com/Organica-Ai-Solutions/NeuroLinux)
[![NIS Protocol](https://img.shields.io/badge/NIS%20Protocol-v4.0.1-green.svg)](https://github.com/Organica-Ai-Solutions/NIS_Protocol)
[![Platform](https://img.shields.io/badge/platform-Raspberry%20Pi%205-red.svg)](https://www.raspberrypi.com/products/raspberry-pi-5/)

## 🎯 Vision

NeuroLinux is the **"Linux of intelligent systems"** — control your entire system with natural language, powered by real AI (Anthropic Claude, OpenAI, Google, and more via NIS Protocol).

## ✨ Features

- 🧠 **Agentic AI Control** - Natural language system commands ("restart docker", "show cpu usage")
- 🤖 **5 AI Agents** - CAN Bus, Camera, Robotics, Vision, Data Collector
- 📊 **Real-time Dashboard** - NeuroHub web UI on port 3000
- 🔧 **Terminal Panel** - Native curses UI with AI chat
- 🚗 **CAN Bus Support** - Arduino MCP2515 integration
- 📷 **Camera Integration** - Pi Camera 3 with vision AI
- 🔄 **Autonomous Tasks** - Background AI operations
- 📦 **OTA Updates** - Over-the-air update system

## 🚀 Quick Start

### For Raspberry Pi 5

```bash
# 1. Flash the NeuroLinux image to SD card
# (or install on existing Raspberry Pi OS)

# 2. SSH into your Pi
ssh pi@neurolinux.local

# 3. Access the dashboard
open http://neurolinux.local:3000

# 4. Try the AI terminal
curl -X POST 'http://neurolinux.local:8080/v4/nis/chat?message=system%20status'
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

```
┌─────────────────────────────────────────────────────────────┐
│                    NeuroLinux OS                            │
├─────────────────────────────────────────────────────────────┤
│  NeuroHub UI (React/Next.js)          Port 3000            │
│  NeuroLinux Core (FastAPI)            Port 8080            │
│  NIS Protocol v4.0 (Docker)           Port 8000            │
├─────────────────────────────────────────────────────────────┤
│  Agents: CAN Bus | Camera | Robotics | Vision | Collector  │
├─────────────────────────────────────────────────────────────┤
│  Infrastructure: Redis | Kafka | Docker                    │
├─────────────────────────────────────────────────────────────┤
│  Hardware: Raspberry Pi 5 | Arduino CAN | Pi Camera 3      │
└─────────────────────────────────────────────────────────────┘
```

## 🛠️ Services

| Service | Port | Description |
|---------|------|-------------|
| `neurohub-ui` | 3000 | Web dashboard |
| `neurolinux-core` | 8080 | Core API + AgenticOS |
| `nis-protocol` | 8000 | NIS Protocol (Docker) |
| `neurolinux-autonomous` | - | Background AI tasks |

## 📡 API Endpoints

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
POST /v4/camera/snapshot        # Take snapshot
```

### OTA Updates
```bash
GET  /v4/ota/status             # Update status
GET  /v4/ota/check              # Check for updates
POST /v4/ota/backup/{component} # Backup component
```

## 📁 Project Structure

```
NeuroLinux/
├── phase4-distributed/
│   └── neurohub-ui/           # React/Next.js dashboard
├── neurolinux-os/
│   └── buildroot/             # Buildroot configuration
│       └── board/neurolinux/
│           └── overlay/       # Root filesystem overlay
│               └── opt/neurolinux/
│                   ├── neurolinux_core.py
│                   ├── neurolinux-panel.py
│                   ├── autonomous_service.py
│                   └── ota_updater.py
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
rsync -avz .next pi@neurolinux.local:~/neurohub-ui/
ssh pi@neurolinux.local "sudo systemctl restart neurohub-ui"
```

## 📚 Documentation

- [QUICKSTART.md](QUICKSTART.md) - Quick start guide
- [docs/API.md](docs/API.md) - API reference
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - System architecture
- [docs/HARDWARE.md](docs/HARDWARE.md) - Hardware setup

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

**Version**: 0.5.0-alpha | **NIS Protocol**: v4.0.1 | **Last Updated**: December 13, 2025