#!/bin/bash
# NeuroLinux First Boot Setup Script
# Runs once on first boot to configure the system

set -e

FIRST_BOOT_FLAG="/etc/neurolinux/.first-boot-done"

if [ -f "$FIRST_BOOT_FLAG" ]; then
    echo "First boot already completed"
    exit 0
fi

echo "=========================================="
echo "  NeuroLinux First Boot Setup"
echo "  Version: 0.5.0-alpha"
echo "=========================================="

# Create directories
mkdir -p /etc/neurolinux
mkdir -p /var/log/neurolinux
mkdir -p /var/backups/neurolinux

# Set hostname
if [ ! -f /etc/neurolinux/.hostname-set ]; then
    hostnamectl set-hostname NeuroLinux
    touch /etc/neurolinux/.hostname-set
    echo "Hostname set to NeuroLinux"
fi

# Enable services
systemctl enable neurolinux-core
systemctl enable neurohub-ui
systemctl enable neurolinux-autonomous
systemctl enable docker

# Start Docker containers if not running
if ! docker ps | grep -q neurolinux; then
    echo "Starting NIS Protocol container..."
    docker start neurolinux 2>/dev/null || echo "Container not found, will be created on next boot"
fi

# Configure camera
if [ -e /dev/video0 ]; then
    echo "Camera detected"
fi

# Configure CAN bus
if [ -e /dev/ttyACM0 ]; then
    echo "Arduino CAN bridge detected"
fi

# Set permissions
chown -R pi:pi /home/pi/neurohub-ui 2>/dev/null || true

# Create first boot flag
touch "$FIRST_BOOT_FLAG"

echo "=========================================="
echo "  First boot setup complete!"
echo "  Access dashboard at http://neurolinux.local:3000"
echo "=========================================="

exit 0
