#!/bin/bash
#
# NeuroLinux Deployment Script for Raspberry Pi
#
# Usage:
#   ./scripts/deploy-to-pi.sh [PI_HOST] [OPTIONS]
#
# Examples:
#   ./scripts/deploy-to-pi.sh                    # Deploy to neurolinux.local
#   ./scripts/deploy-to-pi.sh 192.168.1.100      # Deploy to specific IP
#   ./scripts/deploy-to-pi.sh pi@mypi.local      # Deploy with custom user
#
# Options:
#   --full        Full deployment (services + UI + models)
#   --services    Deploy services only
#   --ui          Deploy UI only
#   --config      Deploy config only
#   --restart     Restart all services after deploy
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
PI_HOST="${1:-neurolinux.local}"
PI_USER="neuro"
DEPLOY_MODE="full"
RESTART_SERVICES=false

# Parse host
if [[ "$PI_HOST" == *"@"* ]]; then
    PI_USER="${PI_HOST%%@*}"
    PI_HOST="${PI_HOST#*@}"
fi

# Parse options
shift || true
while [[ $# -gt 0 ]]; do
    case $1 in
        --full) DEPLOY_MODE="full" ;;
        --services) DEPLOY_MODE="services" ;;
        --ui) DEPLOY_MODE="ui" ;;
        --config) DEPLOY_MODE="config" ;;
        --restart) RESTART_SERVICES=true ;;
        *) echo "Unknown option: $1"; exit 1 ;;
    esac
    shift
done

# Paths
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
OVERLAY_DIR="$PROJECT_ROOT/neurolinux-os/buildroot/board/neurolinux/overlay"
UI_DIR="$PROJECT_ROOT/phase4-distributed/neurohub-ui"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║          NeuroLinux Deployment Script v0.5.3               ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "  Target:  ${GREEN}${PI_USER}@${PI_HOST}${NC}"
echo -e "  Mode:    ${YELLOW}${DEPLOY_MODE}${NC}"
echo ""

# Check SSH connectivity
echo -e "${BLUE}[1/6] Checking SSH connectivity...${NC}"
if ! ssh -o ConnectTimeout=5 -o BatchMode=yes "${PI_USER}@${PI_HOST}" "echo 'Connected'" 2>/dev/null; then
    echo -e "${RED}Error: Cannot connect to ${PI_USER}@${PI_HOST}${NC}"
    echo "Make sure:"
    echo "  1. The Pi is powered on and connected to the network"
    echo "  2. SSH is enabled on the Pi"
    echo "  3. You have SSH key authentication set up"
    echo ""
    echo "To set up SSH keys:"
    echo "  ssh-copy-id ${PI_USER}@${PI_HOST}"
    exit 1
fi
echo -e "${GREEN}✓ SSH connection successful${NC}"

# Create remote directories
echo -e "${BLUE}[2/6] Creating remote directories...${NC}"
ssh "${PI_USER}@${PI_HOST}" "sudo mkdir -p /opt/neurolinux /etc/neurolinux /var/log/neurolinux"
ssh "${PI_USER}@${PI_HOST}" "sudo chown -R ${PI_USER}:${PI_USER} /opt/neurolinux /var/log/neurolinux"
echo -e "${GREEN}✓ Directories created${NC}"

# Deploy services
if [[ "$DEPLOY_MODE" == "full" || "$DEPLOY_MODE" == "services" ]]; then
    echo -e "${BLUE}[3/6] Deploying services...${NC}"
    
    # Core services
    rsync -avz --progress \
        "$OVERLAY_DIR/opt/neurolinux/"*.py \
        "${PI_USER}@${PI_HOST}:/opt/neurolinux/"
    
    # Requirements
    rsync -avz --progress \
        "$OVERLAY_DIR/opt/neurolinux/"*.txt \
        "${PI_USER}@${PI_HOST}:/opt/neurolinux/" 2>/dev/null || true
    
    # Install Python dependencies
    echo "Installing Python dependencies..."
    ssh "${PI_USER}@${PI_HOST}" "pip3 install --user fastapi uvicorn httpx pydantic numpy cryptography PyJWT 2>/dev/null || true"
    
    echo -e "${GREEN}✓ Services deployed${NC}"
