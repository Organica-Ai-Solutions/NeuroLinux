#!/bin/bash

###############################################################################
# NeuroLinux Phase 1 - Image Build Automation Script
# Builds custom Linux image with embedded NIS Protocol
###############################################################################

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}======================================"
echo "NeuroLinux Phase 1 - Image Builder"
echo "======================================${NC}"
echo ""

# Configuration
BUILD_SYSTEM="${BUILD_SYSTEM:-yocto}"  # yocto or buildroot
MACHINE="${MACHINE:-raspberrypi4-64}"
DISTRO="${DISTRO:-poky}"
PROJECT_ROOT="$HOME/Desktop/NeuroLinux"
PHASE1_DIR="$PROJECT_ROOT/phase1-runtime"
YOCTO_DIR="$PHASE1_DIR/yocto"
BUILD_DIR="$PHASE1_DIR/build"

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

# Check if running on Linux
if [[ "$OSTYPE" != "linux-gnu"* ]]; then
    echo -e "${RED}Error: This script must run on Linux${NC}"
    echo "Consider using Docker or a VM for macOS users"
    exit 1
fi

# Check disk space (need at least 50GB)
available_space=$(df -BG . | awk 'NR==2 {print $4}' | sed 's/G//')
if [ "$available_space" -lt 50 ]; then
    echo -e "${RED}Warning: Low disk space. Need at least 50GB free${NC}"
    echo "Available: ${available_space}GB"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check RAM (need at least 8GB, recommend 16GB)
total_ram=$(free -g | awk 'NR==2 {print $2}')
if [ "$total_ram" -lt 8 ]; then
    echo -e "${YELLOW}Warning: Low RAM. Recommend at least 16GB${NC}"
fi

echo -e "${GREEN}✓ Prerequisites checked${NC}"

# Function to set up Yocto
setup_yocto() {
    echo ""
    echo -e "${BLUE}Setting up Yocto Project...${NC}"
    
    mkdir -p "$YOCTO_DIR"
    cd "$YOCTO_DIR"
    
    # Clone Poky if not exists
    if [ ! -d "poky" ]; then
        echo "Cloning Poky (Yocto reference distribution)..."
        git clone -b kirkstone https://git.yoctoproject.net/poky
    fi
    
    # Clone meta-raspberrypi if needed
    if [[ "$MACHINE" == raspberrypi* ]]; then
        if [ ! -d "meta-raspberrypi" ]; then
            echo "Cloning meta-raspberrypi layer..."
            git clone -b kirkstone https://git.yoctoproject.net/meta-raspberrypi
        fi
    fi
    
    # Clone meta-python if needed
    if [ ! -d "meta-openembedded" ]; then
        echo "Cloning meta-openembedded..."
        git clone -b kirkstone https://github.com/openembedded/meta-openembedded.git
    fi
    
    echo -e "${GREEN}✓ Yocto setup complete${NC}"
}

