# NeuroLinux OS

**Native Operating System for Edge AI & Robotics**

A custom Linux distribution built for Raspberry Pi 5, optimized for NIS Protocol agents, real-time sensor processing, and CAN bus communication.

## Features

- 🚀 **Fast Boot** - Under 10 seconds to desktop
- 🧠 **Pre-integrated AI Stack** - NIS Protocol, vision, voice agents
- 🎨 **Custom UI** - NeuroHub dashboard in kiosk mode
- 🔌 **Hardware Ready** - Camera, CAN bus, GPIO pre-configured
- 💾 **Robust Storage** - Read-only root filesystem, overlay for writes
- 🔄 **OTA Updates** - A/B partition scheme for safe updates

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    NeuroLinux OS v1.0                    │
├─────────────────────────────────────────────────────────┤
│  NeuroHub UI (Chromium Kiosk)  │  Terminal  │  Settings │
├─────────────────────────────────────────────────────────┤
│                 Wayland (labwc compositor)               │
├─────────────────────────────────────────────────────────┤
│  neurokernel  │  NIS Protocol  │  CAN Service  │ Camera │
├─────────────────────────────────────────────────────────┤
│                      systemd                             │
├─────────────────────────────────────────────────────────┤
│               Linux Kernel 6.6 LTS (aarch64)             │
├─────────────────────────────────────────────────────────┤
│                  Raspberry Pi 5 (BCM2712)                │
└─────────────────────────────────────────────────────────┘
```

## Supported Hardware

| Device | Interface | Status |
|--------|-----------|--------|
| Raspberry Pi Camera 3 | CSI | ✅ Supported |
| Arduino + MCP2515 CAN Shield | USB Serial (SLCAN) | ✅ Supported |
| Longan Labs Serial CAN v1.2 | UART (SLCAN) | ✅ Supported |
| SocketCAN (MCP2515 SPI) | Native Linux | ✅ Supported |
| ESP32 | USB/WiFi | 🟡 Planned |
| GPIO Sensors | I2C/SPI | ✅ Supported |

## CAN Bus Configuration

NeuroLinux supports multiple CAN interfaces. Only one runs at a time.

### Quick Setup

```bash
# Interactive setup
neuroctl can setup

# Or directly select interface
neuroctl can use arduino    # Arduino + CAN Shield (USB)
neuroctl can use longan     # Longan Serial CAN (UART)
neuroctl can use socketcan  # Native SocketCAN
neuroctl can use none       # Disable CAN
```

### CAN Commands

```bash
neuroctl can status   # Show current status
neuroctl can detect   # Detect available hardware
neuroctl can test     # Test current interface
neuroctl can restart  # Restart CAN service
```

### Hardware Wiring

**Arduino + MCP2515 CAN Shield:**
- Connect Arduino to Pi via USB
- Upload `arduino/neurolinux_can_bridge.ino` firmware
- CAN-H/CAN-L to vehicle/robot

**Longan Labs Serial CAN v1.2:**
| Longan Pin | Pi 5 Pin |
|------------|----------|
| VCC | Pin 2 (5V) |
| GND | Pin 6 (GND) |
| TX | Pin 10 (GPIO15/RX) |
| RX | Pin 8 (GPIO14/TX) |

## Building

### Prerequisites

- Linux host (Ubuntu 22.04+ recommended) or Docker
- 50GB free disk space
- 8GB+ RAM

### Quick Build

```bash
./build.sh --target raspberrypi5
```

### Docker Build (any OS)

```bash
docker build -t neurolinux-builder .
docker run -v $(pwd)/output:/output neurolinux-builder
```

## Flashing

```bash
# Write to SD card (replace sdX with your device)
sudo dd if=output/neurolinux-pi5.img of=/dev/sdX bs=4M status=progress
sync
```

## Default Credentials

- **User**: `neuro`
- **Password**: `neurolinux`
- **SSH**: Enabled on port 22

## Directory Structure

```
neurolinux-os/
├── buildroot/           # Buildroot external tree
│   ├── board/           # Board-specific files
│   ├── configs/         # Defconfig files
│   ├── package/         # Custom packages
│   └── overlay/         # Root filesystem overlay
├── branding/            # Logos, splash screens
├── services/            # systemd service files
├── ui/                  # NeuroHub UI build
└── build.sh             # Main build script
```

## License

Apache 2.0 - See LICENSE file
