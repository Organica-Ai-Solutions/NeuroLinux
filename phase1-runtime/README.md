# Phase 1: NeuroLinux Runtime (Custom Linux Image)

## Overview

Phase 1 focuses on creating a custom Linux image using Yocto Project or Buildroot that embeds the NIS Protocol and all dependencies as a bootable, optimized runtime for edge devices.

## Goals

1. Create custom Linux image with NIS embedded
2. Define Yocto layer (meta-neurolinux)
3. Integrate systemd services for auto-launch
4. Optimize for low memory, fast boot, and edge devices
5. Test on target hardware platforms

## Tools & Technologies

- **Yocto Project**: Linux distribution builder
- **OpenEmbedded**: Build framework
- **Buildroot**: Alternative build system (simpler)
- **BitBake**: Build engine
- **systemd**: Service management

## Implementation Steps

### 1. Create meta-neurolinux Layer

```bash
# Initialize Yocto environment
git clone https://git.yoctoproject.net/poky
cd poky
git checkout kirkstone  # LTS release

# Create custom layer
bitbake-layers create-layer meta-neurolinux
```

### 2. Write NIS Protocol Recipe

File: `meta-neurolinux/recipes-nis/nis-protocol/nis-protocol.bb`

```bitbake
SUMMARY = "NIS Protocol v3.2.x - Cognitive AI System"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://LICENSE;md5=..."

SRC_URI = "file:///home/user/Desktop/NIS_Protocol"

DEPENDS = "python3 python3-pip redis kafka"
RDEPENDS_${PN} = "python3 python3-fastapi python3-pytorch"

do_install() {
    install -d ${D}${bindir}
    install -d ${D}${libdir}/nis_protocol
    cp -r ${S}/* ${D}${libdir}/nis_protocol/
}
```

### 3. systemd Service Integration

File: `meta-neurolinux/recipes-nis/nis-protocol/files/nis_protocol.service`

```ini
[Unit]
Description=NIS Protocol Cognitive System
After=network.target redis.service

[Service]
Type=simple
User=nis
ExecStart=/usr/bin/python3 /usr/lib/nis_protocol/main.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 4. Image Definition

File: `meta-neurolinux/recipes-core/images/neurolinux-image.bb`

```bitbake
require recipes-core/images/core-image-minimal.bb

DESCRIPTION = "NeuroLinux - Cognitive Computing Runtime"

IMAGE_INSTALL += "\
    nis-protocol \
    python3 \
    python3-pip \
    redis \
    zeromq \
    sqlite3 \
    systemd \
    openssh \
    "

IMAGE_FEATURES += "ssh-server-openssh"

# Optimization
IMAGE_FSTYPES = "ext4 tar.gz wic wic.bmap"
IMAGE_ROOTFS_SIZE = "512000"  # 512MB

# Boot optimization
PACKAGECONFIG_append_pn-systemd = " networkd resolved"
```

### 5. Build Process

```bash
# Set up environment
source oe-init-build-env build-neurolinux

# Add meta-neurolinux layer
bitbake-layers add-layer ../meta-neurolinux

# Configure for target (example: Raspberry Pi 4)
echo 'MACHINE = "raspberrypi4-64"' >> conf/local.conf

# Build image
bitbake neurolinux-image

# Output: tmp/deploy/images/raspberrypi4-64/neurolinux-image-*.wic
```

### 6. Target Hardware Testing

#### Raspberry Pi 4/5
```bash
# Flash image
sudo dd if=neurolinux-image.wic of=/dev/sdX bs=4M status=progress
sync
```

#### NVIDIA Jetson
```bash
# Use NVIDIA SDK Manager or flash script
sudo ./flash.sh jetson-xavier-nx-devkit mmcblk0p1
```

#### Intel NUC / x86_64
```bash
# Create bootable USB
sudo dd if=neurolinux-image.wic of=/dev/sdX bs=4M
```

## Directory Structure

```
phase1-runtime/
├── README.md                     # This file
├── meta-neurolinux/             # Yocto layer
│   ├── conf/
│   │   └── layer.conf
│   ├── recipes-nis/
│   │   └── nis-protocol/
│   │       ├── nis-protocol.bb
│   │       └── files/
│   │           └── nis_protocol.service
│   ├── recipes-core/
│   │   └── images/
│   │       └── neurolinux-image.bb
│   └── recipes-support/
│       ├── python/              # Python packages
│       └── ai-frameworks/       # PyTorch, etc.
├── buildroot-config/            # Alternative: Buildroot
│   └── neurolinux_defconfig
├── build_neurolinux_image.sh    # Build automation script
├── flash_image.sh               # Flash to hardware script
└── test_image.sh                # Testing script
```

## Optimization Strategies

### 1. Size Optimization
- Remove unnecessary packages
- Strip debug symbols
- Use musl libc instead of glibc (optional)
- Compress file system (squashfs)

### 2. Boot Time Optimization
- Parallel service startup
- Remove unnecessary services
- Optimize kernel config
- Use initramfs

### 3. Performance Optimization
- CPU governor settings
- Memory tuning (swappiness, etc.)
- I/O scheduler optimization
- Real-time kernel (PREEMPT_RT)

### 4. Power Optimization
- CPU frequency scaling
- Suspend unused peripherals
- Power-efficient drivers
- Wake-on-demand services

## Testing Checklist

- [ ] Image builds successfully
- [ ] Image boots on target hardware
- [ ] NIS Protocol service starts automatically
- [ ] All dependencies are met
- [ ] Network connectivity works
- [ ] SSH access available
- [ ] Resource usage within targets (< 512MB)
- [ ] Boot time < 5 seconds
- [ ] NIS APIs respond correctly
- [ ] Hardware interfaces functional

## Deliverables

1. **meta-neurolinux/** - Complete Yocto layer
2. **neurolinux-runtime.img** - Bootable image
3. **nis_protocol.service** - systemd service
4. **deployment_guide.md** - Deployment documentation
5. **build_automation/** - Build scripts
6. **test_suite/** - Testing framework

## Timeline

**Duration**: 6 weeks

- Week 3-4: Yocto setup and recipe development
- Week 5-6: Image building and optimization
- Week 7: Hardware testing (RPi, Jetson)
- Week 8: Documentation and polish

## Hardware Requirements (Development)

- **Build Machine**:
  - Ubuntu 20.04+ or similar
  - 16GB+ RAM (32GB recommended)
  - 100GB+ free disk space
  - Multi-core CPU

- **Target Devices**:
  - Raspberry Pi 4 (4GB+)
  - NVIDIA Jetson Nano/Xavier
  - Intel NUC or similar x86_64

## Next Steps

Once Phase 1 is complete, proceed to Phase 2: NeuroKernel Layer development.

## Resources

- [Yocto Project Documentation](https://docs.yoctoproject.org/)
- [Buildroot User Manual](https://buildroot.org/docs.html)
- [systemd Documentation](https://systemd.io/)
- [Raspberry Pi Documentation](https://www.raspberrypi.com/documentation/)
- [NVIDIA Jetson Developer Guide](https://developer.nvidia.com/embedded-computing)
