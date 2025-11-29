# NeuroLinux

> **The Edge Runtime for NIS Protocol — Deploy AI agents on robotics and IoT hardware.**

```
NIS Protocol (Cloud/Server)     →  Build & orchestrate AI agents
        ↓
NeuroLinux (Edge/Robot)         →  Run agents in production
```

## 🎯 Vision

**"Build AI agents with NIS Protocol. Deploy them on NeuroLinux."**

NeuroLinux is the **production runtime** for NIS Protocol on edge devices — a lightweight, AI-native OS for robotics, drones, industrial IoT, and autonomous systems.

## 🚀 Quick Start

```bash
# Build for Raspberry Pi 5 (primary target)
cd ~/Desktop/NeuroLinux
./build-neurolinux.sh --machine raspberrypi5

# Or use Docker build environment
docker-compose -f docker-compose.yml up neurolinux-build
```

## 🎯 Target Platforms

| Platform | Status | Use Case |
|----------|--------|----------|
| **Raspberry Pi 5** | 🟢 Primary | Hobbyist, Education, Prototyping |
| **Jetson Orin Nano** | 🟡 Planned | Robotics, Industrial, GPU workloads |
| **x86-64** | 🟡 Planned | Enterprise, Server edge |

## 📊 Architecture

```
                    NeuroLinux Core
                    (Hardware Agnostic)
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
   ┌────▼────┐      ┌─────▼─────┐     ┌─────▼─────┐
   │ ARM64   │      │  Jetson   │     │   x86     │
   │  BSP    │      │   BSP     │     │   BSP     │
   └────┬────┘      └─────┬─────┘     └─────┬─────┘
        │                 │                 │
   Raspberry Pi      Orin/Nano         Intel NUC
   Orange Pi         Xavier            Mini PCs
```

## 🧠 Core Components

| Component | Description | Code |
|-----------|-------------|------|
| **NeuroKernel** | Rust agent process manager & scheduler | 90% hardware-agnostic |
| **NeuroGrid** | P2P mesh networking (libp2p, Raft) | 100% hardware-agnostic |
| **NeuroHub** | Cloud controller & dashboard | 100% hardware-agnostic |
| **NeuroForge** | SDK & development tools | 100% hardware-agnostic |
| **NeuroStore** | Package registry for agents | 100% hardware-agnostic |
| **BSP Layer** | Board Support Package | Hardware-specific |

## 🏭 Market Fit

| Segment | Size | Why NeuroLinux |
|---------|------|----------------|
| Edge AI / Robotics | $15B+ by 2028 | ROS is clunky, no AI-native OS |
| Industrial IoT | $100B+ | Factories need intelligent edge |
| Autonomous Vehicles | Massive | Every AV needs an edge OS |
| Smart Agriculture | Growing | Drones, sensors, autonomous tractors |
| Defense/Aerospace | High margin | NASA-grade redundancy built-in |

## 🛠️ Technology Stack

- **Core**: Rust (NeuroKernel, neuroctl, first-contact)
- **HAL**: C++ (hardware abstraction)
- **AI Runtime**: NIS Protocol v4.0 (Python + FastAPI)
- **Networking**: libp2p, ZeroMQ
- **Build System**: Yocto Project (Kirkstone)
- **Consensus**: Raft (distributed coordination)

## 📋 Project Stats

- **18,900+ lines of code** across 240+ files
- **4 production Rust binaries** (5.9 MB total)
- **All 4 phases complete** (100%)

## 📚 Documentation

- [START_HERE.md](START_HERE.md) - Begin here
- [QUICKSTART.md](QUICKSTART.md) - Quick start guide
- [docs/architecture.md](docs/architecture.md) - Architecture overview
- [docs/hardware-targets.md](docs/hardware-targets.md) - Platform support

## 📄 License

MIT License - See [LICENSE](LICENSE) for details.

---

**Status**: ✅ Core Complete — Targeting Hardware  
**Version**: 0.5.0-alpha  
**NIS Protocol**: v4.0  
**Primary Target**: Raspberry Pi 5  
**Last Updated**: November 27, 2025