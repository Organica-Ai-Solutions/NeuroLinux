#!/bin/bash
# =============================================================================
# NeuroLinux ← NIS Protocol Updater
# =============================================================================
# Syncs latest NIS Protocol components to NeuroLinux overlay.
# Run from NeuroLinux repo root, or set NEUROLINUX_ROOT and NIS_PROTOCOL_PATH.
#
# Usage:
#   ./scripts/update_from_nis_protocol.sh [--dry-run]
#
# On H100 (from build dir with both repos):
#   cd /data/organica-ai/neurolinux-build
#   ./NeuroLinux/scripts/update_from_nis_protocol.sh
# =============================================================================

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_ROOT="${NEUROLINUX_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
NIS_ROOT="${NIS_PROTOCOL_PATH:-$(dirname "$NEUROLINUX_ROOT")/NIS_Protocol}"

OVERLAY="$NEUROLINUX_ROOT/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"

DRY_RUN=""
[[ "${1:-}" == "--dry-run" ]] && DRY_RUN="--dry-run"

echo "=============================================="
echo "NeuroLinux ← NIS Protocol Updater"
echo "=============================================="
echo "NeuroLinux: $NEUROLINUX_ROOT"
echo "NIS Protocol: $NIS_ROOT"
echo "Overlay: $OVERLAY"
echo ""

if [[ ! -d "$NIS_ROOT" ]]; then
    echo "Error: NIS Protocol not found at $NIS_ROOT"
    echo "  Set NIS_PROTOCOL_PATH or place NIS_Protocol next to NeuroLinux"
    exit 1
fi

mkdir -p "$OVERLAY/agents"

# Sync Cosmos components
echo "Syncing Cosmos agents..."
for f in cosmos_reasoner.py cosmos_data_generator.py __init__.py; do
    SRC="$NIS_ROOT/src/agents/cosmos/$f"
    DST="$OVERLAY/agents/$f"
    if [[ -f "$SRC" ]]; then
        if [[ -n "$DRY_RUN" ]]; then
            echo "  [DRY-RUN] would copy $f"
        else
            cp -v "$SRC" "$DST"
        fi
    else
        echo "  skip $f (not found)"
    fi
done

# Sync core integration
if [[ -f "$NIS_ROOT/src/core/nvidia_integration.py" ]]; then
    if [[ -z "$DRY_RUN" ]]; then
        cp -v "$NIS_ROOT/src/core/nvidia_integration.py" "$OVERLAY/"
    else
        echo "  [DRY-RUN] would copy nvidia_integration.py"
    fi
fi

# Sync neurolinux package (when files exist)
echo ""
echo "Syncing neurolinux package..."
for f in agentic_control.py vla_controller.py hardware_adapters.py nis_integration.py robot_drivers.py edge_deployment.py pc_bridge.py; do
    SRC="$NIS_ROOT/src/neurolinux/$f"
    if [[ -f "$SRC" ]]; then
        if [[ -z "$DRY_RUN" ]]; then
            cp -v "$SRC" "$OVERLAY/"
        else
            echo "  [DRY-RUN] would copy $f"
        fi
    fi
done

# Write version file
if [[ -z "$DRY_RUN" ]]; then
    NIS_VER=$(grep -oP 'version="[^"]+' "$NIS_ROOT/main.py" 2>/dev/null | head -1 | cut -d'"' -f2 || echo "unknown")
    NIS_REV=$(cd "$NIS_ROOT" && git rev-parse --short HEAD 2>/dev/null || echo "unknown")
    cat > "$OVERLAY/nis_protocol_version.json" << EOF
{
  "nis_protocol_version": "$NIS_VER",
  "nis_protocol_rev": "$NIS_REV",
  "synced_from": "$NIS_ROOT"
}
EOF
    echo ""
    echo "Wrote nis_protocol_version.json (NIS $NIS_VER @ $NIS_REV)"
fi

echo ""
echo "=============================================="
echo "Update complete."
echo "=============================================="
