# NeuroLinux System Requirements

This guide outlines the hardware and software requirements for running NeuroLinux in various deployment scenarios.

## Hardware Requirements

### Minimum Requirements (Edge Deployment)

For basic edge deployment with limited functionality:

| Component | Minimum Requirement |
|-----------|---------------------|
| CPU | ARM Cortex-A53 (quad-core) or equivalent |
| RAM | 1 GB |
| Storage | 8 GB |
| Network | Ethernet or Wi-Fi |

Suitable devices:
- Raspberry Pi 3 Model B+
- Similar single-board computers

### Recommended Requirements (Edge Deployment)

For full edge deployment with all features:

| Component | Recommended Requirement |
|-----------|-------------------------|
| CPU | ARM Cortex-A72 (quad-core) or equivalent |
| RAM | 4 GB |
| Storage | 32 GB |
| Network | Gigabit Ethernet or Wi-Fi 5/6 |

Suitable devices:
- Raspberry Pi 4 Model B (4GB or 8GB)
- NVIDIA Jetson Nano
- Intel NUC
- Similar edge devices

### Cloud Deployment

For cloud controller deployment:

| Component | Minimum Requirement | Recommended Requirement |
|-----------|---------------------|-------------------------|
| CPU | 4 cores | 8+ cores |
| RAM | 8 GB | 16+ GB |
| Storage | 50 GB | 100+ GB |
| Network | Gigabit Ethernet | Gigabit Ethernet |

Suitable platforms:
- AWS EC2 (t3.large or better)
- Google Cloud Compute (n2-standard-4 or better)
- Azure VMs (D4s v3 or better)
- On-premises servers

### Development Environment

For development and testing:

| Component | Minimum Requirement | Recommended Requirement |
|-----------|---------------------|-------------------------|
| CPU | 4 cores | 8+ cores |
| RAM | 8 GB | 16+ GB |
| Storage | 50 GB | 100+ GB |
| Network | Any | Any |

## Software Requirements

### Operating System

#### Edge Devices

- **Custom NeuroLinux Image**: Built with Yocto Project
- **Alternative OS**: Ubuntu 20.04 LTS or newer, Debian 11 or newer

#### Cloud Deployment

- Ubuntu 20.04 LTS or newer
- Debian 11 or newer
- CentOS 8 or newer
- Amazon Linux 2 or newer

#### Development Environment

- Linux: Ubuntu 20.04 LTS or newer, Debian 11 or newer
- macOS: 11 (Big Sur) or newer
- Windows: 10 or newer with WSL2

### Dependencies

#### Core Dependencies

- **Docker**: 20.10.0 or newer
- **Docker Compose**: 2.0.0 or newer
- **Python**: 3.8 or newer
- **Rust**: 1.60.0 or newer (for building from source)
- **Git**: 2.25.0 or newer

#### Optional Dependencies

- **CUDA**: 11.0 or newer (for GPU acceleration)
- **TensorRT**: 8.0 or newer (for optimized inference)
- **OpenCL**: 2.0 or newer (for heterogeneous computing)

### Network Requirements

- **Ports**: Various ports need to be open for communication:
  - 8000: NeuroHub API
  - 8001: NeuroGrid API
  - 8002: NeuroStore API
  - 4001: NeuroGrid P2P
  - 80/443: Web interfaces
  - 5432: PostgreSQL (internal)
  - 6379: Redis (internal)

- **Connectivity**:
  - Edge devices need outbound internet access for updates
  - Cloud controller needs stable IP address
  - Mesh network requires UDP hole punching or port forwarding

## Deployment-Specific Requirements

### Docker Deployment

For running NeuroLinux in Docker containers:

| Component | Minimum Requirement | Recommended Requirement |
|-----------|---------------------|-------------------------|
| Docker Engine | 20.10.0+ | 23.0.0+ |
| Docker Compose | 2.0.0+ | 2.10.0+ |
| RAM | 8 GB | 16+ GB |
| Storage | 20 GB | 50+ GB |

### Yocto Build Environment

For building custom NeuroLinux images:

| Component | Minimum Requirement | Recommended Requirement |
|-----------|---------------------|-------------------------|
| CPU | 4 cores | 8+ cores |
| RAM | 16 GB | 32+ GB |
| Storage | 100 GB | 200+ GB |
| OS | Ubuntu 20.04 LTS or newer | Ubuntu 22.04 LTS |

### Cluster Deployment

For deploying NeuroLinux across multiple nodes:

| Component | Minimum Requirement |
|-----------|---------------------|
| Nodes | 3+ |
| Network | Gigabit Ethernet |
| Load Balancer | Required for API endpoints |
| Shared Storage | Optional for persistent data |

## Hardware Compatibility

### Tested Devices

NeuroLinux has been tested on the following devices:

- **Single-Board Computers**:
  - Raspberry Pi 3 Model B+
  - Raspberry Pi 4 Model B (2GB, 4GB, 8GB)
  - NVIDIA Jetson Nano
  - NVIDIA Jetson Xavier NX
  - BeagleBone Black

- **Edge Devices**:
  - Intel NUC
  - ODROID-XU4
  - Rock Pi 4
  - Khadas VIM3

- **Cloud Platforms**:
  - AWS EC2
  - Google Cloud Compute
  - Azure VMs
  - Digital Ocean Droplets

### Sensors and Peripherals

NeuroLinux supports various sensors and peripherals:

- **Cameras**:
  - USB webcams
  - Raspberry Pi Camera Module
  - MIPI CSI cameras
  - IP cameras

- **Sensors**:
  - GPIO sensors
  - I2C sensors
  - SPI sensors
  - USB sensors

- **Actuators**:
  - Servos
  - Motors
  - Relays
  - GPIO outputs

## Next Steps

- [Quick Start Guide](quick-start.md): Get up and running quickly
- [Docker Deployment](../../DOCKER_DEPLOYMENT.md): Deploy using Docker
- [Yocto Build Guide](../installation/yocto-build.md): Build a custom image