# Function to create meta-neurolinux layer
create_meta_layer() {
    echo ""
    echo -e "${BLUE}Creating meta-neurolinux layer...${NC}"
    
    cd "$YOCTO_DIR"
    
    if [ ! -d "meta-neurolinux" ]; then
        mkdir -p meta-neurolinux/conf
        mkdir -p meta-neurolinux/recipes-nis/nis-protocol/files
        mkdir -p meta-neurolinux/recipes-core/images
        
        # Create layer.conf
        cat > meta-neurolinux/conf/layer.conf << 'LAYER'
# Layer configuration for meta-neurolinux
BBPATH .= ":${LAYERDIR}"

BBFILES += "${LAYERDIR}/recipes-*/*/*.bb \
            ${LAYERDIR}/recipes-*/*/*.bbappend"

BBFILE_COLLECTIONS += "meta-neurolinux"
BBFILE_PATTERN_meta-neurolinux := "^${LAYERDIR}/"
BBFILE_PRIORITY_meta-neurolinux = "10"

LAYERSERIES_COMPAT_meta-neurolinux = "kirkstone"
LAYER

        # Create NIS Protocol recipe (placeholder)
        cat > meta-neurolinux/recipes-nis/nis-protocol/nis-protocol_3.2.bb << 'RECIPE'
SUMMARY = "NIS Protocol v3.2.x - Cognitive AI System"
DESCRIPTION = "Neural Intelligence System Protocol for cognitive computing"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

# TODO: Point to actual NIS Protocol source
SRC_URI = "file://nis_protocol.tar.gz"

S = "${WORKDIR}"

RDEPENDS:${PN} = "python3 python3-pip"

do_install() {
    install -d ${D}${libdir}/nis_protocol
    # TODO: Copy NIS Protocol files
    echo "NIS Protocol placeholder" > ${D}${libdir}/nis_protocol/README
}

FILES:${PN} = "${libdir}/nis_protocol/*"
RECIPE

        # Create systemd service
        cat > meta-neurolinux/recipes-nis/nis-protocol/files/nis_protocol.service << 'SERVICE'
[Unit]
Description=NIS Protocol Cognitive System
After=network.target

[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 /usr/lib/nis_protocol/main.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
SERVICE

        # Create image recipe
        cat > meta-neurolinux/recipes-core/images/neurolinux-image.bb << 'IMAGE'
require recipes-core/images/core-image-minimal.bb

DESCRIPTION = "NeuroLinux - Cognitive Computing Runtime"
LICENSE = "MIT"

IMAGE_INSTALL += "\
    nis-protocol \
    python3 \
    python3-pip \
    python3-modules \
    systemd \
    openssh \
    "

IMAGE_FEATURES += "ssh-server-openssh package-management"

# Optimization
IMAGE_FSTYPES = "ext4 tar.gz wic wic.bmap"

EXTRA_IMAGE_FEATURES += "debug-tweaks"
IMAGE

        echo -e "${GREEN}✓ meta-neurolinux layer created${NC}"
    else
        echo -e "${GREEN}✓ meta-neurolinux layer already exists${NC}"
    fi
}

# Function to configure build
configure_build() {
    echo ""
    echo -e "${BLUE}Configuring build environment...${NC}"
    
    cd "$YOCTO_DIR/poky"
    source oe-init-build-env "$BUILD_DIR"
    
    # Add layers
    bitbake-layers add-layer "$YOCTO_DIR/meta-neurolinux" 2>/dev/null || true
    bitbake-layers add-layer "$YOCTO_DIR/meta-openembedded/meta-oe" 2>/dev/null || true
    bitbake-layers add-layer "$YOCTO_DIR/meta-openembedded/meta-python" 2>/dev/null || true
    
    if [[ "$MACHINE" == raspberrypi* ]]; then
        bitbake-layers add-layer "$YOCTO_DIR/meta-raspberrypi" 2>/dev/null || true
    fi
    
    # Configure local.conf
    cat >> conf/local.conf << CONFIG

# NeuroLinux Configuration
MACHINE = "$MACHINE"
DISTRO = "$DISTRO"

# Parallel build
BB_NUMBER_THREADS = "$(nproc)"
PARALLEL_MAKE = "-j $(nproc)"

# Package management
PACKAGE_CLASSES = "package_rpm"

# Additional space for development
IMAGE_ROOTFS_EXTRA_SPACE = "1048576"

# systemd
DISTRO_FEATURES:append = " systemd"
VIRTUAL-RUNTIME_init_manager = "systemd"

# Network
DISTRO_FEATURES:append = " wifi"

# Development tools (optional)
EXTRA_IMAGE_FEATURES += "tools-debug tools-sdk"
CONFIG

    echo -e "${GREEN}✓ Build configured${NC}"
}

# Function to build image
build_image() {
    echo ""
    echo -e "${BLUE}Building NeuroLinux image...${NC}"
    echo -e "${YELLOW}This may take 2-4 hours on first build${NC}"
    
    cd "$BUILD_DIR"
    source "$YOCTO_DIR/poky/oe-init-build-env" "$BUILD_DIR"
    
    # Build
    bitbake neurolinux-image
    
    echo -e "${GREEN}✓ Image built successfully${NC}"
    
    # Show output location
    echo ""
    echo "Build artifacts:"
    ls -lh tmp/deploy/images/$MACHINE/*.wic* || true
    ls -lh tmp/deploy/images/$MACHINE/*.tar.gz || true
}

# Main execution
case "$BUILD_SYSTEM" in
    yocto)
        setup_yocto
        create_meta_layer
        configure_build
        
        echo ""
        echo -e "${YELLOW}Ready to build!${NC}"
        read -p "Start building? (y/N) " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            build_image
        else
            echo "Build configuration complete. Run bitbake manually:"
            echo "  cd $BUILD_DIR"
            echo "  source ../yocto/poky/oe-init-build-env"
            echo "  bitbake neurolinux-image"
        fi
        ;;
    
    buildroot)
        echo -e "${YELLOW}Buildroot support coming soon${NC}"
        exit 1
        ;;
    
    *)
        echo -e "${RED}Unknown build system: $BUILD_SYSTEM${NC}"
        exit 1
        ;;
esac

echo ""
echo -e "${GREEN}======================================"
echo "Phase 1 Build Complete!"
echo "======================================${NC}"
