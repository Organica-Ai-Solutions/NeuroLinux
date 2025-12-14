#!/bin/bash
#
# NeuroLinux Initial Setup Script for Raspberry Pi
#
# Run this on a fresh Raspberry Pi OS installation to prepare it for NeuroLinux.
#
# Usage:
#   curl -sSL https://raw.githubusercontent.com/Organica-Ai-Solutions/NeuroLinux/main/scripts/setup-pi.sh | bash
#
# Or download and run:
#   wget https://raw.githubusercontent.com/Organica-Ai-Solutions/NeuroLinux/main/scripts/setup-pi.sh
#   chmod +x setup-pi.sh
#   ./setup-pi.sh
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}"
echo "╔════════════════════════════════════════════════════════════╗"
echo "║         NeuroLinux Setup Script for Raspberry Pi          ║"
echo "║                     Version 0.5.3                          ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Check if running on Raspberry Pi
if [[ ! -f /proc/device-tree/model ]] || ! grep -q "Raspberry Pi" /proc/device-tree/model 2>/dev/null; then
    echo -e "${YELLOW}Warning: This doesn't appear to be a Raspberry Pi${NC}"
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Check for root
if [[ $EUID -eq 0 ]]; then
    echo -e "${RED}Error: Don't run this script as root${NC}"
    echo "Run as a regular user with sudo access"
    exit 1
fi

echo -e "${BLUE}[1/8] Updating system packages...${NC}"
sudo apt-get update
sudo apt-get upgrade -y

echo -e "${BLUE}[2/8] Installing system dependencies...${NC}"
sudo apt-get install -y \
    python3 python3-pip python3-venv \
    git curl wget \
    build-essential cmake \
    libffi-dev libssl-dev \
    libjpeg-dev zlib1g-dev \
    libopenblas-dev \
    nodejs npm \
    docker.io docker-compose \
    avahi-daemon avahi-utils \
    i2c-tools \
    can-utils \
    v4l-utils

echo -e "${BLUE}[3/8] Configuring Docker...${NC}"
sudo usermod -aG docker $USER
sudo systemctl enable docker
sudo systemctl start docker

echo -e "${BLUE}[4/8] Installing Python packages...${NC}"
pip3 install --user --upgrade pip
pip3 install --user \
    fastapi uvicorn httpx \
    pydantic numpy \
    cryptography PyJWT \
    aiohttp websockets \
    pillow opencv-python-headless \
    vosk sounddevice

echo -e "${BLUE}[5/8] Creating NeuroLinux directories...${NC}"
sudo mkdir -p /opt/neurolinux
sudo mkdir -p /etc/neurolinux
sudo mkdir -p /var/log/neurolinux
sudo chown -R $USER:$USER /opt/neurolinux /var/log/neurolinux

echo -e "${BLUE}[6/8] Enabling hardware interfaces...${NC}"
# Enable I2C
if ! grep -q "^dtparam=i2c_arm=on" /boot/config.txt 2>/dev/null; then
    echo "dtparam=i2c_arm=on" | sudo tee -a /boot/config.txt
fi

# Enable SPI
if ! grep -q "^dtparam=spi=on" /boot/config.txt 2>/dev/null; then
    echo "dtparam=spi=on" | sudo tee -a /boot/config.txt
fi

# Enable Camera
if ! grep -q "^start_x=1" /boot/config.txt 2>/dev/null; then
    echo "start_x=1" | sudo tee -a /boot/config.txt
    echo "gpu_mem=128" | sudo tee -a /boot/config.txt
fi

# Enable CAN (if MCP2515 connected)
if ! grep -q "mcp2515" /boot/config.txt 2>/dev/null; then
    echo "# Uncomment for CAN bus support with MCP2515" | sudo tee -a /boot/config.txt
    echo "#dtoverlay=mcp2515-can0,oscillator=8000000,interrupt=25" | sudo tee -a /boot/config.txt
fi

echo -e "${BLUE}[7/8] Setting up mDNS hostname...${NC}"
CURRENT_HOSTNAME=$(hostname)
if [[ "$CURRENT_HOSTNAME" != "neurolinux" ]]; then
    read -p "Change hostname to 'neurolinux'? (Y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Nn]$ ]]; then
        sudo hostnamectl set-hostname neurolinux
        echo "127.0.1.1 neurolinux" | sudo tee -a /etc/hosts
    fi
fi

echo -e "${BLUE}[8/8] Creating neuroctl symlink...${NC}"
if [[ -f /opt/neurolinux/neuroctl ]]; then
    sudo ln -sf /opt/neurolinux/neuroctl /usr/local/bin/neuroctl
fi

# Summary
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║              NeuroLinux Setup Complete!                    ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "What was installed:"
echo "  ✓ System dependencies (Python, Node.js, Docker, etc.)"
echo "  ✓ Python packages (FastAPI, NumPy, OpenCV, etc.)"
echo "  ✓ NeuroLinux directories (/opt/neurolinux, /etc/neurolinux)"
echo "  ✓ Hardware interfaces (I2C, SPI, Camera)"
echo ""
echo -e "${YELLOW}IMPORTANT: Please reboot your Pi to apply all changes:${NC}"
echo "  sudo reboot"
echo ""
echo "After reboot, deploy NeuroLinux from your development machine:"
echo "  ./scripts/deploy-to-pi.sh neurolinux.local"
echo ""
echo "Or clone and run directly on the Pi:"
echo "  git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git"
echo "  cd NeuroLinux"
echo "  ./scripts/deploy-to-pi.sh localhost"
echo ""
