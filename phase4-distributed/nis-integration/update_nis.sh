#!/bin/bash
#
# NIS Protocol Update Script for NeuroLinux
#
# This script updates the NIS Protocol integration in NeuroLinux by pulling the latest
# version from the official GitHub repository.
#
# Usage:
#   ./update_nis.sh [--branch BRANCH] [--force] [--no-backup]
#

set -e

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print header
echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}  NIS Protocol Update for NeuroLinux  ${NC}"
echo -e "${BLUE}=======================================${NC}"
echo ""

# Check if python3 is installed
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: python3 is not installed${NC}"
    echo "Please install Python 3 and try again."
    exit 1
fi

# Check if git is installed
if ! command -v git &> /dev/null; then
    echo -e "${RED}Error: git is not installed${NC}"
    echo "Please install git and try again."
    exit 1
fi

# Check if the update script exists
if [ ! -f "$SCRIPT_DIR/update_nis.py" ]; then
    echo -e "${RED}Error: update_nis.py not found${NC}"
    echo "Please make sure you are running this script from the nis-integration directory."
    exit 1
fi

# Make the update script executable
chmod +x "$SCRIPT_DIR/update_nis.py"

# Print current version information
echo -e "${BLUE}Current NIS Protocol version:${NC}"
if [ -f "$SCRIPT_DIR/VERSION" ]; then
    cat "$SCRIPT_DIR/VERSION"
else
    echo "Unknown (VERSION file not found)"
fi
echo ""

# Run the update script
echo -e "${YELLOW}Starting update process...${NC}"
python3 "$SCRIPT_DIR/update_nis.py" "$@"
UPDATE_STATUS=$?

if [ $UPDATE_STATUS -eq 0 ]; then
    echo ""
    echo -e "${GREEN}Update completed successfully!${NC}"
    
    # Print new version information
    echo -e "${BLUE}New NIS Protocol version:${NC}"
    if [ -f "$SCRIPT_DIR/VERSION" ]; then
        cat "$SCRIPT_DIR/VERSION"
    else
        echo "Unknown (VERSION file not found)"
    fi
    
    # Restart instructions
    echo ""
    echo -e "${YELLOW}To apply the changes, restart the NIS Bridge service:${NC}"
    echo "  sudo systemctl restart nis-bridge.service"
    echo ""
    echo -e "${BLUE}=======================================${NC}"
else
    echo ""
    echo -e "${RED}Update failed. See update_nis.log for details.${NC}"
    echo -e "${BLUE}=======================================${NC}"
    exit 1
fi
