#!/bin/bash

###############################################################################
# NeuroLinux Project Setup Script
# Sets up the complete development environment for NeuroLinux
###############################################################################

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Banner
echo -e "${CYAN}"
cat << "BANNER"
    _   __                      __    _                 
   / | / /__  __  ___________  / /   (_)___  __  ___  __
  /  |/ / _ \/ / / / ___/ __ \/ /   / / __ \/ / / / |/_/
 / /|  /  __/ /_/ / /  / /_/ / /___/ / / / / /_/ />  <  
/_/ |_/\___/\__,_/_/   \____/_____/_/_/ /_/\__,_/_/|_|  
                                                         
BANNER
echo -e "${NC}"

echo -e "${BLUE}======================================"
echo "NeuroLinux Project Setup"
echo "Version 0.1.0-alpha"
echo "======================================${NC}"
echo ""

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$PROJECT_ROOT"

echo "Project root: $PROJECT_ROOT"
echo ""

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

# Check OS
if [[ "$OSTYPE" == "darwin"* ]]; then
    echo -e "${YELLOW}⚠  Running on macOS${NC}"
    echo "   Some features (Yocto builds) require Linux"
    echo "   Consider using Docker or a Linux VM"
    IS_MACOS=true
else
    echo -e "${GREEN}✓ Running on Linux${NC}"
    IS_MACOS=false
fi

# Check for Git
if command -v git &> /dev/null; then
    echo -e "${GREEN}✓ Git installed${NC}"
else
    echo -e "${RED}✗ Git not found${NC}"
    exit 1
fi

# Check for Python
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
    echo -e "${GREEN}✓ Python installed ($PYTHON_VERSION)${NC}"
else
    echo -e "${RED}✗ Python 3 not found${NC}"
    exit 1
fi

# Check for Rust
if command -v cargo &> /dev/null; then
    RUST_VERSION=$(cargo --version | cut -d' ' -f2)
    echo -e "${GREEN}✓ Rust installed ($RUST_VERSION)${NC}"
else
    echo -e "${YELLOW}⚠  Rust not found${NC}"
    echo "   Install: curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh"
fi

# Check for Go
if command -v go &> /dev/null; then
    GO_VERSION=$(go version | cut -d' ' -f3)
    echo -e "${GREEN}✓ Go installed ($GO_VERSION)${NC}"
else
    echo -e "${YELLOW}⚠  Go not found${NC}"
    echo "   Install: https://go.dev/dl/"
fi

# Check for Docker
if command -v docker &> /dev/null; then
    echo -e "${GREEN}✓ Docker installed${NC}"
else
    echo -e "${YELLOW}⚠  Docker not found (optional)${NC}"
fi

echo ""

# Initialize Git repository
if [ ! -d ".git" ]; then
    echo -e "${YELLOW}Initializing Git repository...${NC}"
    git init
    git add .
    git commit -m "Initial NeuroLinux project structure" -q
    echo -e "${GREEN}✓ Git repository initialized${NC}"
else
    echo -e "${GREEN}✓ Git repository already initialized${NC}"
fi

# Set up Python virtual environment
echo ""
echo -e "${YELLOW}Setting up Python virtual environment...${NC}"
if [ ! -d "venv" ]; then
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip -q
    echo -e "${GREEN}✓ Python virtual environment created${NC}"
else
    echo -e "${GREEN}✓ Python virtual environment exists${NC}"
    source venv/bin/activate
fi

# Install Python dependencies (if requirements.txt exists)
if [ -f "requirements.txt" ]; then
    echo "Installing Python dependencies..."
    pip install -r requirements.txt -q
    echo -e "${GREEN}✓ Python dependencies installed${NC}"
fi

# Phase 0 setup
echo ""
echo -e "${MAGENTA}Setting up Phase 0: Foundation...${NC}"
cd phase0-foundation
if [ -x "setup_nis_integration.sh" ]; then
    echo "Running NIS integration setup..."
    ./setup_nis_integration.sh
else
    echo -e "${YELLOW}⚠  Phase 0 setup script not executable${NC}"
    chmod +x setup_nis_integration.sh
    ./setup_nis_integration.sh
fi
cd "$PROJECT_ROOT"

# Create configuration directories
echo ""
echo -e "${YELLOW}Creating configuration directories...${NC}"
mkdir -p ~/.config/neurolinux
mkdir -p ~/.local/share/neurolinux
mkdir -p ~/.cache/neurolinux

# Create default config
cat > ~/.config/neurolinux/config.toml << 'CONFIG'
# NeuroLinux Configuration

[project]
name = "NeuroLinux"
version = "0.1.0-alpha"

[development]
nis_protocol_path = "~/Desktop/NIS_Protocol"
build_cache = "~/.cache/neurolinux"

[runtime]
log_level = "info"
max_agents = 100

[build]
parallel_jobs = 4
cache_enabled = true
CONFIG

echo -e "${GREEN}✓ Configuration files created${NC}"

# Summary
echo ""
echo -e "${CYAN}======================================"
echo "Setup Complete!"
echo "======================================${NC}"
echo ""
echo "Project structure:"
echo "  📁 phase0-foundation    - NIS Protocol integration"
echo "  📁 phase1-runtime       - Custom Linux image (Yocto)"
echo "  📁 phase2-neurokernel   - Agent kernel (Rust)"
echo "  📁 phase3-system        - Full OS integration"
echo "  📁 phase4-distributed   - Distributed ecosystem"
echo "  📁 docs                 - Documentation"
echo "  📁 tools                - Development tools"
echo "  📁 tests                - Test suites"
echo ""
echo "Next steps:"
echo "  1. Review README.md for project overview"
echo "  2. Read docs/architecture.md for system design"
echo "  3. Check docs/development.md for development workflow"
echo "  4. Start with Phase 0: cd phase0-foundation"
echo ""
echo "Quick commands:"
echo "  ${GREEN}source venv/bin/activate${NC}  # Activate Python environment"
echo "  ${GREEN}cd phase0-foundation${NC}       # Start Phase 0"
echo "  ${GREEN}./analyze_codebase.sh${NC}     # Analyze NIS Protocol"
echo ""
echo -e "${BLUE}Happy coding! 🚀${NC}"
echo ""

# Ask if user wants to run Phase 0 analysis
echo -e "${YELLOW}Would you like to run Phase 0 NIS Protocol analysis now? (y/N)${NC}"
read -r response
if [[ "$response" =~ ^[Yy]$ ]]; then
    echo ""
    echo -e "${MAGENTA}Running NIS Protocol analysis...${NC}"
    cd phase0-foundation
    if [ -x "analyze_codebase.sh" ]; then
        ./analyze_codebase.sh
    fi
    cd "$PROJECT_ROOT"
fi

echo ""
echo -e "${GREEN}All done!${NC}"
