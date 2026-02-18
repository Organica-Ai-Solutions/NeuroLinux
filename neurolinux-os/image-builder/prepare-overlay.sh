#!/bin/bash
# =============================================================================
#  NeuroLinux — prepare-overlay.sh  (v0.7.0)
#  Run this on Linux (H100) BEFORE building the image.
#  Copies the full overlay + NeuroHub UI source into the Docker build context.
#
#  Usage (from NeuroLinux root or image-builder/):
#    bash neurolinux-os/image-builder/prepare-overlay.sh
#    # Then:
#    cd neurolinux-os/image-builder
#    docker compose up --build
# =============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
NIS_PROTOCOL_ROOT="$(cd "$NEUROLINUX_ROOT/../NIS_Protocol" && pwd 2>/dev/null || echo '')"

OVERLAY_SRC="$NEUROLINUX_ROOT/neurolinux-os/buildroot/board/neurolinux/overlay"
OVERLAY_DST="$SCRIPT_DIR/overlay"
NEUROHUB_SRC="$NEUROLINUX_ROOT/phase4-distributed/neurohub-ui"
NEUROHUB_DST="$SCRIPT_DIR/neurohub-ui"

G='\033[0;32m'; C='\033[0;36m'; Y='\033[1;33m'; NC='\033[0m'

echo ""
echo -e "${C}╔══════════════════════════════════════════╗${NC}"
echo -e "${C}║  NeuroLinux Overlay Preparation v0.7.0  ║${NC}"
echo -e "${C}╚══════════════════════════════════════════╝${NC}"
echo ""

# ── 1. Sync NIS Protocol → overlay ───────────────────────────────────────────
if [ -d "$NIS_PROTOCOL_ROOT" ]; then
    echo -e "${C}→ Syncing latest NIS Protocol to overlay...${NC}"
    python3 "$NEUROLINUX_ROOT/scripts/sync_nis_protocol.py" \
        --nis-path "$NIS_PROTOCOL_ROOT" 2>/dev/null || \
    echo "  (sync_nis_protocol.py not available — overlay may be stale)"
else
    echo -e "${Y}! NIS_Protocol not found at sibling path — skipping NIS sync${NC}"
    echo "  Expected: $NIS_PROTOCOL_ROOT"
fi

# ── 2. Copy overlay to image-builder context ──────────────────────────────────
echo -e "${C}→ Copying overlay to image-builder context...${NC}"
mkdir -p "$OVERLAY_DST"
if command -v rsync &>/dev/null; then
    rsync -a --delete "$OVERLAY_SRC/" "$OVERLAY_DST/"
else
    rm -rf "$OVERLAY_DST"
    cp -r "$OVERLAY_SRC" "$OVERLAY_DST"
fi

PY_COUNT=$(find "$OVERLAY_DST" -name "*.py" | wc -l)
SVC_COUNT=$(find "$OVERLAY_DST" -name "*.service" | wc -l)
echo -e "  ${G}✓${NC} Overlay: ${PY_COUNT} Python files, ${SVC_COUNT} services"

# ── 3. Copy NeuroHub UI source (built by Dockerfile Stage 1) ─────────────────
if [ -d "$NEUROHUB_SRC" ]; then
    echo -e "${C}→ Copying NeuroHub UI source for Docker build...${NC}"
    mkdir -p "$NEUROHUB_DST"
    if command -v rsync &>/dev/null; then
        rsync -a --delete \
            --exclude='node_modules' \
            --exclude='.next' \
            --exclude='.git' \
            "$NEUROHUB_SRC/" "$NEUROHUB_DST/"
    else
        rm -rf "$NEUROHUB_DST"
        cp -r "$NEUROHUB_SRC" "$NEUROHUB_DST"
        rm -rf "$NEUROHUB_DST/node_modules" "$NEUROHUB_DST/.next" 2>/dev/null || true
    fi
    UI_FILES=$(find "$NEUROHUB_DST/src" -name "*.tsx" -o -name "*.ts" 2>/dev/null | wc -l)
    echo -e "  ${G}✓${NC} NeuroHub UI: ${UI_FILES} TypeScript files copied"
else
    echo -e "${Y}! NeuroHub UI not found at: $NEUROHUB_SRC${NC}"
    echo "  The Dockerfile build stage will fail without it."
    echo "  Expected: $NEUROHUB_SRC"
fi

# ── 4. Verify everything is in place ─────────────────────────────────────────
echo ""
echo -e "${G}✓ Build context ready:${NC}"
echo "  Overlay:     $OVERLAY_DST"
echo "  NeuroHub UI: $NEUROHUB_DST"
echo ""
echo -e "${C}Next steps:${NC}"
echo "  cd $SCRIPT_DIR"
echo "  docker compose up --build"
echo ""
echo -e "${Y}Note: The build downloads Pi OS Desktop (~1.2 GB) and takes 30-60 min${NC}"
echo -e "${Y}      on H100. The .img.xz output will be in: ${SCRIPT_DIR}/output/${NC}"
echo ""
