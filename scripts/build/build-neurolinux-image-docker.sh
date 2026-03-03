#!/bin/bash

###############################################################################
# NeuroLinux - Full Image Build Script
# This script builds a complete NeuroLinux image using Docker
###############################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}======================================"
echo "NeuroLinux Full Image Build"
echo "======================================${NC}"
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker not found${NC}"
    echo "Please install Docker Desktop: https://www.docker.com/products/docker-desktop"
    exit 1
fi

echo -e "${GREEN}✓ Docker found${NC}"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo -e "${YELLOW}⚠️  docker-compose not found, using 'docker compose'${NC}"
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

# Auto-detect system resources and set defaults
if [ -z "$DOCKER_CPUS" ]; then
    if command -v nproc &> /dev/null; then
        # Linux/WSL
        AVAILABLE_CPUS=$(nproc)
    elif command -v sysctl &> /dev/null; then
        # macOS
        AVAILABLE_CPUS=$(sysctl -n hw.ncpu)
    else
        AVAILABLE_CPUS=4
    fi
    
    # Use 75% of available CPUs, minimum 2, maximum 16
    DOCKER_CPUS=$(( AVAILABLE_CPUS * 3 / 4 ))
    [ $DOCKER_CPUS -lt 2 ] && DOCKER_CPUS=2
    [ $DOCKER_CPUS -gt 16 ] && DOCKER_CPUS=16
    
    export DOCKER_CPUS
fi

if [ -z "$DOCKER_MEMORY" ]; then
    if [ -f /proc/meminfo ]; then
        # Linux/WSL
        TOTAL_MEM_KB=$(grep MemTotal /proc/meminfo | awk '{print $2}')
        TOTAL_MEM_GB=$(( TOTAL_MEM_KB / 1024 / 1024 ))
    elif command -v sysctl &> /dev/null; then
        # macOS
        TOTAL_MEM_B=$(sysctl -n hw.memsize)
        TOTAL_MEM_GB=$(( TOTAL_MEM_B / 1024 / 1024 / 1024 ))
    else
        TOTAL_MEM_GB=8
    fi
    
    # Use 75% of available memory, minimum 4GB, maximum 32GB
    DOCKER_MEMORY=$(( TOTAL_MEM_GB * 3 / 4 ))
    [ $DOCKER_MEMORY -lt 4 ] && DOCKER_MEMORY=4
    [ $DOCKER_MEMORY -gt 32 ] && DOCKER_MEMORY=32
    
    export DOCKER_MEMORY="${DOCKER_MEMORY}G"
fi

# Configuration
MACHINE="${MACHINE:-raspberrypi4-64}"
IMAGE_NAME="${IMAGE_NAME:-neurolinux-image}"

echo ""
echo "Configuration:"
echo "  Machine: $MACHINE"
echo "  Image: $IMAGE_NAME"
echo "  Docker CPU Limit: $DOCKER_CPUS CPUs"
echo "  Docker Memory Limit: $DOCKER_MEMORY"
echo ""

# Create .env file for Docker Compose
echo "Creating .env file for Docker Compose..."
cat > phase1-runtime/.env << EOF
MACHINE=$MACHINE
DOCKER_CPUS=$DOCKER_CPUS
DOCKER_MEMORY=$DOCKER_MEMORY
EOF

# Build Docker image for Yocto
echo -e "${YELLOW}Building Docker image for Yocto...${NC}"
cd phase1-runtime
docker build -f Dockerfile.yocto -t neurolinux/yocto-builder:latest .

# Start container and build the full image
echo -e "${YELLOW}Starting Yocto build container and building image...${NC}"
echo ""
echo -e "${BLUE}======================================"
echo "IMPORTANT NOTES:"
echo "======================================${NC}"
echo "1. First build takes 2-4 hours and downloads 10-20GB"
echo "2. Subsequent builds are much faster (cached)"
echo "3. You can monitor progress in the container"
echo "4. Build artifacts in: ./build/tmp/deploy/images/"
echo ""

# Run build in container with non-interactive mode
$DOCKER_COMPOSE run --rm yocto-builder bash -c "
    echo '======================================'
    echo 'NeuroLinux Yocto Build Environment'
    echo '======================================'
    echo ''
    echo 'Setting up Yocto...'
    
    # Clone Poky if not exists
    if [ ! -d 'poky' ]; then
        echo 'Cloning Poky (Yocto reference distribution)...'
        git clone -b kirkstone https://git.yoctoproject.org/poky
    fi
    
    # Clone meta-raspberrypi if needed
    if [ ! -d 'meta-raspberrypi' ] && [[ '$MACHINE' == raspberrypi* ]]; then
        echo 'Cloning meta-raspberrypi...'
        git clone -b kirkstone https://git.yoctoproject.org/meta-raspberrypi
    fi
    
    # Clone meta-openembedded
    if [ ! -d 'meta-openembedded' ]; then
        echo 'Cloning meta-openembedded...'
        git clone -b kirkstone https://github.com/openembedded/meta-openembedded.git
    fi
    
    # Initialize build environment
    source poky/oe-init-build-env build
    
    # Add our layer
    bitbake-layers add-layer ../meta-neurolinux || true
    bitbake-layers add-layer ../meta-openembedded/meta-oe || true
    bitbake-layers add-layer ../meta-openembedded/meta-python || true
    
    if [[ '$MACHINE' == raspberrypi* ]]; then
        bitbake-layers add-layer ../meta-raspberrypi || true
    fi
    
    # Configure build
    cat >> conf/local.conf << CONFEOF
MACHINE = \"$MACHINE\"
BB_NUMBER_THREADS = \"$DOCKER_CPUS\"
PARALLEL_MAKE = \"-j $DOCKER_CPUS\"

# Enable systemd
DISTRO_FEATURES:append = \" systemd\"
VIRTUAL-RUNTIME_init_manager = \"systemd\"
VIRTUAL-RUNTIME_initscripts = \"\"
DISTRO_FEATURES_BACKFILL_CONSIDERED = \"sysvinit\"

# Package management
PACKAGE_CLASSES ?= \"package_rpm\"

# Additional features
EXTRA_IMAGE_FEATURES ?= \"debug-tweaks ssh-server-openssh\"
CONFEOF
    
    echo ''
    echo 'Build configuration complete!'
    echo 'Starting NeuroLinux image build...'
    echo ''
    
    # Build the image
    time bitbake $IMAGE_NAME
    
    echo ''
    echo 'Build completed!'
    echo 'Image files can be found in:'
    echo '  build/tmp/deploy/images/$MACHINE/'
    echo ''
"

cd ..

echo ""
echo -e "${GREEN}======================================"
echo "Build Process Complete!"
echo "======================================${NC}"
echo ""
echo "Your NeuroLinux image files should be in:"
echo "  phase1-runtime/build/tmp/deploy/images/$MACHINE/"
echo ""
echo "To run the image in QEMU (if you built for qemu targets):"
echo "  cd phase1-runtime"
echo "  $DOCKER_COMPOSE run --rm yocto-builder runqemu"
echo ""
echo "To create a bootable SD card (for Raspberry Pi):"
echo "  1. Find the .wic.bz2 file in the images directory"
echo "  2. Decompress: bunzip2 neurolinux-image-$MACHINE.wic.bz2"
echo "  3. Flash to SD card: sudo dd if=neurolinux-image-$MACHINE.wic of=/dev/sdX bs=4M status=progress"
echo "     (replace /dev/sdX with your SD card device)"
echo ""
