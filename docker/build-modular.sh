#!/bin/bash
# NeuroLinux Modular Docker Build Script
# Builds individual agent images for optimal size

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
REGISTRY="${REGISTRY:-neurolinux}"
VERSION="${VERSION:-0.5.0}"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

log() { echo -e "${BLUE}[BUILD]${NC} $1"; }
success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

usage() {
    cat << EOF
NeuroLinux Modular Docker Builder

Usage: $0 [OPTIONS] [IMAGES...]

Images:
  core        Base image with minimal dependencies (~500MB)
  vision      Computer vision with YOLO (~3GB)
  voice       Speech recognition with Whisper (~4GB)
  reasoning   LLM inference with Transformers (~5GB)
  full        All agents combined (~12GB)
  all         Build all images

Options:
  --push      Push images to registry after build
  --no-cache  Build without Docker cache
  --platform  Target platform (default: linux/amd64)
  -h, --help  Show this help

Examples:
  $0 core                    # Build core only
  $0 core vision             # Build core and vision
  $0 all                     # Build everything
  $0 --push core vision      # Build and push

Size Comparison:
  Monolithic image:  ~20GB
  Modular approach:
    - core:          ~500MB
    - core + vision: ~3GB
    - core + voice:  ~4GB
    - core + reason: ~5GB
    - full:          ~12GB
EOF
}

# Parse arguments
IMAGES=()
PUSH=false
NO_CACHE=""
PLATFORM="linux/amd64"

while [[ $# -gt 0 ]]; do
    case $1 in
        --push) PUSH=true; shift ;;
        --no-cache) NO_CACHE="--no-cache"; shift ;;
        --platform) PLATFORM="$2"; shift 2 ;;
        -h|--help) usage; exit 0 ;;
        all) IMAGES=(core vision voice reasoning full); shift ;;
        core|vision|voice|reasoning|full) IMAGES+=("$1"); shift ;;
        *) error "Unknown option: $1" ;;
    esac
done

# Default to core if no images specified
[[ ${#IMAGES[@]} -eq 0 ]] && IMAGES=(core)

cd "$PROJECT_ROOT"

build_image() {
    local name=$1
    local dockerfile="docker/base/Dockerfile.${name}"
    local tag="${REGISTRY}/${name}:${VERSION}"
    local latest="${REGISTRY}/${name}:latest"
    
    log "Building ${name} image..."
    log "  Dockerfile: ${dockerfile}"
    log "  Tag: ${tag}"
    
    docker build \
        ${NO_CACHE} \
        --platform "${PLATFORM}" \
        -f "${dockerfile}" \
        -t "${tag}" \
        -t "${latest}" \
        .
    
    success "Built ${tag}"
    
    # Show image size
    local size=$(docker images --format "{{.Size}}" "${tag}")
    log "  Size: ${size}"
    
    if [[ "$PUSH" == "true" ]]; then
        log "Pushing ${tag}..."
        docker push "${tag}"
        docker push "${latest}"
        success "Pushed ${tag}"
    fi
}

# Build core first (base for others)
if [[ " ${IMAGES[*]} " =~ " core " ]] || [[ ${#IMAGES[@]} -gt 1 ]]; then
    build_image "core"
fi

# Build other images
for img in "${IMAGES[@]}"; do
    [[ "$img" == "core" ]] && continue
    build_image "$img"
done

echo ""
success "Build complete!"
echo ""
log "Image sizes:"
docker images --format "table {{.Repository}}:{{.Tag}}\t{{.Size}}" | grep "${REGISTRY}"