fi

# Deploy systemd services
if [[ "$DEPLOY_MODE" == "full" || "$DEPLOY_MODE" == "services" ]]; then
    echo -e "${BLUE}[4/6] Deploying systemd services...${NC}"
    
    # Copy service files
    rsync -avz --progress \
        "$OVERLAY_DIR/etc/systemd/system/"*.service \
        "${PI_USER}@${PI_HOST}:/tmp/"
    
    # Install service files (requires sudo)
    ssh "${PI_USER}@${PI_HOST}" "sudo mv /tmp/*.service /etc/systemd/system/ 2>/dev/null || true"
    ssh "${PI_USER}@${PI_HOST}" "sudo systemctl daemon-reload"
    
    echo -e "${GREEN}✓ Systemd services deployed${NC}"
fi

# Deploy UI
if [[ "$DEPLOY_MODE" == "full" || "$DEPLOY_MODE" == "ui" ]]; then
    echo -e "${BLUE}[5/6] Deploying NeuroHub UI...${NC}"
    
    if [[ -d "$UI_DIR" ]]; then
        # Build UI if not already built
        if [[ ! -d "$UI_DIR/.next" ]]; then
            echo "Building UI..."
            (cd "$UI_DIR" && npm run build)
        fi
        
        # Deploy built UI
        rsync -avz --progress --delete \
            "$UI_DIR/.next" \
            "$UI_DIR/public" \
            "$UI_DIR/package.json" \
            "$UI_DIR/next.config.js" \
            "${PI_USER}@${PI_HOST}:~/neurohub-ui/" 2>/dev/null || true
        
        # Install production dependencies
        ssh "${PI_USER}@${PI_HOST}" "cd ~/neurohub-ui && npm install --production 2>/dev/null || true"
        
        echo -e "${GREEN}✓ UI deployed${NC}"
    else
        echo -e "${YELLOW}⚠ UI directory not found, skipping${NC}"
    fi
fi

# Deploy configuration
if [[ "$DEPLOY_MODE" == "full" || "$DEPLOY_MODE" == "config" ]]; then
    echo -e "${BLUE}[6/6] Deploying configuration...${NC}"
    
    # neuroctl CLI
    rsync -avz --progress \
        "$OVERLAY_DIR/usr/local/bin/neuroctl" \
        "${PI_USER}@${PI_HOST}:/tmp/"
    ssh "${PI_USER}@${PI_HOST}" "sudo mv /tmp/neuroctl /usr/local/bin/ && sudo chmod +x /usr/local/bin/neuroctl"
    
    echo -e "${GREEN}✓ Configuration deployed${NC}"
fi

# Restart services if requested
if [[ "$RESTART_SERVICES" == true ]]; then
    echo -e "${BLUE}Restarting services...${NC}"
    
    SERVICES="cognitive integration bitnet federation voice vision embodiment neurostore"
    for svc in $SERVICES; do
        ssh "${PI_USER}@${PI_HOST}" "sudo systemctl restart ${svc}.service 2>/dev/null || true"
    done
    
    echo -e "${GREEN}✓ Services restarted${NC}"
fi

# Summary
echo ""
echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║                 Deployment Complete!                       ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Next steps:"
echo "  1. SSH into the Pi:  ssh ${PI_USER}@${PI_HOST}"
echo "  2. Check status:     neuroctl status"
echo "  3. Start services:   neuroctl start all"
echo "  4. View dashboard:   http://${PI_HOST}:3000"
echo ""
echo "Service ports:"
echo "  • Integration API:  http://${PI_HOST}:8008"
echo "  • Cognitive API:    http://${PI_HOST}:8007"
echo "  • BitNet LLM:       http://${PI_HOST}:8001"
echo "  • NeuroHub UI:      http://${PI_HOST}:3000"
echo ""
