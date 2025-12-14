# NeuroLinux Architecture

> **Version**: 0.5.3 | **NIS Protocol**: v4.1 | **Last Updated**: December 14, 2025

## System Overview

NeuroLinux is an **agentic AI operating layer** for Linux-based edge systems. It is not a replacement kernel—it builds *on* Linux to provide cognitive orchestration, natural language control, and multi-agent coordination.

**The honest elevator pitch:**
> Linux runs the machine. NeuroLinux runs *why* the machine does things.

## What This Is / What This Is Not

### ✅ What NeuroLinux IS

| Capability | Description |
|------------|-------------|
| **Agentic Control Plane** | Natural language → system action with accountability |
| **Cognitive Supervisor** | AI-native init system that understands *why* things happen |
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

## Component Responsibilities

| Layer | Role |
|-------|------|
| **NeuroLinux Core** | Privileged mediation layer between Linux system resources and NIS Protocol's cognitive agents |
| **NIS Protocol** | Orchestrates cognition, routes intent to agents, maintains context and history |
| **Agents** | Bounded-domain executors (each agent has a narrow worldview, reports up, asks permission to cross domains) |
| **Infrastructure** | Message transport (Kafka), state (Redis), containerization (Docker) |

## Architectural Layers

```
┌─────────────────────────────────────────────────────────────────┐
│                     Application Layer                           │
│  Third-party agents, custom applications, NeuroForge SDK        │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                     NeuroLinux System (Phase 3)                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐         │
│  │  neuroctl    │  │  NeuroNet    │  │    First     │         │
│  │   (CLI)      │  │  (Network)   │  │   Contact    │         │
│  │              │  │              │  │   Protocol   │         │
│  └──────────────┘  └──────────────┘  └──────────────┘         │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                   NeuroKernel Layer (Phase 2)                   │
│  ┌──────────────────────────────────────────────────┐          │
│  │        Agent Process Manager (Rust)              │          │
│  │  - Multi-agent scheduling                        │          │
│  │  - Resource allocation                           │          │
│  │  - Process isolation                             │          │
│  └──────────────────────────────────────────────────┘          │
│  ┌──────────────────────────────────────────────────┐          │
│  │        NeuroHAL (Hardware Abstraction)           │          │
│  │  - Sensor interfaces                             │          │
│  │  - Actuator control                              │          │
│  │  - Camera/vision hardware                        │          │
│  └──────────────────────────────────────────────────┘          │
│  ┌──────────────────────────────────────────────────┐          │
│  │        IPC Layer (ZeroMQ/Shared Memory)          │          │
│  │  - Inter-process communication                   │          │
│  │  - Message queues                                │          │
│  │  - Event distribution                            │          │
│  └──────────────────────────────────────────────────┘          │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                  NIS Bridge Layer (Phase 0)                     │
│  - Service orchestration                                        │
│  - API gateway                                                  │
│  - Legacy compatibility                                         │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                 NIS Protocol v3.2.x Core                        │
│  ┌────────┬────────┬──────────┬─────────┬─────────┐           │
│  │ Vision │ Memory │Reasoning │ Emotion │ Action  │           │
│  └────────┴────────┴──────────┴─────────┴─────────┘           │
│  ┌──────────────────────────────────────────────────┐          │
│  │    Consciousness & Goal Generation               │          │
│  └──────────────────────────────────────────────────┘          │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                 NeuroLinux Runtime (Phase 1)                    │
│  Custom Linux image with NIS embedded                           │
│  - Yocto/Buildroot build system                                 │
│  - Optimized for edge devices                                   │
│  - systemd service management                                   │
└─────────────────────────────────────────────────────────────────┘
                            ↕
┌─────────────────────────────────────────────────────────────────┐
│                    Hardware Layer                               │
│  Jetson • Raspberry Pi • Intel NUC • Custom ARM • x86_64        │
└─────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. NIS Protocol Core (Phase 0)

The foundation of NeuroLinux, providing cognitive capabilities:

#### Vision Module
- Multi-modal perception (visual, audio, sensor)
- Real-time image/video processing
- Object detection and tracking
- Scene understanding

#### Memory Module
- Episodic memory (event sequences)
- Semantic memory (knowledge graphs)
- Working memory (short-term context)
- Vector database integration

#### Reasoning Module
- KAN (Kolmogorov-Arnold Networks)
- Symbolic reasoning
- Probabilistic inference
- Causal reasoning

#### Emotion Module
- Affective state tracking
- Emotional response generation
- Empathy modeling
- Mood regulation

#### Action Module
- Goal-directed planning
- Action sequence generation
- Motor control interfaces
- Behavior execution

### 2. NeuroKernel Layer (Phase 2)

Low-level agent and resource management:

#### Agent Process Manager
- **Language**: Rust
- **Responsibilities**:
  - Schedule agent execution
  - Manage CPU/memory resources
  - Handle agent lifecycle
  - Enforce resource limits

#### NeuroHAL (Hardware Abstraction Layer)
- **Language**: C++/Rust
- **Interfaces**:
  - GPIO control
  - I2C/SPI communication
  - Camera interfaces (V4L2, CSI)
  - Actuator drivers (PWM, servo)
  - Sensor interfaces (IMU, lidar, etc.)

#### IPC Layer
- **Technology**: ZeroMQ / Shared Memory
- **Features**:
  - Pub/sub messaging
  - Request/reply patterns
  - High-throughput queues
  - Zero-copy optimization

### 3. NeuroLinux System (Phase 3)

Full OS integration:

#### neuroctl CLI
- **Language**: Go
- **Commands**:
  - `neuroctl start/stop/restart`
  - `neuroctl status`
  - `neuroctl logs`
  - `neuroctl config`
  - `neuroctl agent list/deploy/remove`

#### NeuroNet Networking
- **Features**:
  - Distributed agent communication
  - Service discovery
  - Load balancing
  - Fault tolerance

#### First Contact Protocol
- **Purpose**: Ethical access control
- **Features**:
  - Permission management
  - Privacy protection
  - Consent mechanisms
  - Audit logging

### 4. NeuroLinux Runtime (Phase 1)

Custom Linux image:

#### Yocto Layer: meta-neurolinux
- **Recipes**:
  - `nis-protocol.bb` - NIS installation
  - `neurokernel.bb` - Kernel compilation
  - `neurohal.bb` - HAL libraries
  - `python3-nis-deps.bb` - Python dependencies

#### systemd Services
- `nis_protocol.service` - Main NIS service
- `neurokernel.service` - Kernel manager
- `neurohub.service` - Cloud sync (Phase 4)

#### Image Optimization
- Minimal base (< 512MB)
- Fast boot (< 5 seconds)
- Power-efficient
- OTA update capable

### 5. Distributed Ecosystem (Phase 4)

Multi-device coordination:

#### NeuroGrid
- Device-to-device communication
- Distributed cognition
- Federated learning
- Mesh networking

#### NeuroHub
- Cloud controller
- OTA updates
- Model distribution
- Analytics dashboard

#### NeuroForge SDK
- Agent development framework
- APIs and libraries
- Templates and examples
- Testing tools

#### NeuroStore
- Package registry
- Agent marketplace
- Community contributions
- Version management

## Data Flow

### Perception → Cognition → Action

```
Sensors (camera, mic, etc.)
    ↓
