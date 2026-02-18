#!/bin/bash
# =============================================================================
#  NeuroLinux OS — docker-build.sh
#  Master build script — run this on the H100 (or any Linux host with Docker).
#
#  Produces: neurolinux-pi5-v0.6.0-YYYYMMDD.img.xz
#  Flash with Raspberry Pi Imager.
#
#  REQUIREMENTS:
#    - Linux (H100, Ubuntu 20.04+)
#    - Docker installed and running
#    - ~10 GB free disk
#    - Internet access (downloads Pi OS ~600 MB first time)
#
#  USAGE:
#    # From this directory (neurolinux-os/):
#    bash docker-build.sh
#
#    # With custom NIS Protocol URL baked in:
#    NIS_PROTOCOL_URL=http://192.168.1.50:8000 bash docker-build.sh
#
#    # Skip download if Pi OS already cached:
#    bash docker-build.sh --use-cache
# =============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
IMAGE_BUILDER_DIR="$SCRIPT_DIR/image-builder"
OUTPUT_DIR="$IMAGE_BUILDER_DIR/output"
NIS_PROTOCOL_ROOT="${NIS_PROTOCOL_ROOT:-$(cd "$NEUROLINUX_ROOT/../NIS_Protocol" && pwd 2>/dev/null || echo '')}"

B='\033[1;34m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; R='\033[0;31m'; NC='\033[0m'

echo -e "${B}"
echo "    _   __                     __    _                  "
echo "   / | / /__  __  ___________  / /   (_)___  __  ___  __"
echo "  /  |/ / _ \/ / / / ___/ __ \/ /   / / __ \/ / / / |/_/"
echo " / /|  /  __/ /_/ / /  / /_/ / /___/ / / / / /_/ />  <  "
echo "/_/ |_/\___/\__,_/_/   \____/_____/_/_/ /_/\__,_/_/|_|  "
echo -e "${NC}"
echo -e "${G}NeuroLinux OS Image Builder${NC} — Pi 5 + Camera + xArm + NIS Protocol"
echo ""

# ── Checks ────────────────────────────────────────────────────────────────────
if [ "$EUID" -ne 0 ] && ! groups | grep -q docker; then
    echo -e "${Y}Tip: run as root or add user to docker group for loop device access${NC}"
fi

if ! command -v docker &>/dev/null; then
    echo -e "${R}Error: Docker not found. Install Docker first.${NC}"
    echo "  curl -fsSL https://get.docker.com | bash"
    exit 1
fi

if ! docker info &>/dev/null; then
    echo -e "${R}Error: Docker daemon not running.${NC}"
    echo "  sudo systemctl start docker"
    exit 1
fi

echo -e "${C}→ Build dir:  $IMAGE_BUILDER_DIR${NC}"
echo -e "${C}→ Output dir: $OUTPUT_DIR${NC}"
echo ""

# ── Step 1: Sync NIS Protocol to overlay ─────────────────────────────────────
echo -e "${C}[1/4] Syncing NIS Protocol to overlay...${NC}"
if [ -d "$NIS_PROTOCOL_ROOT" ]; then
    python3 "$NEUROLINUX_ROOT/scripts/sync_nis_protocol.py" \
        --nis-path "$NIS_PROTOCOL_ROOT" || true
    echo -e "${G}  ✓ NIS Protocol synced${NC}"
else
    echo -e "${Y}  ! NIS_Protocol not found at: $NIS_PROTOCOL_ROOT${NC}"
    echo    "    Set NIS_PROTOCOL_ROOT env var to sync."
fi

# ── Step 2: Prepare overlay context for Docker ────────────────────────────────
echo -e "${C}[2/4] Preparing overlay for Docker build context...${NC}"
OVERLAY_SRC="$SCRIPT_DIR/buildroot/board/neurolinux/overlay"
OVERLAY_DST="$IMAGE_BUILDER_DIR/overlay"
mkdir -p "$OVERLAY_DST"
rsync -a --delete "$OVERLAY_SRC/" "$OVERLAY_DST/" 2>/dev/null || \
    cp -r "$OVERLAY_SRC/." "$OVERLAY_DST/"
PY_COUNT=$(find "$OVERLAY_DST" -name "*.py" | wc -l)
SVC_COUNT=$(find "$OVERLAY_DST" -name "*.service" | wc -l)
echo -e "${G}  ✓ Overlay: ${PY_COUNT} Python files, ${SVC_COUNT} services${NC}"

# ── Step 3: Create output + cache dirs ────────────────────────────────────────
echo -e "${C}[3/4] Preparing output directory...${NC}"
mkdir -p "$OUTPUT_DIR" "$IMAGE_BUILDER_DIR/cache"
echo -e "${G}  ✓ Output: $OUTPUT_DIR${NC}"

# ── Step 4: Build the image ───────────────────────────────────────────────────
echo -e "${C}[4/4] Building NeuroLinux image with Docker...${NC}"
echo ""
echo -e "${Y}  This will take 20-40 minutes (downloads Pi OS, installs packages).${NC}"
echo -e "${Y}  Grab a coffee ☕${NC}"
echo ""

cd "$IMAGE_BUILDER_DIR"

NIS_URL="${NIS_PROTOCOL_URL:-http://YOUR_PC_IP:8000}"
COSMOS_URL="${COSMOS_REASON_URL:-http://YOUR_H100_IP:8100}"

docker compose build --no-cache 2>&1 | grep -v "^#" | tail -20
NIS_PROTOCOL_URL="$NIS_URL" \
COSMOS_REASON_URL="$COSMOS_URL" \
docker compose up --abort-on-container-exit

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${G}╔══════════════════════════════════════════════════════════╗"
echo    "║              BUILD COMPLETE!                             ║"
echo -e "╚══════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Output files:"
ls -lh "$OUTPUT_DIR"/*.img.xz 2>/dev/null || echo "  (check $OUTPUT_DIR)"
echo ""
echo -e "${C}HOW TO FLASH:${NC}"
echo "  1. Copy .img.xz to your Windows/Mac machine"
echo "  2. Open Raspberry Pi Imager"
echo "  3. Choose OS → Use Custom → select the .img.xz file"
echo "  4. Choose your SD card"
echo "  5. Click WRITE"
echo ""
echo -e "${C}FIRST BOOT (after flashing + inserting SD + powering on):${NC}"
echo "  ssh pi@neurolinux-pi.local          # password: neurolinux"
echo "  curl http://neurolinux-pi.local:8080/v4/health"
echo "  # Open in browser: http://neurolinux-pi.local:8009/stream"
echo ""
echo -e "${C}Configure NIS Protocol URL on Pi:${NC}"
echo "  sudo nano /opt/neurolinux/.env"
echo "  # Set NIS_PROTOCOL_URL=http://YOUR_PC_IP:8000"
echo "  sudo systemctl restart neurolinux-core"
