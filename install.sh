#!/bin/bash
# NeuroLinux Installation Script

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m'

# Variables
INSTALL_DIR="/opt/neurolinux"
CONFIG_DIR="/etc/neurolinux"
LOG_DIR="/var/log/neurolinux"
DATA_DIR="/var/lib/neurolinux"
SYSTEMD_DIR="/etc/systemd/system"

# Print banner
echo -e "${BLUE}====================================="
echo "NeuroLinux Installation Script"
echo "=====================================\n${NC}"

# Check if running as root
if [ "$(id -u)" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run as root${NC}"
    echo "Please run: sudo $0"
    exit 1
fi

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Check system requirements
echo -e "${YELLOW}Checking system requirements...${NC}"

# Check OS
if [ -f /etc/os-release ]; then
    . /etc/os-release
    echo -e "✅ Operating System: ${GREEN}$NAME $VERSION_ID${NC}"
else
    echo -e "${RED}Error: Unsupported operating system${NC}"
    exit 1
fi

# Check architecture
ARCH=$(uname -m)
if [[ "$ARCH" == "x86_64" || "$ARCH" == "aarch64" ]]; then
    echo -e "✅ Architecture: ${GREEN}$ARCH${NC}"
else
    echo -e "${RED}Error: Unsupported architecture: $ARCH${NC}"
    echo "NeuroLinux requires x86_64 or aarch64 architecture"
    exit 1
fi

# Check dependencies
echo -e "\n${YELLOW}Checking dependencies...${NC}"
MISSING_DEPS=0

for cmd in git python3 docker docker-compose cargo; do
    if command_exists $cmd; then
        echo -e "✅ $cmd: ${GREEN}Found${NC}"
    else
        echo -e "❌ $cmd: ${RED}Not found${NC}"
        MISSING_DEPS=1
    fi
done

if [ $MISSING_DEPS -eq 1 ]; then
    echo -e "\n${YELLOW}Installing missing dependencies...${NC}"
    apt-get update
    apt-get install -y git python3 python3-pip docker.io docker-compose curl
    
    # Install Rust if not present
    if ! command_exists cargo; then
        echo "Installing Rust..."
        curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
        source $HOME/.cargo/env
    fi
fi

# Create directories
echo -e "\n${YELLOW}Creating directories...${NC}"
mkdir -p $INSTALL_DIR $CONFIG_DIR $LOG_DIR $DATA_DIR

# Clone repository if not already present
if [ ! -d "$INSTALL_DIR/.git" ]; then
    echo -e "\n${YELLOW}Cloning NeuroLinux repository...${NC}"
    git clone https://github.com/neurolinux/neurolinux.git $INSTALL_DIR
else
    echo -e "\n${YELLOW}Updating NeuroLinux repository...${NC}"
    cd $INSTALL_DIR
    git pull
fi

# Build components
echo -e "\n${YELLOW}Building NeuroLinux components...${NC}"

# Build Phase 2: NeuroKernel
echo "Building NeuroKernel..."
cd $INSTALL_DIR/phase2-neurokernel
cargo build --release
cp target/release/neurokernel /usr/local/bin/

# Build Phase 3: System Layer
echo "Building System Layer components..."
cd $INSTALL_DIR/phase3-system/first-contact
cargo build --release
cp target/release/first-contact /usr/local/bin/

cd $INSTALL_DIR/phase3-system/neuroctl
cargo build --release
cp target/release/neuroctl /usr/local/bin/

# Install Python dependencies
echo "Installing Python dependencies..."
cd $INSTALL_DIR/phase0-foundation
pip3 install -r requirements_bridge.txt

# Install systemd services
echo -e "\n${YELLOW}Installing systemd services...${NC}"
cp $INSTALL_DIR/phase3-system/systemd-services/*.service $SYSTEMD_DIR/

# Create configuration files
echo -e "\n${YELLOW}Creating configuration files...${NC}"
mkdir -p $CONFIG_DIR/security

# Copy default configurations
cp $INSTALL_DIR/phase3-system/config/*.toml $CONFIG_DIR/

# Generate security keys
echo "Generating security keys..."
first-contact keygen --output $CONFIG_DIR/security/keys

# Set permissions
echo -e "\n${YELLOW}Setting permissions...${NC}"
chmod 600 $CONFIG_DIR/security/keys
chmod 644 $CONFIG_DIR/*.toml
chmod 755 /usr/local/bin/neurokernel
chmod 755 /usr/local/bin/first-contact
chmod 755 /usr/local/bin/neuroctl

# Create neurolinux user and group
echo -e "\n${YELLOW}Creating neurolinux user...${NC}"
id -u neurolinux &>/dev/null || useradd -r -d $DATA_DIR -s /bin/false neurolinux
chown -R neurolinux:neurolinux $DATA_DIR $LOG_DIR

# Enable and start services
echo -e "\n${YELLOW}Enabling services...${NC}"
systemctl daemon-reload
systemctl enable first-contact.service
systemctl enable neurokernel.service
systemctl enable neuronet.service

# Install Docker components
echo -e "\n${YELLOW}Setting up Docker components...${NC}"
cd $INSTALL_DIR
cp .env-docker-example .env
docker-compose build

# Final steps
echo -e "\n${GREEN}====================================="
echo "NeuroLinux Installation Complete!"
echo "=====================================\n${NC}"

echo -e "To start NeuroLinux services, run:"
echo -e "${BLUE}  sudo systemctl start first-contact${NC}"
echo -e "${BLUE}  sudo systemctl start neurokernel${NC}"
echo -e "${BLUE}  sudo systemctl start neuronet${NC}"

echo -e "\nTo start Docker containers, run:"
echo -e "${BLUE}  cd $INSTALL_DIR && docker-compose up -d${NC}"

echo -e "\nTo check system status, run:"
echo -e "${BLUE}  neuroctl system status${NC}"

echo -e "\nFor more information, see the documentation in:"
echo -e "${BLUE}  $INSTALL_DIR/docs/${NC}"

echo -e "\n${YELLOW}Thank you for installing NeuroLinux!${NC}"
