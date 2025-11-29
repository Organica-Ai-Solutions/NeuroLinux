#!/bin/bash
# NeuroLinux Deployment Script
# Deploy NIS Protocol agents for drones, droids, or smart cities

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_DIR="$(dirname "$SCRIPT_DIR")"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_banner() {
    echo -e "${BLUE}"
    echo "╔═══════════════════════════════════════════════════════════╗"
    echo "║                                                           ║"
    echo "║   ███╗   ██╗███████╗██╗   ██╗██████╗  ██████╗             ║"
    echo "║   ████╗  ██║██╔════╝██║   ██║██╔══██╗██╔═══██╗            ║"
    echo "║   ██╔██╗ ██║█████╗  ██║   ██║██████╔╝██║   ██║            ║"
    echo "║   ██║╚██╗██║██╔══╝  ██║   ██║██╔══██╗██║   ██║            ║"
    echo "║   ██║ ╚████║███████╗╚██████╔╝██║  ██║╚██████╔╝            ║"
    echo "║   ╚═╝  ╚═══╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝             ║"
    echo "║                                                           ║"
    echo "║           Deployment for Autonomous Systems               ║"
    echo "║                                                           ║"
    echo "╚═══════════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

usage() {
    echo "Usage: $0 <deployment-type> [options]"
    echo ""
    echo "Deployment Types:"
    echo "  drone       Deploy drone/UAV agents"
    echo "  droid       Deploy robot/droid agents"
    echo "  smart-city  Deploy smart city edge node agents"
    echo ""
    echo "Options:"
    echo "  --target <ip>    Target device IP (default: localhost)"
    echo "  --user <user>    SSH user (default: neuro)"
    echo "  --dry-run        Show what would be deployed"
    echo "  --help           Show this help"
    echo ""
    echo "Examples:"
    echo "  $0 drone"
    echo "  $0 droid --target 192.168.1.100"
    echo "  $0 smart-city --target pi5.local --user pi"
}

# Parse arguments
DEPLOYMENT_TYPE=""
TARGET="localhost"
SSH_USER="neuro"
DRY_RUN=false

while [[ $# -gt 0 ]]; do
    case $1 in
        drone|droid|smart-city)
            DEPLOYMENT_TYPE="$1"
            shift
            ;;
        --target)
            TARGET="$2"
            shift 2
            ;;
        --user)
            SSH_USER="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --help)
            usage
            exit 0
            ;;
        *)
            echo -e "${RED}Unknown option: $1${NC}"
            usage
            exit 1
            ;;
    esac
done

if [ -z "$DEPLOYMENT_TYPE" ]; then
    echo -e "${RED}Error: Deployment type required${NC}"
    usage
    exit 1
fi

print_banner

echo -e "${GREEN}Deployment Type:${NC} $DEPLOYMENT_TYPE"
echo -e "${GREEN}Target:${NC} $TARGET"
echo -e "${GREEN}User:${NC} $SSH_USER"
echo ""

# Deployment directory
DEPLOY_DIR="$SCRIPT_DIR/$DEPLOYMENT_TYPE"

if [ ! -d "$DEPLOY_DIR" ]; then
    echo -e "${RED}Error: Deployment directory not found: $DEPLOY_DIR${NC}"
    exit 1
fi

# Files to deploy
AGENTS_DIR="$DEPLOY_DIR/agents"
CONFIG_DIR="$DEPLOY_DIR/config"

echo -e "${BLUE}=== Checking deployment files ===${NC}"

if [ -d "$AGENTS_DIR" ]; then
    echo -e "${GREEN}✓${NC} Agents directory found"
    ls -la "$AGENTS_DIR"/*.py 2>/dev/null || echo "  No Python agents found"
else
    echo -e "${YELLOW}!${NC} No agents directory"
fi

echo ""

# Dry run check
if [ "$DRY_RUN" = true ]; then
    echo -e "${YELLOW}=== DRY RUN - No changes will be made ===${NC}"
    echo ""
    echo "Would deploy to: $SSH_USER@$TARGET"
    echo "Files:"
    find "$DEPLOY_DIR" -type f -name "*.py" -o -name "*.yaml" -o -name "*.yml" 2>/dev/null
    exit 0
fi

# Local deployment
if [ "$TARGET" = "localhost" ]; then
    echo -e "${BLUE}=== Local Deployment ===${NC}"
    
    # Create target directories
    sudo mkdir -p /opt/neurolinux/agents
    sudo mkdir -p /etc/neurolinux
    
    # Copy agents
    if [ -d "$AGENTS_DIR" ]; then
        echo "Copying agents..."
        sudo cp "$AGENTS_DIR"/*.py /opt/neurolinux/agents/ 2>/dev/null || true
    fi
    
    # Copy configs
    if [ -d "$CONFIG_DIR" ]; then
        echo "Copying configs..."
        sudo cp "$CONFIG_DIR"/*.yaml /etc/neurolinux/ 2>/dev/null || true
    fi
    
    # Install Python dependencies
    echo "Installing dependencies..."
    pip3 install pymavlink opencv-python ultralytics paho-mqtt pigpio smbus2 2>/dev/null || true
    
    echo -e "${GREEN}✓ Local deployment complete${NC}"
    
else
    echo -e "${BLUE}=== Remote Deployment to $TARGET ===${NC}"
    
    # Check SSH connectivity
    echo "Checking SSH connection..."
    if ! ssh -o ConnectTimeout=5 "$SSH_USER@$TARGET" "echo 'Connected'" 2>/dev/null; then
        echo -e "${RED}Error: Cannot connect to $SSH_USER@$TARGET${NC}"
        exit 1
    fi
    
    # Create target directories
    ssh "$SSH_USER@$TARGET" "sudo mkdir -p /opt/neurolinux/agents /etc/neurolinux"
    
    # Copy agents
    if [ -d "$AGENTS_DIR" ]; then
        echo "Copying agents..."
        scp "$AGENTS_DIR"/*.py "$SSH_USER@$TARGET:/tmp/" 2>/dev/null || true
        ssh "$SSH_USER@$TARGET" "sudo mv /tmp/*.py /opt/neurolinux/agents/"
    fi
    
    # Copy configs
    if [ -d "$CONFIG_DIR" ]; then
        echo "Copying configs..."
        scp "$CONFIG_DIR"/*.yaml "$SSH_USER@$TARGET:/tmp/" 2>/dev/null || true
        ssh "$SSH_USER@$TARGET" "sudo mv /tmp/*.yaml /etc/neurolinux/"
    fi
    
    # Install dependencies
    echo "Installing dependencies on target..."
    ssh "$SSH_USER@$TARGET" "pip3 install pymavlink opencv-python ultralytics paho-mqtt pigpio smbus2 2>/dev/null || true"
    
    echo -e "${GREEN}✓ Remote deployment complete${NC}"
fi

echo ""
echo -e "${GREEN}=== Deployment Summary ===${NC}"
echo "Type: $DEPLOYMENT_TYPE"
echo "Target: $TARGET"
echo ""
echo "Next steps:"
echo "  1. Configure agents in /etc/neurolinux/"
echo "  2. Start agents with: neuroctl agent start"
echo "  3. Check status with: neuroctl status"
echo ""
echo -e "${BLUE}Documentation: $DEPLOY_DIR/README.md${NC}"
