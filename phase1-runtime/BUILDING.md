# Building NeuroLinux Image - Complete Guide

## 🎯 Overview

This guide covers building a custom NeuroLinux image using Yocto Project. Since Yocto requires Linux, we provide multiple build options including Docker (works on macOS).

## ⚙️ Build Options

### Option 1: Docker (✅ Recommended for macOS)

**Advantages**:
- Works on macOS, Linux, Windows
- No VM required
- Isolated environment
- Easy cleanup

**Requirements**:
- Docker Desktop installed
- 16GB+ RAM
- 100GB+ free disk space
- Fast internet (first build downloads 10-20GB)

**Steps**:

```bash
# Navigate to phase1-runtime
cd ~/Desktop/NeuroLinux/phase1-runtime

# Build and start (automated)
./build-with-docker.sh

# Or manual:
docker-compose run --rm yocto-builder
cd build
bitbake neurolinux-image
```

**Build Time**:
- First build: 2-4 hours
- Subsequent builds: 30 minutes - 1 hour

### Option 2: Linux VM

**Requirements**:
- VirtualBox, Parallels, or VMware
- Ubuntu 20.04+ or Fedora 36+
- 4+ CPU cores allocated
- 16GB+ RAM allocated
- 100GB+ disk space

**Steps**:

```bash
# In Linux VM
cd ~/Desktop/NeuroLinux/phase1-runtime

# Install dependencies
sudo apt-get update
sudo apt-get install -y gawk wget git diffstat unzip \
    texinfo gcc-multilib build-essential chrpath socat \
    cpio python3 python3-pip python3-pexpect xz-utils \
    debianutils iputils-ping libsdl1.2-dev xterm

# Run build
./build_neurolinux_image.sh
```

### Option 3: Cloud Linux Instance

**Providers**:
- AWS EC2 (t3.2xlarge or larger)
- Azure VM (Standard_D8s_v3 or larger)
- DigitalOcean Droplet (16GB+ RAM)

**Steps**:

```bash
# SSH into instance
ssh user@your-instance

# Clone NeuroLinux
git clone <your-repo> NeuroLinux
cd NeuroLinux/phase1-runtime

# Install dependencies (Ubuntu)
sudo apt-get update && sudo apt-get install -y [dependencies]

# Build
./build_neurolinux_image.sh
```

## 📋 Build Process Details

### What Gets Built

1. **Base Linux System**
   - Minimal Linux kernel
   - Essential system utilities
   - systemd init system
   - Network stack

2. **NIS Protocol**
   - Python runtime
   - NIS cognitive modules
   - NeuroLinux bridge
   - Dependencies (ZeroMQ, etc.)

3. **systemd Services**
   - nis_protocol.service (auto-start)
   - SSH server
   - Network configuration

4. **Image Formats**
   - .wic (SD card image)
   - .ext4 (filesystem)
   - .tar.gz (rootfs archive)

### Directory Structure After Build

```
phase1-runtime/
├── build/
│   ├── conf/              # Build configuration
│   ├── tmp/
│   │   ├── deploy/
│   │   │   ├── images/
│   │   │   │   └── raspberrypi4-64/
│   │   │   │       ├── neurolinux-image-*.wic
│   │   │   │       ├── neurolinux-image-*.tar.gz
│   │   │   │       └── bzImage
│   └── sstate-cache/  # Build cache (reusable)
├── downloads/         # Downloaded sources (reusable)
└── poky/             # Yocto reference distribution
```

## 🔧 Customization

### Change Target Hardware

Edit `docker-compose.yml` or set environment variable:

```bash
# For Raspberry Pi 4
export MACHINE=raspberrypi4-64

# For Raspberry Pi 3
export MACHINE=raspberrypi3-64

# For Generic x86_64
export MACHINE=genericx86-64

# For Intel NUC
export MACHINE=intel-corei7-64
```

### Modify Image Size

Edit `meta-neurolinux/recipes-core/images/neurolinux-image.bb`:

```bitbake
IMAGE_ROOTFS_SIZE ?= "1024000"  # 1GB instead of 512MB
```

### Add Packages

Add to `neurolinux-image.bb`:

```bitbake
IMAGE_INSTALL:append = "\
    your-package-name \
"
```

### Configure NIS Protocol

Edit `conf/local.conf` in build directory:

