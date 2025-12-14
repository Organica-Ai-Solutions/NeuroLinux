---
sidebar_position: 1
---

# Introduction to NeuroLinux

**NeuroLinux** is an agentic AI operating layer for Linux-based edge systems. It transforms Raspberry Pi, Jetson, and other edge devices into AI-operable systems where cognition is a first-class runtime.

## What is NeuroLinux?

NeuroLinux sits between your hardware and your AI applications, providing:

- **Natural Language Control** - Talk to your system: "restart the vision service" or "show me CPU usage"
- **Multi-Agent Runtime** - 5+ specialized AI agents with bounded domains
- **Cognitive Services** - 9 advanced AI capabilities (consciousness, physics simulation, safety)
- **Hybrid Key Management** - Use your own API keys or Organica's pooled keys
- **Edge-First Design** - Runs on 2GB Raspberry Pi with local LLMs

## Quick Example

```bash
# Chat with any LLM (uses best available)
neuroctl chat "What's the weather like?"

# Use cognitive processing for safety checks
neuroctl chat "Should I deploy this update?" --cognitive

# Manage your API keys
neuroctl keys add openai sk-xxx
neuroctl keys list
```

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    NeuroHub UI (React)                      │
├─────────────────────────────────────────────────────────────┤
│                 Integration Service (8008)                  │
│  • Unified API  • Auth  • Rate Limiting  • Monitoring       │
├─────────────────────────────────────────────────────────────┤
│  Key Manager  │  LLM Client  │  Cognitive Service (8007)    │
├─────────────────────────────────────────────────────────────┤
│  BitNet │ Federation │ Voice │ Vision │ Embodiment │ Store  │
├─────────────────────────────────────────────────────────────┤
│                    Linux (Raspberry Pi OS)                  │
└─────────────────────────────────────────────────────────────┘
```

## Key Features

### 🧠 Cognitive AI Service
9 advanced capabilities in one service:
- Consciousness evaluation (5 levels)
- Physics validation (PINN)
- Monte Carlo simulation
- Autonomous task execution
- Safety & alignment checks

### 🔐 Hybrid Key Management
- **Local Keys**: Your own API keys, encrypted on device
- **Hub Keys**: Organica's pooled keys (Pro/Enterprise)
- **Local Models**: BitNet, llama.cpp, Ollama (no keys needed)

### 🚀 Deployment Profiles
Pre-configured for different use cases:
- **Drone**: Vision, Motor, Mesh, MAVLink
- **Automotive**: CAN Bus, OBD-II, V2V
- **Smart City**: Traffic, sensors, monitoring
- **Droid**: Voice, vision, motor control

## Getting Started

1. **[Installation](/docs/getting-started/installation)** - Set up NeuroLinux
2. **[Quick Start](/docs/getting-started/quickstart)** - Your first commands
3. **[Raspberry Pi Guide](/docs/getting-started/raspberry-pi)** - Deploy to Pi

## Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| RAM | 2GB | 4GB+ |
| Storage | 8GB | 32GB+ |
| OS | Raspberry Pi OS | NeuroLinux OS |
| Python | 3.11+ | 3.11+ |

## Community

- **GitHub**: [Organica-Ai-Solutions/NeuroLinux](https://github.com/Organica-Ai-Solutions/NeuroLinux)
- **Discord**: [Join our community](https://discord.gg/neurolinux)
- **Twitter**: [@neurolinux](https://twitter.com/neurolinux)

## License

NeuroLinux is open source under the Apache 2.0 License.
