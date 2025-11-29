#!/bin/bash
#
# NeuroLinux Image Build Script
# This script builds the NeuroLinux image using the Yocto Project
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}======================================"
echo "NeuroLinux Yocto Build"
echo "======================================${NC}"
echo ""

# Check for dependencies
DEPS=(git python3 make gcc)
for dep in "${DEPS[@]}"; do
    if ! command -v $dep &> /dev/null; then
        echo -e "${RED}Error: $dep not found${NC}"
        echo "Please install all required dependencies."
        exit 1
    fi
done

echo -e "${GREEN}✓ All dependencies found${NC}"

# Configuration
MACHINE="${MACHINE:-raspberrypi4-64}"
IMAGE_NAME="${IMAGE_NAME:-neurolinux-image}"
THREADS=$(nproc)

echo ""
echo "Configuration:"
echo "  Machine: $MACHINE"
echo "  Image: $IMAGE_NAME"
echo "  Build threads: $THREADS"
echo ""

# Clone Poky if not exists
if [ ! -d 'poky' ]; then
    echo -e "${YELLOW}Cloning Poky (Yocto reference distribution)...${NC}"
    git clone -b kirkstone https://git.yoctoproject.org/poky
fi

# Clone meta-raspberrypi if needed
if [ ! -d 'meta-raspberrypi' ] && [[ "$MACHINE" == raspberrypi* ]]; then
    echo -e "${YELLOW}Cloning meta-raspberrypi...${NC}"
    git clone -b kirkstone https://git.yoctoproject.org/meta-raspberrypi
fi

# Clone meta-openembedded
if [ ! -d 'meta-openembedded' ]; then
    echo -e "${YELLOW}Cloning meta-openembedded...${NC}"
    git clone -b kirkstone https://github.com/openembedded/meta-openembedded.git
fi

# Initialize build environment
echo -e "${YELLOW}Initializing build environment...${NC}"
source poky/oe-init-build-env build

# Add our layers
echo -e "${YELLOW}Adding layers...${NC}"
bitbake-layers add-layer ../meta-neurolinux || true
bitbake-layers add-layer ../meta-openembedded/meta-oe || true
bitbake-layers add-layer ../meta-openembedded/meta-python || true

if [[ "$MACHINE" == raspberrypi* ]]; then
    bitbake-layers add-layer ../meta-raspberrypi || true
fi

# Configure build
echo -e "${YELLOW}Configuring build...${NC}"
cat >> conf/local.conf << EOF
MACHINE = "${MACHINE}"
BB_NUMBER_THREADS = "${THREADS}"
PARALLEL_MAKE = "-j ${THREADS}"

# Enable systemd
DISTRO_FEATURES:append = " systemd"
VIRTUAL-RUNTIME_init_manager = "systemd"
VIRTUAL-RUNTIME_initscripts = ""
DISTRO_FEATURES_BACKFILL_CONSIDERED = "sysvinit"

# Package management
PACKAGE_CLASSES ?= "package_rpm"

# Additional features
EXTRA_IMAGE_FEATURES ?= "debug-tweaks ssh-server-openssh"
EOF

# Build the image
echo -e "${YELLOW}Building NeuroLinux image...${NC}"
echo -e "${BLUE}======================================"
echo "Build started at $(date)"
echo "This may take several hours for a clean build."
echo "======================================${NC}"
echo ""

time bitbake $IMAGE_NAME

echo ""
echo -e "${GREEN}======================================"
echo "Build completed at $(date)"
echo "======================================${NC}"
echo ""
echo "Image files can be found in:"
echo "  build/tmp/deploy/images/$MACHINE/"
echo ""