NeuroHAL (hardware abstraction)
    ↓
Vision Module (perception)
    ↓
Memory Module (context retrieval)
    ↓
Reasoning Module (decision making)
    ↓
Emotion Module (affective response)
    ↓
Action Module (behavior generation)
    ↓
NeuroHAL (actuator control)
    ↓
Actuators (motors, servos, etc.)
```

## Performance Targets

| Metric | Target |
|--------|--------|
| Boot Time | < 5 seconds |
| Memory Footprint | < 512MB base |
| Agent Latency | < 100ms |
| Multi-agent Throughput | > 1000 ops/sec |
| Power Consumption | < 10W (edge) |
| Perception Latency | < 50ms |
| Action Response | < 100ms |

## Security Architecture

### Multi-layer Security

1. **Hardware Security**
   - Secure boot
   - TPM integration
   - Hardware encryption

2. **Kernel Security**
   - Process isolation
   - Memory protection
   - Capability-based access

3. **Application Security**
   - Sandboxing
   - Permission system
   - First Contact Protocol

4. **Network Security**
   - TLS/mTLS
   - Certificate management
   - Firewall integration

## Deployment Scenarios

### 1. Edge Robotics
- Mobile robots
- Drones
- Industrial automation
- Service robots

### 2. Cognitive Computing
- AI research platforms
- Edge AI inference
- Autonomous systems
- Smart devices

### 3. Distributed Intelligence
- Robot swarms
- Multi-agent systems
- Federated learning
- Collaborative AI

## Development Roadmap

- **Phase 0** (Weeks 1-2): Foundation
- **Phase 1** (Weeks 3-8): Runtime
- **Phase 2** (Weeks 9-16): NeuroKernel
- **Phase 3** (Weeks 17-26): System Integration
- **Phase 4** (Weeks 27-40): Distributed Ecosystem

**Total Timeline**: ~40 weeks (~10 months)

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Core Kernel | Rust, C++ |
| System Services | Python, Go |
| AI Models | Python + CUDA |
| CLI Tools | Go, Bash |
| Build System | Yocto/Buildroot |
| IPC | ZeroMQ |
| Networking | gRPC, WebRTC |
| Database | SQLite, RocksDB |
| Web UI | React (optional) |

## Current Service Architecture (v0.5.0)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              NIS HUB (Cloud)                                │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │ Device Discovery│  │  Access Control │  │   Web UI        │             │
│  │ (mDNS listener) │  │ (claim/grant)   │  │ (React)         │             │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘             │
│           │                    │                    │                       │
│           └────────────────────┼────────────────────┘                       │
│                                │                                            │
└────────────────────────────────┼────────────────────────────────────────────┘
                                 │ HTTP/WebSocket
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NEUROLINUX (Edge Device)                            │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      Federation Service (8002)                       │   │
│  │  • mDNS broadcast (_neurolinux._tcp.local.)                         │   │
│  │  • P2P mesh networking                                               │   │
│  │  • Task distribution                                                 │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐  ┌─────────────┐ │
│  │ BitNet (8001) │  │ Voice (8003)  │  │ Vision (8004) │  │ CAN Bridge  │ │
│  │               │  │               │  │               │  │             │ │
│  │ • llama.cpp   │  │ • Vosk STT    │  │ • OpenCV      │  │ • SLCAN     │ │
│  │ • TinyLlama   │  │ • Wake word   │  │ • YOLOv8      │  │ • MCP2515   │ │
│  │ • 15.8 t/s    │  │ • Commands    │  │ • Motion det  │  │ • OBD-II    │ │
│  └───────────────┘  └───────────────┘  └───────────────┘  └─────────────┘ │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         neuroctl CLI                                 │   │
│  │  neuroctl status | start | stop | llm | voice | vision | mesh       │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      Systemd Services                                │   │
│  │  bitnet.service | federation.service | voice.service | vision.service│   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            HARDWARE                                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │ Raspberry   │  │   USB       │  │  Arduino    │  │   GPIO      │        │
│  │ Pi 5 (2GB)  │  │  Camera     │  │  + MCP2515  │  │  Sensors    │        │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Service Ports

| Port | Service | Description |
|------|---------|-------------|
| 8001 | BitNet | LLM inference (llama.cpp) |
| 8002 | Federation | mDNS discovery, P2P mesh |
| 8003 | Voice | Speech recognition (Vosk) |
| 8004 | Vision | Camera, YOLO detection |
| 8005 | Embodiment | Device identity, hardware |
| 8006 | NeuroStore | Package management |
| 8007 | Cognitive | 9 AI capabilities (consciousness, physics, etc.) |

## Cognitive AI Service (v0.5.2+)

The Cognitive Service exposes 9 advanced AI capabilities:

| Capability | Description |
|------------|-------------|
| **Consciousness** | 5-level evaluation, 7 bias types, 5 ethical frameworks |
| **Meta-Cognition** | Self-reflection, process analysis, bottleneck detection |
| **Physics Agent** | PINN validation, conservation laws (energy, momentum) |
| **Autonomous Executor** | Anthropic-level task execution with self-reflection |
| **Scenario Simulator** | Monte Carlo simulation, risk assessment (VaR, CVaR) |
| **First Contact** | Cultural intelligence, 8 contact phases |
| **Token Efficiency** | 67% token reduction, smart truncation |
| **Deep Agent** | 5 skills (dataset, pipeline, research, audit, code) |
| **Alignment & Safety** | Safety assessment, value alignment checking |

## Hybrid Key Management (v0.5.3+)

LLM API keys are managed through a hybrid system:

```
Priority Order:
1. Local Models (BitNet, llama.cpp) - No keys needed
2. User's Own Keys - Encrypted on device
3. Hub Pooled Keys - Subscription-based
```

| Tier | Price | Features |
|------|-------|----------|
| Free | $0 | Bring your own keys, local models |
| Pro | $9.99/mo | 100K tokens/month pooled access |
| Enterprise | Custom | Unlimited, dedicated keys, SLA |

## Deployment Profiles (v0.5.3+)

Pre-configured deployment profiles for different use cases:

| Profile | Components | Use Case |
|---------|------------|----------|
| **Drone** | Vision, Motor, Mesh, MAVLink | UAV, swarm operations |
| **Automotive** | Vision, Motor, Mesh, CAN/OBD-II | V2V, autonomous vehicles |
| **Smart City** | Vision, Mesh, Sensors | Traffic, monitoring |
| **Droid** | Vision, Motor, Voice | Service robots, humanoids |

## Data Flow

```
User Request → NIS Hub → Device Discovery → NeuroLinux Device
                              ↓
                    Access Control Check
                              ↓
                    Command Execution
                              ↓
              ┌───────────────┼───────────────┐
              ↓               ↓               ↓
          BitNet LLM      Voice STT      Vision YOLO
              ↓               ↓               ↓
          Response ←──────────┴───────────────┘
```

## References

- NIS Protocol v3.2.x Documentation
- Yocto Project Manual
- Rust Embedded Book
- Linux Kernel Development
- Edge AI Best Practices
