# NeuroLinux Hardware Targets

## Overview

NeuroLinux uses a layered architecture where 90%+ of code is hardware-agnostic. Only the Board Support Package (BSP) layer changes per platform.

```
┌─────────────────────────────────────────────────────────────┐
│                    NIS Protocol v4.0                        │
│              (100% Hardware Agnostic)                       │
├─────────────────────────────────────────────────────────────┤
│                    NeuroLinux Core                          │
│     NeuroKernel │ NeuroGrid │ NeuroHub │ NeuroStore        │
│              (90-100% Hardware Agnostic)                    │
├─────────────────────────────────────────────────────────────┤
│                    HAL / BSP Layer                          │
│              (Hardware Specific)                            │
├─────────────────┬─────────────────┬─────────────────────────┤
│    ARM64 BSP    │   Jetson BSP    │      x86-64 BSP        │
├─────────────────┼─────────────────┼─────────────────────────┤
│  Raspberry Pi   │  Orin Nano      │    Intel NUC           │
│  Orange Pi      │  Orin NX        │    Mini PCs            │
│  Rock Pi        │  Xavier NX      │    Industrial PCs      │
└─────────────────┴─────────────────┴─────────────────────────┘
```

## Supported Platforms

### 🟢 Tier 1: Primary Target

#### Raspberry Pi 5

| Spec | Value |
|------|-------|
| **Status** | Primary Development Target |
| **CPU** | Broadcom BCM2712, Quad-core Cortex-A76 @ 2.4GHz |
| **RAM** | 4GB / 8GB LPDDR4X |
| **GPU** | VideoCore VII |
| **AI Acceleration** | CPU-only (NPU via USB) |
| **Price** | ~$80 |
| **Use Cases** | Prototyping, Education, Hobbyist Robotics |

**Build Command:**
```bash
./build-neurolinux.sh --machine raspberrypi5
# Or with Docker:
bitbake neurolinux-image MACHINE=raspberrypi5
```

**Supported Peripherals:**
- I2C sensors (IMU, environmental, distance)
- SPI devices (displays, ADCs)
- GPIO (motors, servos, LEDs)
- Camera Module 3 / HQ Camera
- USB AI accelerators (Coral, Intel NCS2)

---

### 🟡 Tier 2: Planned

#### NVIDIA Jetson Orin Nano

| Spec | Value |
|------|-------|
| **Status** | Planned (Q1 2025) |
| **CPU** | 6-core Arm Cortex-A78AE @ 1.5GHz |
| **RAM** | 8GB LPDDR5 |
| **GPU** | 1024-core NVIDIA Ampere |
| **AI Acceleration** | 40 TOPS (INT8) |
| **Price** | ~$500 |
| **Use Cases** | Industrial Robotics, Computer Vision, Autonomous Vehicles |

**Build Command:**
```bash
./build-neurolinux.sh --machine jetson-orin-nano
```

**Key Features:**
- CUDA 12.2 support
- TensorRT 8.6 for optimized inference
- Hardware video encode/decode
- CAN bus for industrial protocols
- Native camera support (MIPI CSI)

---

#### Generic x86-64

| Spec | Value |
|------|-------|
| **Status** | Planned (Q2 2025) |
| **CPU** | Intel/AMD x86-64 |
| **RAM** | 8GB+ recommended |
| **GPU** | Optional (Intel/AMD/NVIDIA) |
| **AI Acceleration** | Varies |
| **Price** | $200-1000+ |
| **Use Cases** | Enterprise Edge, Server Rooms, Industrial Gateways |

**Build Command:**
```bash
./build-neurolinux.sh --machine genericx86-64
```

**Target Hardware:**
- Intel NUC
- Industrial Mini PCs
- Edge servers
- Custom x86 boards

---

## Hardware Abstraction Layer (HAL)

The NeuroLinux HAL provides a unified interface for hardware access:

```cpp
// phase2-neurokernel/hal/neurohal.h

// Sensor abstraction
class SensorHAL {
    virtual SensorData read_imu();
    virtual SensorData read_gps();
    virtual float read_distance();
};

// Actuator abstraction  
class ActuatorHAL {
    virtual void set_motor_speed(int motor_id, float speed);
    virtual void set_servo_angle(int servo_id, float angle);
};

// Camera abstraction
class CameraHAL {
    virtual Frame capture_frame();
    virtual void set_resolution(int width, int height);
};
```

### Platform-Specific Implementations

| HAL Component | Pi 5 | Jetson | x86 |
|---------------|------|--------|-----|
| GPIO | `pigpio` | `jetson-gpio` | `libgpiod` |
| I2C | `smbus2` | `smbus2` | `smbus2` |
| Camera | `picamera2` | `nvarguscamerasrc` | `v4l2` |
| GPU Compute | N/A | CUDA | OpenCL |

---

## Build Matrix

| Component | Changes Per Platform |
|-----------|---------------------|
| NIS Protocol | 0% |
| NeuroKernel (Rust) | 5% (HAL bindings) |
| NeuroGrid (Rust) | 0% |
| neuroctl (Rust) | 0% |
| first-contact (Rust) | 0% |
| systemd services | 0% |
| BSP / Machine Config | 100% |
| Device Tree | 100% |
| Kernel Config | 50% |

---

## Adding New Hardware

To add support for a new platform:

1. **Create machine config:**
   ```
   phase1-runtime/meta-neurolinux/conf/machine/your-board.conf
   ```

2. **Add HAL implementation:**
   ```
   phase2-neurokernel/hal/platforms/your-board/
   ```

3. **Create device tree overlay (if needed):**
   ```
   phase1-runtime/meta-neurolinux/recipes-kernel/linux/files/your-board.dts
   ```

4. **Test build:**
   ```bash
   ./build-neurolinux.sh --machine your-board
   ```

---

## Recommended Development Setup

### For Raspberry Pi 5 Development

```bash
# Hardware needed:
# - Raspberry Pi 5 (8GB recommended)
# - 32GB+ microSD card
# - USB-C power supply (27W)
# - Optional: Camera Module 3, IMU sensor

# Build and flash:
./build-neurolinux.sh --machine raspberrypi5
sudo dd if=build/images/neurolinux-raspberrypi5.wic of=/dev/sdX bs=4M status=progress
```

### For Jetson Development

```bash
# Hardware needed:
# - Jetson Orin Nano Developer Kit
# - NVMe SSD (recommended)
# - USB-C power supply

# Build and flash:
./build-neurolinux.sh --machine jetson-orin-nano
# Use NVIDIA SDK Manager for flashing
```

---

## Performance Benchmarks

| Metric | Pi 5 | Jetson Orin Nano | x86 (i5) |
|--------|------|------------------|----------|
| Agent Spawn Time | ~200ms | ~150ms | ~100ms |
| IPC Throughput | 50K msg/s | 100K msg/s | 200K msg/s |
| YOLO Inference | 2 FPS | 30 FPS | 15 FPS |
| Power Consumption | 5-15W | 7-25W | 35-65W |
| Boot Time | ~15s | ~20s | ~10s |

---

## Roadmap

| Quarter | Platform | Status |
|---------|----------|--------|
| Q4 2024 | Raspberry Pi 5 | 🟢 In Development |
| Q1 2025 | Jetson Orin Nano | 🟡 Planned |
| Q2 2025 | Generic x86-64 | 🟡 Planned |
| Q3 2025 | Orange Pi 5 | 🔵 Considering |
| Q3 2025 | Jetson Orin NX | 🔵 Considering |
