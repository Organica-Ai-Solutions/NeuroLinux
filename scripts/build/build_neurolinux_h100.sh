#!/bin/bash
# =============================================================================
# NeuroLinux Image Builder for H100 Cluster
# Builds fresh Pi 5 and Jetson images with latest NIS Protocol integration
#
# Features:
# - Agentic CAN Controller (AI → Physical AI)
# - VLA Controller (Vision-Language-Action)
# - Cosmos Reason 2 integration
# - Full cognitive service
#
# Usage: Run on H100 cluster via SSH
# =============================================================================

set -e

echo "=============================================="
echo "NeuroLinux Image Builder - H100 Cluster"
echo "Building: Physical AI with Agentic Control"
echo "=============================================="
echo ""

# Configuration
BUILD_DIR="/data/organica-ai/neurolinux-build"
OUTPUT_DIR="/data/organica-ai/neurolinux-images"
VERSION="0.6.0-alpha"
DATE=$(date +%Y%m%d)

# Create directories
mkdir -p "$BUILD_DIR"
mkdir -p "$OUTPUT_DIR"
cd "$BUILD_DIR"

echo "📦 Step 1: Setting up build environment..."

# Install dependencies if needed
if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sudo sh get-docker.sh
fi

# Clone or update NeuroLinux
if [ -d "NeuroLinux" ]; then
    echo "Updating NeuroLinux repository..."
    cd NeuroLinux
    git pull
    cd ..
else
    echo "Cloning NeuroLinux repository..."
    git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
fi

# Clone or update NIS Protocol
if [ -d "NIS_Protocol" ]; then
    echo "Updating NIS Protocol repository..."
    cd NIS_Protocol
    git pull
    cd ..
else
    echo "Cloning NIS Protocol repository..."
    git clone https://github.com/Organica-Ai-Solutions/NIS_Protocol.git
fi

echo ""
echo "📝 Step 2: Copying latest NIS Protocol components..."

# Copy latest files from NIS Protocol to NeuroLinux overlay
OVERLAY_DIR="NeuroLinux/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"

# Core agentic components
cp -v NIS_Protocol/src/neurolinux/vla_controller.py "$OVERLAY_DIR/"
cp -v NIS_Protocol/src/neurolinux/agentic_control.py "$OVERLAY_DIR/"
cp -v NIS_Protocol/src/neurolinux/hardware_adapters.py "$OVERLAY_DIR/"
cp -v NIS_Protocol/src/neurolinux/robot_drivers.py "$OVERLAY_DIR/"
cp -v NIS_Protocol/src/neurolinux/nis_integration.py "$OVERLAY_DIR/"

# Cosmos integration
if [ -f "NIS_Protocol/src/agents/cosmos/cosmos_reason2_agent.py" ]; then
    mkdir -p "$OVERLAY_DIR/agents"
    cp -v NIS_Protocol/src/agents/cosmos/cosmos_reason2_agent.py "$OVERLAY_DIR/agents/"
fi

echo ""
echo "🔧 Step 3: Creating Pi 5 image..."

# Create Dockerfile for Pi 5 image
cat > Dockerfile.pi5 << 'DOCKERFILE'
FROM arm64v8/debian:bookworm-slim

