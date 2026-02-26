#!/bin/bash
# =============================================================================
#  NeuroLinux — BUILD_UBUNTU24_ON_H100.sh
#  Run this script ON THE H100 to build the Ubuntu 24.04 NeuroLinux Pi image.
#
#  USAGE from Windows (PowerShell):
#    scp -r C:/Users/DiegoTorres/Desktop/NeuroLinux awesome-gpu-name:~/NeuroLinux
#    ssh awesome-gpu-name "bash ~/NeuroLinux/neurolinux-os/BUILD_UBUNTU24_ON_H100.sh"
#
#  Or one-liner:
#    scp -r C:/Users/DiegoTorres/Desktop/NeuroLinux awesome-gpu-name:~/NeuroLinux && ssh awesome-gpu-name "bash ~/NeuroLinux/neurolinux-os/BUILD_UBUNTU24_ON_H100.sh"
# =============================================================================

set -euo pipefail

G='\033[0;32m'; C='\033[0;36m'; Y='\033[1;33m'; B='\033[1;34m'; R='\033[0;31m'; NC='\033[0m'
info()  { echo -e "${C}[BUILD]${NC} $*"; }
ok()    { echo -e "${G}[OK]${NC}   $*"; }
warn()  { echo -e "${Y}[WARN]${NC} $*"; }
error() { echo -e "${R}[ERR]${NC}  $*"; exit 1; }

echo -e "${B}"
echo "╔══════════════════════════════════════════════════════════╗"
echo "║   NeuroLinux H100 Ubuntu 24.04 Image Builder v0.8.0     ║"
echo "║   Ubuntu 24.04 LTS · Pi 5 · Camera · xArm · NIS · AI   ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo "  Host:  $(hostname)"
echo "  User:  $(whoami)"
echo "  Date:  $(date)"
echo ""

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IMAGE_BUILDER="$SCRIPT_DIR/image-builder"

info "NeuroLinux root:  $SCRIPT_DIR"
info "Image builder:    $IMAGE_BUILDER"

# ── Check Docker ──────────────────────────────────────────────────────────────
command -v docker &>/dev/null || error "Docker not installed. Run: curl -fsSL https://get.docker.com | bash"
ok "Docker: $(docker --version | head -1)"

# ── Check disk space ──────────────────────────────────────────────────────────
AVAIL_GB=$(df -BG "$IMAGE_BUILDER" 2>/dev/null | awk 'NR==2{gsub("G",""); print $4}' || echo 99)
info "Available disk: ${AVAIL_GB} GB (need ~20 GB)"
[ "$AVAIL_GB" -lt 15 ] && warn "Low disk! Need 20 GB, have ${AVAIL_GB} GB."

# ── GPU info ──────────────────────────────────────────────────────────────────
if command -v nvidia-smi &>/dev/null; then
    GPU=$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -1)
    ok "GPU: $GPU (build uses CPU only — GPU free for Cosmos)"
fi

# ── Prepare overlay ───────────────────────────────────────────────────────────
info "Preparing overlay..."
cd "$SCRIPT_DIR"
bash "$IMAGE_BUILDER/prepare-overlay.sh" 2>/dev/null || {
    warn "prepare-overlay.sh failed or not found — using existing overlay"
}

# ── Create output + cache dirs ────────────────────────────────────────────────
mkdir -p "$IMAGE_BUILDER/output" "$IMAGE_BUILDER/cache"

# ── Detect H100 IP for NIS URL ────────────────────────────────────────────────
HOST_IP=$(hostname -I | awk '{print $1}' 2>/dev/null || echo "192.168.1.200")
info "H100 IP: $HOST_IP"

export NIS_PROTOCOL_URL="${NIS_PROTOCOL_URL:-http://192.168.1.160:8000}"
export H100_REASON_URL="${H100_REASON_URL:-http://${HOST_IP}:8100}"
export H100_PREDICT_URL="${H100_PREDICT_URL:-http://${HOST_IP}:8200}"

info "NIS_PROTOCOL_URL = $NIS_PROTOCOL_URL"
info "H100_REASON_URL  = $H100_REASON_URL"
info "H100_PREDICT_URL = $H100_PREDICT_URL"

# ── Build ─────────────────────────────────────────────────────────────────────
cd "$IMAGE_BUILDER"
echo ""
info "Starting Ubuntu 24.04 image build..."
info "Stage 1: Building NeuroHub UI (Next.js) on x86_64..."
info "Stage 2: Building Ubuntu 24.04 Pi image via QEMU arm64 chroot..."
info "Expected time: 20-40 minutes (faster than Buildroot)"
echo ""

docker compose -f docker-compose.ubuntu24.yml up --build 2>&1

# ── Report ────────────────────────────────────────────────────────────────────
echo ""
LATEST=$(ls -t "$IMAGE_BUILDER/output/"*ubuntu24*.img.xz 2>/dev/null | head -1)
if [ -n "$LATEST" ]; then
    SIZE=$(du -sh "$LATEST" | cut -f1)
    NAME=$(basename "$LATEST")
    echo -e "${G}╔══════════════════════════════════════════════════════════╗"
    echo    "║              BUILD COMPLETE!                             ║"
    echo    "╠══════════════════════════════════════════════════════════╣"
    printf  "║  Image: %-48s║\n" "$NAME"
    printf  "║  Size:  %-48s║\n" "$SIZE"
    echo    "╠══════════════════════════════════════════════════════════╣"
    echo    "║  Copy to Windows PC:                                     ║"
    printf  "║  scp awesome-gpu-name:~/NeuroLinux/neurolinux-os/       ║\n"
    printf  "║       image-builder/output/%s ║\n" "$NAME"
    echo    "╠══════════════════════════════════════════════════════════╣"
    echo    "║  Flash: Raspberry Pi Imager → Use Custom → Write!       ║"
    echo    "║  Login: pi / neurolinux                                  ║"
    echo    "║  Dashboard: http://neurolinux-pi.local:8085              ║"
    echo -e "╚══════════════════════════════════════════════════════════╝${NC}"
else
    warn "No ubuntu24 .img.xz found in output/. Check logs above."
fi
