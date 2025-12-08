#!/bin/bash
# NeuroLinux Services Installer
# Run on Raspberry Pi to install all NeuroLinux services

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_DIR="/etc/systemd/system"
CONFIG_DIR="/etc/neurolinux"

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║         NeuroLinux Services Installation                     ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "Please run as root (sudo ./install-neurolinux-services.sh)"
    exit 1
fi

# Get NIS-HUB URL from user or use default
NIS_HUB_URL="${NIS_HUB_URL:-http://192.168.1.100:8003}"
echo ""
echo "NIS-HUB URL: $NIS_HUB_URL"
echo "(Set NIS_HUB_URL environment variable to change)"

# Create directories
echo ""
echo "📁 Creating directories..."
mkdir -p "$CONFIG_DIR"
mkdir -p /home/pi/NeuroLinux/scripts/agents
mkdir -p /home/pi/NeuroLinux/data

# Install Python dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install --quiet aiohttp fastapi uvicorn redis || {
    echo "⚠️  Some dependencies may have failed. Continuing..."
}

# Copy agent scripts
echo ""
echo "📋 Copying agent scripts..."
if [ -d "$SCRIPT_DIR/agents" ]; then
    cp -r "$SCRIPT_DIR/agents/"* /home/pi/NeuroLinux/scripts/agents/
    chown -R pi:pi /home/pi/NeuroLinux/scripts/agents/
fi

# Copy main scripts
echo "📋 Copying main scripts..."
for script in nis-hub-client.py resource-monitor.py; do
    if [ -f "$SCRIPT_DIR/$script" ]; then
        cp "$SCRIPT_DIR/$script" /home/pi/NeuroLinux/scripts/
        chmod +x /home/pi/NeuroLinux/scripts/$script
    fi
done
chown -R pi:pi /home/pi/NeuroLinux/scripts/

# Create first-contact config
echo ""
echo "⚙️  Creating configuration files..."
cat > "$CONFIG_DIR/first-contact.toml" << 'EOF'
# NeuroLinux First-Contact Security Configuration

[security]
enabled = true
key_path = "/etc/neurolinux/keys"
cert_path = "/etc/neurolinux/certs"

[authentication]
method = "ed25519"
token_expiry = 3600

[network]
allowed_peers = []
discovery = true

[logging]
level = "info"
file = "/var/log/neurolinux/first-contact.log"
EOF

mkdir -p /var/log/neurolinux
chown pi:pi /var/log/neurolinux

# Install systemd services
echo ""
echo "🔧 Installing systemd services..."

SERVICES=(
    "first-contact"
    "resource-monitor"
    "nis-hub-client"
    "perception-agent"
    "reasoning-agent"
    "action-agent"
)

for service in "${SERVICES[@]}"; do
    if [ -f "$SCRIPT_DIR/services/${service}.service" ]; then
        echo "  Installing ${service}.service..."
        cp "$SCRIPT_DIR/services/${service}.service" "$SERVICE_DIR/"
        chmod 644 "$SERVICE_DIR/${service}.service"
        
        # Update NIS_HUB_URL in nis-hub-client service
        if [ "$service" = "nis-hub-client" ]; then
            sed -i "s|http://192.168.1.100:8003|$NIS_HUB_URL|g" "$SERVICE_DIR/${service}.service"
        fi
    fi
done

# Reload systemd
echo ""
echo "🔄 Reloading systemd..."
systemctl daemon-reload

# Enable services
echo ""
echo "✅ Enabling services..."
for service in "${SERVICES[@]}"; do
    if [ -f "$SERVICE_DIR/${service}.service" ]; then
        systemctl enable "${service}.service" 2>/dev/null || true
        echo "  Enabled: ${service}"
    fi
done

# Start services
echo ""
echo "🚀 Starting services..."

# Start in order
systemctl start first-contact.service 2>/dev/null || echo "  ⚠️  first-contact not started (binary may need rebuild)"
sleep 1

systemctl start resource-monitor.service || echo "  ⚠️  resource-monitor failed to start"
sleep 1

systemctl start perception-agent.service || echo "  ⚠️  perception-agent failed to start"
systemctl start reasoning-agent.service || echo "  ⚠️  reasoning-agent failed to start"
systemctl start action-agent.service || echo "  ⚠️  action-agent failed to start"
sleep 1

systemctl start nis-hub-client.service || echo "  ⚠️  nis-hub-client failed to start"

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                 Installation Complete!                        ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Services installed:"
echo "  • first-contact      - Security daemon"
echo "  • resource-monitor   - System monitoring (:8080)"
echo "  • nis-hub-client     - NIS-HUB connection"
echo "  • perception-agent   - Sensor data collection"
echo "  • reasoning-agent    - Decision making"
echo "  • action-agent       - Command execution"
echo ""
echo "Commands:"
echo "  Status:    sudo systemctl status neurolinux-*"
echo "  Logs:      journalctl -u perception-agent -f"
echo "  Monitor:   http://$(hostname).local:8080"
echo ""
echo "NIS-HUB:     $NIS_HUB_URL"
echo ""
