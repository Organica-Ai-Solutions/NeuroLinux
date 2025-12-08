#!/bin/bash
# NeuroLinux - Build Script for Raspberry Pi
# Compiles Rust binaries natively on ARM64

set -e

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           NeuroLinux - Raspberry Pi Build                    ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Check if we're on ARM64
ARCH=$(uname -m)
if [ "$ARCH" != "aarch64" ]; then
    echo "⚠️  Warning: Not running on ARM64 (detected: $ARCH)"
    echo "   This script is designed to run on Raspberry Pi"
fi

# Check for Rust
if ! command -v cargo &> /dev/null; then
    echo "📦 Installing Rust..."
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
    source "$HOME/.cargo/env"
fi

echo "🦀 Rust version: $(rustc --version)"

# Project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# Build NeuroKernel
echo ""
echo "🔧 Building NeuroKernel..."
cd phase2-neurokernel
cargo build --release
NEUROKERNEL_BIN="target/release/neurokernel"
if [ -f "$NEUROKERNEL_BIN" ]; then
    echo "✅ NeuroKernel built: $(du -h $NEUROKERNEL_BIN | cut -f1)"
fi
cd "$PROJECT_ROOT"

# Build neuroctl
echo ""
echo "🔧 Building neuroctl..."
cd phase3-system/neuroctl
cargo build --release
NEUROCTL_BIN="target/release/neuroctl"
if [ -f "$NEUROCTL_BIN" ]; then
    echo "✅ neuroctl built: $(du -h $NEUROCTL_BIN | cut -f1)"
fi
cd "$PROJECT_ROOT"

# Build first-contact
echo ""
echo "🔧 Building first-contact..."
cd phase3-system/first-contact
cargo build --release
FIRSTCONTACT_BIN="target/release/first-contact"
if [ -f "$FIRSTCONTACT_BIN" ]; then
    echo "✅ first-contact built: $(du -h $FIRSTCONTACT_BIN | cut -f1)"
fi
cd "$PROJECT_ROOT"

# Build neurogrid
echo ""
echo "🔧 Building neurogrid..."
cd phase4-distributed/neurogrid
cargo build --release
NEUROGRID_BIN="target/release/neurogrid"
if [ -f "$NEUROGRID_BIN" ]; then
    echo "✅ neurogrid built: $(du -h $NEUROGRID_BIN | cut -f1)"
fi
cd "$PROJECT_ROOT"

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                    Build Complete!                           ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Binaries:"
echo "  - phase2-neurokernel/target/release/neurokernel"
echo "  - phase3-system/neuroctl/target/release/neuroctl"
echo "  - phase3-system/first-contact/target/release/first-contact"
echo "  - phase4-distributed/neurogrid/target/release/neurogrid"
echo ""
echo "To install, run: sudo ./scripts/install-pi.sh"
