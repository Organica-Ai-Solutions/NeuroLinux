#!/bin/bash
# NeuroLinux OS Docker Build Script
# Builds NeuroLinux OS image using Docker (works on any OS)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE_NAME="neurolinux-builder"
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
echo -e "${GREEN}NeuroLinux OS Docker Builder${NC}"
echo ""

# Create output directory
mkdir -p "${OUTPUT_DIR}"

# Check Docker
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Docker not found. Please install Docker first.${NC}"
    exit 1
fi

# Build Docker image
echo -e "${YELLOW}Building Docker image...${NC}"
docker build -t "${IMAGE_NAME}" "${SCRIPT_DIR}"

# Run build
echo -e "${YELLOW}Building NeuroLinux OS (this will take 1-3 hours)...${NC}"
docker run --rm \
    -v "${OUTPUT_DIR}:/output" \
    -v "${SCRIPT_DIR}/buildroot:/build/neurolinux-os/buildroot" \
    "${IMAGE_NAME}"

echo ""
echo -e "${GREEN}Build complete!${NC}"
echo "Output files in: ${OUTPUT_DIR}"
ls -lh "${OUTPUT_DIR}"
