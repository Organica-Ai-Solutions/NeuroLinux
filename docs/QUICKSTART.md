# NeuroLinux Quick Start Guide

## What is NeuroLinux?

NeuroLinux is a custom Linux-based operating system designed for edge robotics and cognitive computing, built on top of the NIS Protocol v3.2.x cognitive architecture.

Think of it as **"Linux for Intelligent Systems"** - an OS where AI and cognitive capabilities are built into the kernel itself.

## 5-Minute Quick Start

### 1. Set Up the Project

```bash
cd ~/Desktop/NeuroLinux
./setup.sh
```

This will:
- Initialize Git repository
- Set up Python virtual environment
- Create configuration files
- Link to NIS Protocol
- Prepare development environment

### 2. Explore the Structure

```bash
# View project structure
tree -L 2

# Read the main documentation
cat README.md

# Check the architecture
cat docs/architecture.md
```

### 3. Start with Phase 0

```bash
# Activate Python environment
source venv/bin/activate

# Go to Phase 0
cd phase0-foundation

# Analyze NIS Protocol
./analyze_codebase.sh

# Test the bridge API
python3 nis_bridge_api.py
```

## Development Phases

### Phase 0: Foundation (Weeks 1-2) ✅ Current Phase
**Goal**: Integrate NIS Protocol as cognitive layer

```bash
cd phase0-foundation
./setup_nis_integration.sh
python3 nis_bridge_api.py
```

### Phase 1: Runtime (Weeks 3-8)
**Goal**: Create custom Linux image with Yocto

```bash
cd phase1-runtime
./build_neurolinux_image.sh
```
**Note**: Requires Linux (use Docker on macOS)

### Phase 2: NeuroKernel (Weeks 9-16)
**Goal**: Build agent kernel in Rust

```bash
cd phase2-neurokernel
cargo build --release
./target/release/neurokernel
```

### Phase 3: System (Weeks 17-26)
**Goal**: Full OS with CLI and networking

```bash
cd phase3-system/neuroctl
go build
./neuroctl status
```

### Phase 4: Distributed (Weeks 27-40)
**Goal**: Cloud platform and SDK

```bash
cd phase4-distributed/neurohub
docker-compose up
```

## Key Concepts

### 1. Cognitive Architecture
NeuroLinux embeds AI cognition directly into the OS:
- **Vision**: Perception and sensing
- **Memory**: Episodic and semantic memory
- **Reasoning**: KAN-based decision making
- **Emotion**: Affective computing
- **Action**: Behavior execution

### 2. NeuroKernel
A lightweight kernel that manages AI agents like processes:
- Multi-agent scheduling
- Resource management
- Hardware abstraction (NeuroHAL)
- High-performance IPC (ZeroMQ)

### 3. Distributed Cognition
Multiple devices can work together:
- NeuroGrid: Device mesh networking
- NeuroHub: Cloud coordination
- Federated learning across devices

## Common Commands

```bash
# Activate Python environment
source venv/bin/activate

# Build Rust kernel
cd phase2-neurokernel && cargo build --release

# Run tests
cargo test              # Rust tests
pytest                  # Python tests
go test ./...           # Go tests

# Format code
cargo fmt               # Rust
black .                 # Python
go fmt ./...            # Go

# View logs (on NeuroLinux device)
journalctl -u neurokernel.service -f
```

## Target Hardware

NeuroLinux runs on:
- **Raspberry Pi 4/5** (4GB+ RAM)
- **NVIDIA Jetson** (Nano, Xavier, Orin)
- **Intel NUC** (x86_64)
- **Custom ARM boards**

## Example Use Cases

### 1. Autonomous Robot
```bash
# Deploy vision and navigation agents
neuroctl agent deploy vision-agent.yaml
neuroctl agent deploy navigation-agent.yaml

# Start autonomous operation
neuroctl start
```

### 2. Distributed AI System
```bash
# Device 1: Vision processing
neuroctl agent start vision

# Device 2: Decision making
neuroctl agent start reasoning

# Device 3: Action execution
neuroctl agent start action
```

### 3. Edge AI Inference
```bash
# Deploy ML model as agent
neuroctl agent deploy yolov8-detector.yaml

# Monitor performance
neuroctl stats
neuroctl top
```

## Getting Help

### Documentation
- [README.md](README.md) - Project overview
- [docs/architecture.md](docs/architecture.md) - System architecture
- [docs/development.md](docs/development.md) - Development guide
- [PROJECT_PLAN.json](PROJECT_PLAN.json) - Detailed roadmap

### Phase-Specific Guides
- [phase0-foundation/README.md](phase0-foundation/README.md)
- [phase1-runtime/README.md](phase1-runtime/README.md)
- [phase2-neurokernel/README.md](phase2-neurokernel/README.md)
- [phase3-system/README.md](phase3-system/README.md)
- [phase4-distributed/README.md](phase4-distributed/README.md)

### Community
- GitHub Issues: Report bugs and request features
- GitHub Discussions: Ask questions (coming soon)
- Discord: Join the community (coming soon)

## Next Steps

1. **Complete Phase 0**: Understand NIS Protocol integration
2. **Try Phase 2**: Build the neurokernel (doesn't require Linux VM)
3. **Read Architecture**: Understand the system design
4. **Join Community**: Contribute to the project

## Vision

NeuroLinux aims to be the **"Linux of Intelligent Systems"** - providing a foundation for:
- Autonomous robots
- Edge AI devices
- Distributed cognitive systems
- Ethical AI platforms

**Status**: 🚧 Alpha (Phase 0 in progress)  
**Version**: 0.1.0-alpha  
**Started**: October 18, 2025

---

**Welcome to the future of cognitive operating systems!** 🚀🧠