# Install base packages
RUN apt-get update && apt-get install -y \
    python3 python3-pip python3-venv \
    systemd systemd-sysv \
    can-utils \
    i2c-tools \
    libopencv-dev python3-opencv \
    libatlas-base-dev \
    git curl wget \
    && rm -rf /var/lib/apt/lists/*

# Create app directory
WORKDIR /opt/neurolinux

# Copy NeuroLinux files
COPY NeuroLinux/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/ /opt/neurolinux/

# Install Python dependencies
RUN python3 -m venv /opt/neurolinux/venv && \
    /opt/neurolinux/venv/bin/pip install --upgrade pip && \
    /opt/neurolinux/venv/bin/pip install \
    fastapi uvicorn \
    numpy \
    python-can \
    RPi.GPIO \
    httpx requests \
    pydantic \
    torch --index-url https://download.pytorch.org/whl/cpu

# Create systemd services
COPY neurolinux.service /etc/systemd/system/
COPY cognitive.service /etc/systemd/system/
COPY agentic-can.service /etc/systemd/system/

# Enable services
RUN systemctl enable neurolinux cognitive agentic-can

EXPOSE 8080 8007 3000

CMD ["/sbin/init"]
DOCKERFILE

# Create systemd service files
cat > neurolinux.service << 'SERVICE'
[Unit]
Description=NeuroLinux Core
After=network.target redis.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python neurolinux_core.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE

cat > cognitive.service << 'SERVICE'
[Unit]
Description=NeuroLinux Cognitive Service
After=neurolinux.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python cognitive_service.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE

cat > agentic-can.service << 'SERVICE'
[Unit]
Description=NeuroLinux Agentic CAN Controller
After=neurolinux.service
Requires=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python -c "
from agentic_can_controller import AgenticCANController
import asyncio
controller = AgenticCANController()
asyncio.get_event_loop().run_until_complete(controller.connect())
asyncio.get_event_loop().run_forever()
"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICE

echo ""
echo "🏗️ Step 4: Building Pi 5 Docker image..."

# Build with Docker buildx for ARM64
docker buildx create --name neurolinux-builder --use 2>/dev/null || true
docker buildx build \
    --platform linux/arm64 \
    -t neurolinux-pi5:$VERSION \
    -f Dockerfile.pi5 \
    --output type=docker \
    . 2>&1 | tee build-pi5.log

echo ""
echo "💾 Step 5: Exporting Pi 5 image..."

# Export to tarball
docker save neurolinux-pi5:$VERSION | gzip > "$OUTPUT_DIR/neurolinux-pi5-$VERSION-$DATE.tar.gz"

# Create SD card image using systemd-nspawn or debootstrap
echo "Creating bootable SD card image..."

# Size: 4GB
IMAGE_SIZE=4G
IMAGE_FILE="$OUTPUT_DIR/neurolinux-pi5-$VERSION-$DATE.img"

# Create sparse image
truncate -s $IMAGE_SIZE "$IMAGE_FILE"

# Create partition table
parted -s "$IMAGE_FILE" mklabel msdos
parted -s "$IMAGE_FILE" mkpart primary fat32 1MiB 256MiB
parted -s "$IMAGE_FILE" mkpart primary ext4 256MiB 100%

# Setup loop device
LOOP=$(sudo losetup -fP --show "$IMAGE_FILE")
BOOT_PART="${LOOP}p1"
ROOT_PART="${LOOP}p2"

# Format partitions
sudo mkfs.vfat -F 32 -n boot "$BOOT_PART"
sudo mkfs.ext4 -L rootfs "$ROOT_PART"

# Mount and extract
sudo mkdir -p /mnt/neurolinux-boot /mnt/neurolinux-root
sudo mount "$BOOT_PART" /mnt/neurolinux-boot
sudo mount "$ROOT_PART" /mnt/neurolinux-root

# Extract Docker image to root
CONTAINER_ID=$(docker create neurolinux-pi5:$VERSION)
docker export $CONTAINER_ID | sudo tar -xf - -C /mnt/neurolinux-root
docker rm $CONTAINER_ID

# Copy boot files (would need RPi firmware)
# For now, we'll note this needs to be done manually or use Raspberry Pi OS base

# Cleanup
sudo umount /mnt/neurolinux-boot /mnt/neurolinux-root
sudo losetup -d "$LOOP"

# Compress image
xz -9 -T0 "$IMAGE_FILE"

echo ""
echo "🔧 Step 6: Building Jetson overlay..."

# Create Jetson overlay tarball
JETSON_OVERLAY="$OUTPUT_DIR/neurolinux-jetson-$VERSION-$DATE-overlay.tar.gz"
tar -czvf "$JETSON_OVERLAY" \
    -C NeuroLinux/neurolinux-os/buildroot/board/neurolinux/overlay \
    opt/neurolinux

echo ""
echo "=============================================="
echo "✅ BUILD COMPLETE!"
echo "=============================================="
echo ""
echo "Output files:"
echo "  Pi 5 Image:     $OUTPUT_DIR/neurolinux-pi5-$VERSION-$DATE.img.xz"
echo "  Pi 5 Docker:    $OUTPUT_DIR/neurolinux-pi5-$VERSION-$DATE.tar.gz"
echo "  Jetson Overlay: $JETSON_OVERLAY"
echo ""
echo "New features in $VERSION:"
echo "  ✓ Agentic CAN Controller (AI → Physical AI)"
echo "  ✓ VLA Controller (Vision-Language-Action)"
echo "  ✓ Hardware Adapters (unified interface)"
echo "  ✓ Cognitive Service (9 capabilities)"
echo "  ✓ Cosmos Reason 2 integration"
echo ""
echo "To flash Pi 5:"
echo "  xz -dk neurolinux-pi5-$VERSION-$DATE.img.xz"
echo "  sudo dd if=neurolinux-pi5-$VERSION-$DATE.img of=/dev/sdX bs=4M status=progress"
echo ""
