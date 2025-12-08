#!/bin/bash
# NeuroLinux - Install Script for Raspberry Pi
# Installs binaries and systemd services

set -e

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           NeuroLinux - Raspberry Pi Install                  ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Check root
if [ "$EUID" -ne 0 ]; then
    echo "⚠️  Please run as root (sudo)"
    exit 1
fi

# Project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

# Install directories
BIN_DIR="/usr/local/bin"
CONFIG_DIR="/etc/neurolinux"
SERVICE_DIR="/etc/systemd/system"

mkdir -p "$CONFIG_DIR"

# Install binaries
echo "📦 Installing binaries..."

install_binary() {
    local src=$1
    local name=$2
    if [ -f "$src" ]; then
        cp "$src" "$BIN_DIR/$name"
        chmod +x "$BIN_DIR/$name"
        echo "  ✅ $name -> $BIN_DIR/$name"
    else
        echo "  ⚠️  $name not found (build first)"
    fi
}

install_binary "phase2-neurokernel/target/release/neurokernel" "neurokernel"
install_binary "phase3-system/neuroctl/target/release/neuroctl" "neuroctl"
install_binary "phase3-system/first-contact/target/release/first-contact" "first-contact"
install_binary "phase4-distributed/neurogrid/target/release/neurogrid" "neurogrid"

# Install configs
echo ""
echo "⚙️  Installing configurations..."

install_config() {
    local src=$1
    local name=$2
    if [ -f "$src" ]; then
        cp "$src" "$CONFIG_DIR/$name"
        echo "  ✅ $name -> $CONFIG_DIR/$name"
    fi
}

install_config "config/neurokernel.toml" "neurokernel.toml"
install_config "config/neurogrid.toml" "neurogrid.toml"
install_config "phase3-system/config/first-contact.toml" "first-contact.toml"

# Install systemd services
echo ""
echo "🔧 Installing systemd services..."

install_service() {
    local src=$1
    local name=$2
    if [ -f "$src" ]; then
        cp "$src" "$SERVICE_DIR/$name"
        systemctl daemon-reload
        echo "  ✅ $name"
    fi
}

install_service "phase3-system/systemd-services/neurokernel.service" "neurokernel.service"
install_service "phase3-system/systemd-services/first-contact.service" "first-contact.service"

# Create neurogrid service if not exists
if [ ! -f "$SERVICE_DIR/neurogrid.service" ]; then
    cat > "$SERVICE_DIR/neurogrid.service" << 'EOF'
[Unit]
Description=NeuroGrid - Distributed Communication Layer
After=network.target neurokernel.service
Wants=neurokernel.service

[Service]
Type=simple
ExecStart=/usr/local/bin/neurogrid --config /etc/neurolinux/neurogrid.toml
Restart=on-failure
RestartSec=5
Environment=RUST_LOG=info

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    echo "  ✅ neurogrid.service (created)"
fi

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                   Install Complete!                          ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Enable services:"
echo "  sudo systemctl enable neurokernel"
echo "  sudo systemctl enable first-contact"
echo "  sudo systemctl enable neurogrid"
echo ""
echo "Start services:"
echo "  sudo systemctl start neurokernel"
echo "  sudo systemctl start first-contact"
echo "  sudo systemctl start neurogrid"
echo ""
echo "Check status:"
echo "  neuroctl status"
