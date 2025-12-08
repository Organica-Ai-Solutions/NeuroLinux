#!/bin/bash
# NIS Car - Serial CAN Setup Script
# Configures Longan Serial CAN Module via slcand

set -e

SERIAL_PORT="${1:-/dev/ttyAMA0}"
CAN_INTERFACE="${2:-slcan0}"
BITRATE="${3:-500000}"

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║           NIS Car - Serial CAN Setup                         ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Serial Port:   $SERIAL_PORT"
echo "CAN Interface: $CAN_INTERFACE"
echo "Bitrate:       $BITRATE"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "⚠️  Please run as root (sudo)"
    exit 1
fi

# Install can-utils if not present
if ! command -v slcand &> /dev/null; then
    echo "📦 Installing can-utils..."
    apt-get update
    apt-get install -y can-utils
fi

# Stop existing slcand
echo "🛑 Stopping existing slcand..."
pkill slcand 2>/dev/null || true
ip link set down $CAN_INTERFACE 2>/dev/null || true

# Configure serial port
echo "⚙️  Configuring serial port..."
stty -F $SERIAL_PORT 115200 raw -echo -echoe -echok

# Map bitrate to slcand speed
case $BITRATE in
    10000)   SPEED=0 ;;
    20000)   SPEED=1 ;;
    50000)   SPEED=2 ;;
    100000)  SPEED=3 ;;
    125000)  SPEED=4 ;;
    250000)  SPEED=5 ;;
    500000)  SPEED=6 ;;
    800000)  SPEED=7 ;;
    1000000) SPEED=8 ;;
    *)
        echo "❌ Unsupported bitrate: $BITRATE"
        exit 1
        ;;
esac

# Start slcand
echo "🚀 Starting slcand (speed=$SPEED)..."
slcand -o -c -s$SPEED $SERIAL_PORT $CAN_INTERFACE

# Wait for interface
sleep 1

# Bring up interface
echo "🔗 Bringing up $CAN_INTERFACE..."
ip link set up $CAN_INTERFACE

# Verify
if ip link show $CAN_INTERFACE | grep -q "UP"; then
    echo ""
    echo "✅ CAN interface $CAN_INTERFACE is UP"
    echo ""
    echo "Test commands:"
    echo "  candump $CAN_INTERFACE          # Monitor CAN traffic"
    echo "  cansend $CAN_INTERFACE 7DF#0201050000000000  # Query coolant temp"
    echo ""
else
    echo "❌ Failed to bring up $CAN_INTERFACE"
    exit 1
fi

# Create systemd service
cat > /etc/systemd/system/slcand.service << EOF
[Unit]
Description=Serial CAN Daemon (slcand)
After=network.target

[Service]
Type=forking
ExecStartPre=/bin/stty -F $SERIAL_PORT 115200 raw -echo -echoe -echok
ExecStart=/usr/bin/slcand -o -c -s$SPEED $SERIAL_PORT $CAN_INTERFACE
ExecStartPost=/bin/sleep 1
ExecStartPost=/sbin/ip link set up $CAN_INTERFACE
ExecStop=/sbin/ip link set down $CAN_INTERFACE
ExecStopPost=/usr/bin/pkill -f "slcand.*$SERIAL_PORT"
Restart=on-failure
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
echo "📝 Created systemd service: slcand.service"
echo "   Enable with: sudo systemctl enable slcand"
echo "   Start with:  sudo systemctl start slcand"
