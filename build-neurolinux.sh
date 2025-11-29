#!/bin/bash
# NeuroLinux Build Script
# Build AI-native edge OS for multiple hardware platforms
#
# Usage:
#   ./build-neurolinux.sh --machine raspberrypi5
#   ./build-neurolinux.sh --machine jetson-orin-nano
#   ./build-neurolinux.sh --machine genericx86-64

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Set default values
MACHINE=${MACHINE:-raspberrypi5}  # Primary target: Raspberry Pi 5
DOCKER_CPUS=${DOCKER_CPUS:-4}
DOCKER_MEMORY=${DOCKER_MEMORY:-8G}
BUILD_TYPE=${BUILD_TYPE:-docker}  # docker or native
IMAGE_TYPE=${IMAGE_TYPE:-full}    # full or minimal

# Supported machines
SUPPORTED_MACHINES="raspberrypi5 jetson-orin-nano genericx86-64 raspberrypi4-64"

# Parse command line arguments
while [[ $# -gt 0 ]]; do
  case $1 in
    --machine=*|-m=*)
      MACHINE="${1#*=}"
      shift
      ;;
    --machine|-m)
      MACHINE="$2"
      shift 2
      ;;
    --cpus=*)
      DOCKER_CPUS="${1#*=}"
      shift
      ;;
    --memory=*)
      DOCKER_MEMORY="${1#*=}"
      shift
      ;;
    --build-type=*)
      BUILD_TYPE="${1#*=}"
      shift
      ;;
    --image-type=*)
      IMAGE_TYPE="${1#*=}"
      shift
      ;;
    --list-machines)
      echo "Supported machines:"
      echo "  🟢 raspberrypi5      - Raspberry Pi 5 (Primary Target)"
      echo "  🟡 jetson-orin-nano  - NVIDIA Jetson Orin Nano (Planned)"
      echo "  🟡 genericx86-64     - Generic x86-64 (Planned)"
      echo "  🟢 raspberrypi4-64   - Raspberry Pi 4 (Legacy)"
      exit 0
      ;;
    --help|-h)
      echo -e "${BLUE}NeuroLinux Build Script${NC}"
      echo ""
      echo "Build AI-native edge OS for robotics and IoT hardware."
      echo ""
      echo "Usage: $0 [options]"
      echo ""
      echo "Options:"
      echo "  -m, --machine=MACHINE    Target machine (default: raspberrypi5)"
      echo "      --cpus=N             Number of CPUs for Docker build (default: 4)"
      echo "      --memory=MEM         Memory limit for Docker build (default: 8G)"
      echo "      --build-type=TYPE    Build type: docker or native (default: docker)"
      echo "      --image-type=TYPE    Image type: full or minimal (default: full)"
      echo "      --list-machines      List supported target machines"
      echo "  -h, --help               Show this help message"
      echo ""
      echo "Examples:"
      echo "  $0 --machine raspberrypi5"
      echo "  $0 -m jetson-orin-nano --cpus=8 --memory=16G"
      echo ""
      echo "Supported Platforms:"
      echo "  🟢 Raspberry Pi 5     - Primary development target"
      echo "  🟡 Jetson Orin Nano   - GPU-accelerated robotics"
      echo "  🟡 x86-64             - Enterprise edge servers"
      exit 0
      ;;
    *)
      echo -e "${RED}Unknown option: $1${NC}"
      echo "Use --help for usage information"
      exit 1
      ;;
  esac
done

# Validate machine selection
validate_machine() {
  if [[ ! " $SUPPORTED_MACHINES " =~ " $MACHINE " ]]; then
    echo -e "${RED}Error: Unsupported machine '$MACHINE'${NC}"
    echo "Supported machines: $SUPPORTED_MACHINES"
    echo "Use --list-machines for details"
    exit 1
  fi
  
  # Warn about planned platforms
  if [[ "$MACHINE" == "jetson-orin-nano" ]] || [[ "$MACHINE" == "genericx86-64" ]]; then
    echo -e "${YELLOW}Warning: $MACHINE support is planned but not fully tested${NC}"
  fi
}

validate_machine

# Print build configuration
echo "=== NeuroLinux Build Configuration ==="
echo "Machine:    $MACHINE"
echo "Build type: $BUILD_TYPE"
echo "Image type: $IMAGE_TYPE"
if [ "$BUILD_TYPE" = "docker" ]; then
  echo "Docker CPUs:    $DOCKER_CPUS"
  echo "Docker Memory:  $DOCKER_MEMORY"
fi
echo "======================================="

# Create .env file for Docker if it doesn't exist
if [ ! -f .env ]; then
  echo "Creating .env file for Docker"
  cat > .env << EOF
MACHINE=$MACHINE
DOCKER_CPUS=$DOCKER_CPUS
DOCKER_MEMORY=$DOCKER_MEMORY
POSTGRES_PASSWORD=neurolinux
API_SECRET_KEY=neurolinux-dev-key
NODE_ID=node1
DEVICE_ID=neurolinux-device
DEVICE_NAME=NeuroLinux Device
EOF
fi

# Function to build using Docker
build_with_docker() {
  echo "Building NeuroLinux image using Docker..."
  
  # Check if Docker is installed
  if ! command -v docker &> /dev/null; then
    echo "Error: Docker is not installed. Please install Docker and try again."
    exit 1
  fi
  
  # Check if Docker Compose is installed
  if ! command -v docker-compose &> /dev/null; then
    echo "Error: Docker Compose is not installed. Please install Docker Compose and try again."
    exit 1
  fi
  
  # Run the build script
  cd phase1-runtime
  ./build-with-docker.sh
}

# Function to build natively
build_native() {
  echo "Building NeuroLinux image natively..."
  
  # Check if required tools are installed
  for cmd in git gcc make python3; do
    if ! command -v $cmd &> /dev/null; then
      echo "Error: $cmd is not installed. Please install it and try again."
      exit 1
    fi
  done
  
  # Run the build script
  cd phase1-runtime
  ./build_neurolinux_image.sh
}

# Function to build Docker images for Phase 4
build_docker_images() {
  echo "Building Docker images for NeuroLinux distributed components..."
  
  # Build Docker images
  docker-compose build
}

# Build the image
if [ "$BUILD_TYPE" = "docker" ]; then
  build_with_docker
elif [ "$BUILD_TYPE" = "native" ]; then
  build_native
else
  echo "Error: Unknown build type: $BUILD_TYPE"
  exit 1
fi

# Build Docker images for Phase 4
build_docker_images

echo "=== Build Complete ==="
echo "NeuroLinux image has been built successfully!"
if [ "$BUILD_TYPE" = "docker" ]; then
  echo "You can find the image in phase1-runtime/build/tmp/deploy/images/$MACHINE/"
else
  echo "You can find the image in build/tmp/deploy/images/$MACHINE/"
fi
echo "To deploy the distributed components, run: docker-compose up -d"