```bash
# Custom NIS configuration
NIS_ENABLE_GPU = "1"
NIS_MEMORY_LIMIT = "1024"
NIS_LOG_LEVEL = "INFO"
```

## 🎛️ Build Configuration

### Parallel Build Settings

For faster builds, adjust in `conf/local.conf`:

```bash
# Use all CPU cores
BB_NUMBER_THREADS = "$(nproc)"
PARALLEL_MAKE = "-j $(nproc)"

# Or specific number
BB_NUMBER_THREADS = "8"
PARALLEL_MAKE = "-j 8"
```

### Disk Space Management

```bash
# Limit build cache
SSTATE_DIR = "${TOPDIR}/sstate-cache"
SSTATE_MIRRORS = "..."

# Clean old builds
bitbake -c cleanall neurolinux-image
```

## 📦 Deployment

### Flash to SD Card (Raspberry Pi)

```bash
# On macOS
diskutil list
sudo diskutil unmountDisk /dev/diskN
sudo dd if=neurolinux-image.wic of=/dev/rdiskN bs=4m
sudo diskutil eject /dev/diskN

# On Linux
sudo dd if=neurolinux-image.wic of=/dev/sdX bs=4M status=progress
sync
```

### Flash to eMMC (Jetson)

```bash
# Use NVIDIA SDK Manager or flash script
sudo ./flash.sh jetson-xavier-nx-devkit mmcblk0p1
```

### Network Boot (Advanced)

```bash
# Set up TFTP server
# Configure U-Boot for network boot
# Deploy kernel and rootfs via NFS
```

## 🐛 Troubleshooting

### Common Issues

**Issue**: Build fails with "Fetcher failure"
**Solution**: Check internet connection, retry download

**Issue**: Out of disk space
**Solution**: Clean build directory, free up space

**Issue**: Build hangs
**Solution**: Check system resources, reduce parallel threads

**Issue**: Package conflicts
**Solution**: Clean specific package: `bitbake -c cleanall package-name`

### Build Logs

```bash
# View build logs
cd build/tmp/work/

# Latest log
tail -f tmp/log/cooker/raspberrypi4-64/console-latest.log

# Specific package logs
cd tmp/work/raspberrypi4-64-poky-linux/nis-protocol/
cat temp/log.do_compile
```

### Clean Build

```bash
# Clean everything
rm -rf build downloads sstate-cache

# Clean specific package
bitbake -c cleanall nis-protocol

# Clean shared state
bitbake -c cleansstate neurolinux-image
```

## ⏱️ Build Timeline

### First Build
- Download sources: 30-60 minutes
- Compile toolchain: 30-60 minutes
- Build packages: 60-120 minutes  
- Create image: 10-20 minutes
- **Total**: 2-4 hours

### Subsequent Builds
- With cache: 30-60 minutes
- After config change: 10-30 minutes
- After recipe change: 20-40 minutes

## 📊 Resource Requirements

### Minimum
- CPU: 4 cores
- RAM: 8GB
- Disk: 50GB
- Build time: 4-6 hours

### Recommended
- CPU: 8+ cores
- RAM: 16GB+
- Disk: 100GB+ SSD
- Build time: 2-3 hours

### Optimal
- CPU: 16+ cores
- RAM: 32GB+
- Disk: 200GB+ NVMe SSD
- Build time: 1-2 hours

## ✅ Success Criteria

After successful build, you should have:

- [ ] neurolinux-image-*.wic file
- [ ] Bootable SD card/eMMC
- [ ] System boots to login prompt
- [ ] NIS Protocol service running
- [ ] Network connectivity working
- [ ] SSH access available

## 🚀 Next Steps

After successful build:

1. Flash image to target hardware
2. Boot and verify system
3. Test NIS Protocol services
4. Run performance benchmarks
5. Document any issues
6. Proceed to Phase 2 (NeuroKernel)

## 📚 Additional Resources

- [Yocto Project Manual](https://docs.yoctoproject.org/)
- [BitBake User Manual](https://docs.yoctoproject.org/bitbake/)
- [Raspberry Pi Documentation](https://www.raspberrypi.com/documentation/)
- [NeuroLinux Documentation](../docs/)

---

**Need Help?**
- Check build logs
- Review Yocto documentation  
- Ask in NeuroLinux community (coming soon)
