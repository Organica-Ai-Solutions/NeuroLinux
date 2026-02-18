#!/bin/bash
# =============================================================================
#  NeuroLinux — BUILD_ON_H100.sh
#  Run this script ON THE H100 to build the full NeuroLinux Desktop image.
#
#  What it does:
#    1. Clones/updates NeuroLinux and NIS_Protocol from your machine (via scp)
#       OR just builds from whatever is already in ~/neurolinux-image-builder/
#    2. Prepares the overlay (syncs NIS Protocol, copies NeuroHub UI)
#    3. Runs docker compose to build the full Pi OS Desktop image
#    4. Prints scp command to copy image back to your Windows PC
#
#  USAGE on H100:
#    bash BUILD_ON_H100.sh
#
#  Or one-liner from Windows (Git Bash / PowerShell):
#    scp -r C:/Users/DiegoTorres/Desktop/NeuroLinux nvidia@H100_IP:~/NeuroLinux
#    scp -r C:/Users/DiegoTorres/Desktop/NIS_Protocol nvidia@H100_IP:~/NIS_Protocol
#    ssh nvidia@H100_IP "bash ~/NeuroLinux/neurolinux-os/BUILD_ON_H100.sh"
# =============================================================================

set -euo pipefail

G='\033[0;32m'; C='\033[0;36m'; Y='\033[1;33m'; B='\033[1;34m'; R='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${C}[BUILD]${NC} $*"; }
ok()    { echo -e "${G}[OK]${NC}   $*"; }
warn()  { echo -e "${Y}[WARN]${NC} $*"; }
error() { echo -e "${R}[ERR]${NC}  $*"; exit 1; }

echo -e "${B}"
echo "╔══════════════════════════════════════════════════════════╗"
echo "║     NeuroLinux H100 Image Builder Launcher v0.7.0       ║"
echo "║   Full Desktop · LXDE · Camera · xArm · NIS Protocol    ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo "  Host:   $(hostname)"
echo "  User:   $(whoami)"
echo "  Date:   $(date)"
echo ""

# ── Detect paths ──────────────────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
IMAGE_BUILDER="$SCRIPT_DIR/image-builder"

info "NeuroLinux root:   $NEUROLINUX_ROOT"
info "Image builder:     $IMAGE_BUILDER"

# ── Check Docker is available ─────────────────────────────────────────────────
if ! command -v docker &>/dev/null; then
    error "Docker is not installed. Install with: curl -fsSL https://get.docker.com | bash"
fi
DOCKER_VER=$(docker --version | head -1)
ok "Docker: $DOCKER_VER"

# ── Check disk space (need ~25 GB) ────────────────────────────────────────────
AVAIL_GB=$(df -BG "$IMAGE_BUILDER" | awk 'NR==2{gsub("G",""); print $4}')
info "Available disk: ${AVAIL_GB} GB"
if [ "$AVAIL_GB" -lt 20 ]; then
    warn "Low disk space! Need 25 GB, have ${AVAIL_GB} GB. Proceeding anyway..."
fi

# ── Check GPU (optional — logged for info) ────────────────────────────────────
if command -v nvidia-smi &>/dev/null; then
    GPU_INFO=$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)
    ok "GPU: $GPU_INFO (image build uses CPU only, GPU free for other tasks)"
else
    info "nvidia-smi not found (GPU optional for image build)"
fi

# ── Step 1: Prepare overlay ───────────────────────────────────────────────────
info "Preparing overlay (sync NIS Protocol + NeuroHub UI)..."
cd "$NEUROLINUX_ROOT"
bash "$IMAGE_BUILDER/prepare-overlay.sh"

# ── Step 2: Create output + cache dirs ───────────────────────────────────────
mkdir -p "$IMAGE_BUILDER/output"
mkdir -p "$IMAGE_BUILDER/cache"

# ── Step 3: Set environment variables ────────────────────────────────────────
# Try to detect the H100's IP for the NIS_PROTOCOL_URL
HOST_IP=$(hostname -I | awk '{print $1}' 2>/dev/null || echo "192.168.1.200")
info "H100 IP detected as: $HOST_IP"
info "NIS Protocol URL will point to: http://192.168.1.160:8000 (Windows PC)"
info "  (Edit docker-compose.yml NIS_PROTOCOL_URL if your PC has a different IP)"

export NIS_PROTOCOL_URL="${NIS_PROTOCOL_URL:-http://192.168.1.160:8000}"
export COSMOS_REASON_URL="${COSMOS_REASON_URL:-http://${HOST_IP}:8100}"

info "NIS_PROTOCOL_URL = $NIS_PROTOCOL_URL"
info "COSMOS_REASON_URL = $COSMOS_REASON_URL"

# ── Step 4: Build! ────────────────────────────────────────────────────────────
cd "$IMAGE_BUILDER"
echo ""
info "Starting docker compose build..."
info "Stage 1: Building NeuroHub UI (Next.js 16) on x86_64..."
info "Stage 2: Building Pi OS Desktop image via QEMU arm64 chroot..."
info "Expected time: 30-60 minutes"
echo ""

docker compose up --build 2>&1

# ── Step 5: Report output ─────────────────────────────────────────────────────
echo ""
LATEST_IMG=$(ls -t "$IMAGE_BUILDER/output/"*.img.xz 2>/dev/null | head -1)
if [ -n "$LATEST_IMG" ]; then
    IMG_SIZE=$(du -sh "$LATEST_IMG" | cut -f1)
    IMG_NAME=$(basename "$LATEST_IMG")
    echo -e "${G}╔══════════════════════════════════════════════════════════╗"
    echo    "║              BUILD COMPLETE!                             ║"
    echo    "╠══════════════════════════════════════════════════════════╣"
    printf  "║  Image: %-48s║\n" "$IMG_NAME"
    printf  "║  Size:  %-48s║\n" "$IMG_SIZE"
    echo    "╠══════════════════════════════════════════════════════════╣"
    echo    "║  Copy to Windows PC:                                     ║"
    printf  "║  scp nvidia@%s:%-37s║\n" "$HOST_IP" \
        "neurolinux-os/image-builder/output/$IMG_NAME ~/"
    echo    "╠══════════════════════════════════════════════════════════╣"
    echo    "║  Then flash with Raspberry Pi Imager:                    ║"
    echo    "║  Choose OS → Use Custom → select .img.xz → Write!       ║"
    echo -e "╚══════════════════════════════════════════════════════════╝${NC}"
else
    warn "No .img.xz found in output/. Check docker compose logs above."
fi
