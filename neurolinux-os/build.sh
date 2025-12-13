#!/bin/bash
# NeuroLinux OS Build Script
# Builds a complete SD card image for Raspberry Pi 5

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BUILDROOT_VERSION="2024.02.1"
BUILDROOT_DIR="${SCRIPT_DIR}/buildroot-${BUILDROOT_VERSION}"
OUTPUT_DIR="${SCRIPT_DIR}/output"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}"
echo "    _   __                     __    _                  "
echo "   / | / /__  __  ___________  / /   (_)___  __  ___  __"
echo "  /  |/ / _ \/ / / / ___/ __ \/ /   / / __ \/ / / / |/_/"
echo " / /|  /  __/ /_/ / /  / /_/ / /___/ / / / / /_/ />  <  "
echo "/_/ |_/\___/\__,_/_/   \____/_____/_/_/ /_/\__,_/_/|_|  "
echo "                                                        "
echo -e "${NC}"
echo -e "${GREEN}NeuroLinux OS Builder v1.0${NC}"
echo ""

# Check dependencies
check_deps() {
    echo -e "${YELLOW}Checking dependencies...${NC}"
    local missing=()
    
    for cmd in make gcc g++ patch wget cpio unzip rsync bc; do
        if ! command -v $cmd &> /dev/null; then
            missing+=($cmd)
        fi
    done
    
    if [ ${#missing[@]} -ne 0 ]; then
        echo -e "${RED}Missing dependencies: ${missing[*]}${NC}"
        echo "Install with: sudo apt-get install build-essential patch wget cpio unzip rsync bc"
        exit 1
    fi
    
    echo -e "${GREEN}All dependencies found.${NC}"
}

# Download Buildroot
download_buildroot() {
    if [ ! -d "${BUILDROOT_DIR}" ]; then
        echo -e "${YELLOW}Downloading Buildroot ${BUILDROOT_VERSION}...${NC}"
        wget -q --show-progress "https://buildroot.org/downloads/buildroot-${BUILDROOT_VERSION}.tar.gz"
        tar xzf "buildroot-${BUILDROOT_VERSION}.tar.gz"
        rm "buildroot-${BUILDROOT_VERSION}.tar.gz"
    else
        echo -e "${GREEN}Buildroot already downloaded.${NC}"
    fi
}

# Configure Buildroot
configure() {
    echo -e "${YELLOW}Configuring NeuroLinux...${NC}"
    
    cd "${BUILDROOT_DIR}"
    
    # Use our external tree
    make BR2_EXTERNAL="${SCRIPT_DIR}/buildroot" neurolinux_pi5_defconfig
    
    echo -e "${GREEN}Configuration complete.${NC}"
}

# Build
build() {
    echo -e "${YELLOW}Building NeuroLinux OS (this will take 1-3 hours)...${NC}"
    
    cd "${BUILDROOT_DIR}"
    
    # Use all available cores
    CORES=$(nproc)
    echo "Using ${CORES} CPU cores"
    
    make -j${CORES}
    
    # Copy output
    mkdir -p "${OUTPUT_DIR}"
    cp output/images/*.img "${OUTPUT_DIR}/" 2>/dev/null || true
    cp output/images/rootfs.ext4 "${OUTPUT_DIR}/" 2>/dev/null || true
    
    echo -e "${GREEN}Build complete!${NC}"
    echo ""
    echo "Output files in: ${OUTPUT_DIR}"
    ls -lh "${OUTPUT_DIR}"
}

# Clean
clean() {
    echo -e "${YELLOW}Cleaning build...${NC}"
    cd "${BUILDROOT_DIR}" 2>/dev/null && make clean || true
    rm -rf "${OUTPUT_DIR}"
    echo -e "${GREEN}Clean complete.${NC}"
}

# Distclean
distclean() {
    echo -e "${YELLOW}Full clean (removing Buildroot)...${NC}"
    rm -rf "${BUILDROOT_DIR}"
    rm -rf "${OUTPUT_DIR}"
    echo -e "${GREEN}Distclean complete.${NC}"
}

# Help
usage() {
    echo "Usage: $0 [command]"
    echo ""
    echo "Commands:"
    echo "  build       Build NeuroLinux OS image (default)"
    echo "  configure   Configure Buildroot only"
    echo "  clean       Clean build artifacts"
    echo "  distclean   Remove everything including Buildroot"
    echo "  menuconfig  Open Buildroot menuconfig"
    echo "  help        Show this help"
    echo ""
    echo "Output: output/neurolinux-pi5-YYYYMMDD.img"
}

# Menuconfig
menuconfig() {
    cd "${BUILDROOT_DIR}"
    make menuconfig
}

# Main
case "${1:-build}" in
    build)
        check_deps
        download_buildroot
        configure
        build
        ;;
    configure)
        check_deps
        download_buildroot
        configure
        ;;
    clean)
        clean
        ;;
    distclean)
        distclean
        ;;
    menuconfig)
        menuconfig
        ;;
    help|--help|-h)
        usage
        ;;
    *)
        echo -e "${RED}Unknown command: $1${NC}"
        usage
        exit 1
        ;;
esac
