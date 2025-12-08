#!/bin/bash
# NIS Car - Install All Services
# Run on Raspberry Pi to install systemd services

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_DIR="/etc/systemd/system"

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           NIS Car - Service Installation                     ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "Please run as root (sudo ./install-services.sh)"
    exit 1
fi

# Install Python dependencies
echo ""
echo "📦 Installing Python dependencies..."
pip3 install -r "$SCRIPT_DIR/requirements.txt" || {
    echo "⚠️  Some dependencies may have failed. Continuing..."
}

# Create dashcam directory
echo ""
echo "📁 Creating directories..."
mkdir -p /home/pi/dashcam
chown pi:pi /home/pi/dashcam

# Download Vosk model if not present
VOSK_MODEL_DIR="/home/pi/vosk-model-small-en-us"
if [ ! -d "$VOSK_MODEL_DIR" ]; then
    echo ""
    echo "📥 Downloading Vosk speech model..."
    cd /home/pi
    wget -q https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -O vosk-model.zip || {
        echo "⚠️  Failed to download Vosk model. Voice commands will run in simulation mode."
    }
    if [ -f vosk-model.zip ]; then
        unzip -q vosk-model.zip
        mv vosk-model-small-en-us-0.15 vosk-model-small-en-us
        rm vosk-model.zip
        chown -R pi:pi vosk-model-small-en-us
    fi
fi

# Install services
echo ""
echo "🔧 Installing systemd services..."

SERVICES=(
    "nis-car-manager"
    "nis-car-telemetry"
    "nis-car-dashboard"
    "nis-car-gps"
    "nis-car-camera"
    "nis-car-voice"
    "nis-car-logger"
)

for service in "${SERVICES[@]}"; do
    if [ -f "$SCRIPT_DIR/${service}.service" ]; then
        echo "  Installing ${service}.service..."
        cp "$SCRIPT_DIR/${service}.service" "$SERVICE_DIR/"
        chmod 644 "$SERVICE_DIR/${service}.service"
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

# Start core services
echo ""
echo "🚀 Starting core services..."
systemctl start nis-car-manager.service || echo "  ⚠️  manager failed to start"
sleep 1
systemctl start nis-car-telemetry.service || echo "  ⚠️  telemetry failed to start"
sleep 2
systemctl start nis-car-dashboard.service || echo "  ⚠️  dashboard failed to start"

echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                    Installation Complete!                     ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Services installed:"
echo "  • nis-car-manager    - Agent control API (:8003)"
echo "  • nis-car-telemetry  - WebSocket telemetry server (:8002)"
echo "  • nis-car-dashboard  - React dashboard (:3000)"
echo "  • nis-car-gps        - GPS location agent"
echo "  • nis-car-camera     - Camera/vision agent"
echo "  • nis-car-voice      - Voice command agent"
echo ""
echo "Commands:"
echo "  Start all:    sudo systemctl start nis-car-*"
echo "  Stop all:     sudo systemctl stop nis-car-*"
echo "  Status:       sudo systemctl status nis-car-*"
echo "  Logs:         journalctl -u nis-car-telemetry -f"
echo ""
echo "Dashboard: http://$(hostname).local:3000"
echo ""
