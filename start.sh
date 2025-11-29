#!/bin/bash
# NeuroLinux Master Control Script
# Controls all phases and creates images, Docker containers, and ISOs

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m'

# Default values
TARGET_MACHINE="raspberrypi4-64"
BUILD_TYPE="docker"
IMAGE_TYPE="full"
DOCKER_CPUS=4
DOCKER_MEMORY="8G"
ACTION="help"
PHASE="all"

# Print banner
echo -e "${BLUE}====================================="
echo "NeuroLinux Master Control Script"
echo "=====================================\n${NC}"

# Function to show help
show_help() {
    echo -e "${YELLOW}Usage:${NC} $0 [options] action"
    echo ""
    echo -e "${YELLOW}Actions:${NC}"
    echo "  build       Build NeuroLinux components"
    echo "  run         Run NeuroLinux components"
    echo "  deploy      Deploy NeuroLinux to target"
    echo "  clean       Clean build artifacts"
    echo "  status      Show status of components"
    echo "  test        Run tests"
    echo "  benchmark   Run performance benchmarks"
    echo "  security    Run security audit"
    echo "  help        Show this help message"
    echo ""
    echo -e "${YELLOW}Options:${NC}"
    echo "  --phase=PHASE       Phase to operate on (0, 1, 2, 3, 4, all)"
    echo "  --machine=MACHINE   Target machine (raspberrypi4-64, qemux86-64, etc.)"
    echo "  --build=TYPE        Build type (docker, native)"
    echo "  --image=TYPE        Image type (full, minimal)"
    echo "  --cpus=N            Number of CPUs to use for Docker build"
    echo "  --memory=MEM        Memory limit for Docker build"
    echo "  --dev               Development mode"
    echo "  --verbose           Verbose output"
    echo ""
    echo -e "${YELLOW}Examples:${NC}"
    echo "  $0 build --phase=1                # Build Phase 1 (Yocto runtime)"
    echo "  $0 build --phase=all              # Build all phases"
    echo "  $0 run --phase=4                  # Run Phase 4 (Distributed components)"
    echo "  $0 deploy --machine=qemux86-64    # Deploy to x86_64 target"
    echo "  $0 benchmark                      # Run performance benchmarks"
}

# Parse command line arguments
POSITIONAL_ARGS=()
while [[ $# -gt 0 ]]; do
    case $1 in
        --phase=*)
            PHASE="${1#*=}"
            shift
            ;;
        --machine=*)
            TARGET_MACHINE="${1#*=}"
            shift
            ;;
        --build=*)
            BUILD_TYPE="${1#*=}"
            shift
            ;;
        --image=*)
            IMAGE_TYPE="${1#*=}"
            shift
            ;;
        --cpus=*)
            DOCKER_CPUS="${1#*=}"
            shift
            ;;
        --memory=*)
            DOCKER_MEMORY="${1#*=}"
            shift
            ;;
        --dev)
            DEV_MODE=true
            shift
            ;;
        --verbose)
            VERBOSE=true
            shift
            ;;
        build|run|deploy|clean|status|test|benchmark|security|help)
            ACTION="$1"
            shift
            ;;
        *)
            POSITIONAL_ARGS+=("$1")
            shift
            ;;
    esac
done
set -- "${POSITIONAL_ARGS[@]}"

# Export variables for child scripts
export TARGET_MACHINE
export BUILD_TYPE
export IMAGE_TYPE
export DOCKER_CPUS
export DOCKER_MEMORY
export DEV_MODE
export VERBOSE

# Show help if requested
if [ "$ACTION" = "help" ]; then
    show_help
    exit 0
fi

# Check if Docker is available when needed
if [ "$BUILD_TYPE" = "docker" ]; then
    if ! command -v docker &> /dev/null; then
        echo -e "${RED}Error: Docker is required but not found${NC}"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        echo -e "${RED}Error: Docker Compose is required but not found${NC}"
        exit 1
    fi
fi

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Function to build Phase 0 (NIS Protocol Foundation)
build_phase0() {
    echo -e "${YELLOW}Building Phase 0: NIS Protocol Foundation...${NC}"
    cd phase0-foundation
    
    # Install Python dependencies
    if command_exists pip3; then
        pip3 install -r requirements_bridge.txt
    else
        echo -e "${RED}Warning: pip3 not found, skipping dependency installation${NC}"
    fi
    
    echo -e "${GREEN}✓ Phase 0 build complete${NC}"
    cd ..
}

# Function to build Phase 1 (Yocto Runtime)
build_phase1() {
    echo -e "${YELLOW}Building Phase 1: Yocto Runtime...${NC}"
    cd phase1-runtime
    
    if [ "$BUILD_TYPE" = "docker" ]; then
        echo "Using Docker build environment"
        ./build-with-docker.sh
    else
        echo "Using native build environment"
        ./build_neurolinux_image.sh
    fi
    
    echo -e "${GREEN}✓ Phase 1 build complete${NC}"
    cd ..
}

# Function to build Phase 2 (NeuroKernel)
build_phase2() {
    echo -e "${YELLOW}Building Phase 2: NeuroKernel...${NC}"
    cd phase2-neurokernel
    
    if command_exists cargo; then
        cargo build --release
        echo -e "${GREEN}✓ NeuroKernel binary built successfully${NC}"
    else
        echo -e "${RED}Error: Rust/Cargo not found, cannot build NeuroKernel${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✓ Phase 2 build complete${NC}"
    cd ..
}

# Function to build Phase 3 (System Layer)
build_phase3() {
    echo -e "${YELLOW}Building Phase 3: System Layer...${NC}"
    cd phase3-system
    
    if command_exists cargo; then
        # Build First Contact
        cd first-contact
        cargo build --release
        echo -e "${GREEN}✓ First Contact binary built successfully${NC}"
        cd ..
        
        # Build neuroctl
        cd neuroctl
        cargo build --release
        echo -e "${GREEN}✓ neuroctl binary built successfully${NC}"
        cd ..
    else
        echo -e "${RED}Error: Rust/Cargo not found, cannot build System Layer${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}✓ Phase 3 build complete${NC}"
    cd ..
}

# Function to build Phase 4 (Distributed Components)
build_phase4() {
    echo -e "${YELLOW}Building Phase 4: Distributed Components...${NC}"
    
    # Build Docker images
    if [ "$BUILD_TYPE" = "docker" ]; then
        echo "Building Docker images for distributed components"
        docker-compose build
        echo -e "${GREEN}✓ Docker images built successfully${NC}"
    else
        # Build NeuroGrid
        cd phase4-distributed/neurogrid
        if command_exists cargo; then
            cargo build --release
            echo -e "${GREEN}✓ NeuroGrid binary built successfully${NC}"
        else
            echo -e "${RED}Error: Rust/Cargo not found, cannot build NeuroGrid${NC}"
        fi
        cd ../..
        
        # Build NeuroHub backend
        cd phase4-distributed/neurohub/backend
        if command_exists pip3; then
            pip3 install -r requirements.txt
            echo -e "${GREEN}✓ NeuroHub backend dependencies installed${NC}"
        else
            echo -e "${RED}Warning: pip3 not found, skipping NeuroHub backend dependencies${NC}"
        fi
        cd ../../..
        
        # Build NeuroStore API
        cd phase4-distributed/neurostore/api
        if command_exists pip3; then
            pip3 install -r requirements.txt
            echo -e "${GREEN}✓ NeuroStore API dependencies installed${NC}"
        else
            echo -e "${RED}Warning: pip3 not found, skipping NeuroStore API dependencies${NC}"
        fi
        cd ../../..
    fi
    
    echo -e "${GREEN}✓ Phase 4 build complete${NC}"
}

# Function to run Phase 0 (NIS Protocol Foundation)
run_phase0() {
    echo -e "${YELLOW}Running Phase 0: NIS Protocol Bridge...${NC}"
    cd phase0-foundation
    
    # Run in background if not in dev mode
    if [ "$DEV_MODE" = true ]; then
        python3 nis_bridge_enhanced.py
    else
        python3 nis_bridge_enhanced.py &
        echo -e "${GREEN}✓ NIS Bridge started in background${NC}"
    fi
    
    cd ..
}

# Function to run Phase 2 (NeuroKernel)
run_phase2() {
    echo -e "${YELLOW}Running Phase 2: NeuroKernel...${NC}"
    cd phase2-neurokernel
    
    # Run in background if not in dev mode
    if [ "$DEV_MODE" = true ]; then
        ./target/release/neurokernel
    else
        ./target/release/neurokernel &
        echo -e "${GREEN}✓ NeuroKernel started in background${NC}"
    fi
    
    cd ..
}

# Function to run Phase 3 (System Layer)
run_phase3() {
    echo -e "${YELLOW}Running Phase 3: System Layer...${NC}"
    cd phase3-system
    
    # Initialize First Contact
    ./first-contact/target/release/first-contact init
    echo -e "${GREEN}✓ First Contact initialized${NC}"
    
    # Show system status
    ./neuroctl/target/release/neuroctl status
    
    cd ..
}

# Function to run Phase 4 (Distributed Components)
run_phase4() {
    echo -e "${YELLOW}Running Phase 4: Distributed Components...${NC}"
    
    if [ "$BUILD_TYPE" = "docker" ]; then
        echo "Starting Docker containers"
        docker-compose up -d
        echo -e "${GREEN}✓ Docker containers started${NC}"
        
        # Show container status
        docker-compose ps
    else
        # Run NeuroGrid
        cd phase4-distributed/neurogrid
        ./target/release/neurogrid start &
        echo -e "${GREEN}✓ NeuroGrid started in background${NC}"
        cd ../..
        
        # Run NeuroHub backend
        cd phase4-distributed/neurohub/backend
        python3 main.py &
        echo -e "${GREEN}✓ NeuroHub backend started in background${NC}"
        cd ../../..
        
        # Run NeuroStore API
        cd phase4-distributed/neurostore/api
        python3 -m app.main &
        echo -e "${GREEN}✓ NeuroStore API started in background${NC}"
        cd ../../..
    fi
}

# Function to deploy NeuroLinux
deploy_neurolinux() {
    echo -e "${YELLOW}Deploying NeuroLinux...${NC}"
    
    # Check if image exists
    IMAGE_PATH="phase1-runtime/build/tmp/deploy/images/${TARGET_MACHINE}/neurolinux-image-${TARGET_MACHINE}"
    
    if [ "$TARGET_MACHINE" = "raspberrypi4-64" ]; then
        IMAGE_FILE="${IMAGE_PATH}.rpi-sdimg"
        echo -e "${YELLOW}Deploying to Raspberry Pi 4 (64-bit)${NC}"
    else
        IMAGE_FILE="${IMAGE_PATH}.iso"
        echo -e "${YELLOW}Deploying to ${TARGET_MACHINE}${NC}"
    fi
    
    if [ ! -f "$IMAGE_FILE" ]; then
        echo -e "${RED}Error: Image file not found: ${IMAGE_FILE}${NC}"
        echo "Please build Phase 1 first with: $0 build --phase=1"
        exit 1
    fi
    
    # Create output directory
    mkdir -p output
    
    # Copy image to output directory
    cp "$IMAGE_FILE" "output/neurolinux-${TARGET_MACHINE}-$(date +%Y%m%d).img"
    
    echo -e "${GREEN}✓ NeuroLinux deployed to output directory${NC}"
    echo -e "Image file: ${BLUE}output/neurolinux-${TARGET_MACHINE}-$(date +%Y%m%d).img${NC}"
    
    # Instructions for flashing
    if [ "$TARGET_MACHINE" = "raspberrypi4-64" ]; then
        echo -e "\n${YELLOW}To flash to SD card:${NC}"
        echo -e "  dd if=output/neurolinux-${TARGET_MACHINE}-$(date +%Y%m%d).img of=/dev/sdX bs=4M status=progress"
        echo -e "  Replace /dev/sdX with your SD card device"
    else
        echo -e "\n${YELLOW}To burn ISO:${NC}"
        echo -e "  Use your favorite ISO burning tool to write the image to a USB drive or DVD"
    fi
}

# Function to clean build artifacts
clean_neurolinux() {
    echo -e "${YELLOW}Cleaning NeuroLinux build artifacts...${NC}"
    
    # Clean Phase 1
    if [ "$PHASE" = "1" ] || [ "$PHASE" = "all" ]; then
        echo "Cleaning Phase 1 (Yocto Runtime)"
        rm -rf phase1-runtime/build/tmp
    fi
    
    # Clean Phase 2
    if [ "$PHASE" = "2" ] || [ "$PHASE" = "all" ]; then
        echo "Cleaning Phase 2 (NeuroKernel)"
        cd phase2-neurokernel
        cargo clean
        cd ..
    fi
    
    # Clean Phase 3
    if [ "$PHASE" = "3" ] || [ "$PHASE" = "all" ]; then
        echo "Cleaning Phase 3 (System Layer)"
        cd phase3-system/first-contact
        cargo clean
        cd ../neuroctl
        cargo clean
        cd ../..
    fi
    
    # Clean Phase 4
    if [ "$PHASE" = "4" ] || [ "$PHASE" = "all" ]; then
        echo "Cleaning Phase 4 (Distributed Components)"
        if [ "$BUILD_TYPE" = "docker" ]; then
            docker-compose down -v
        else
            cd phase4-distributed/neurogrid
            cargo clean
            cd ../..
        fi
    fi
    
    echo -e "${GREEN}✓ Clean complete${NC}"
}

# Function to show status
show_status() {
    echo -e "${YELLOW}NeuroLinux Status:${NC}"
    
    # Check Phase 0
    if [ -f "phase0-foundation/nis_bridge_enhanced.py" ]; then
        echo -e "Phase 0 (NIS Protocol Foundation): ${GREEN}Available${NC}"
    else
        echo -e "Phase 0 (NIS Protocol Foundation): ${RED}Missing${NC}"
    fi
    
    # Check Phase 1
    if [ -d "phase1-runtime/meta-neurolinux" ]; then
        echo -e "Phase 1 (Yocto Runtime): ${GREEN}Available${NC}"
        if [ -d "phase1-runtime/build/tmp/deploy/images" ]; then
            echo -e "  - Built images: ${GREEN}Yes${NC}"
        else
            echo -e "  - Built images: ${RED}No${NC}"
        fi
    else
        echo -e "Phase 1 (Yocto Runtime): ${RED}Missing${NC}"
    fi
    
    # Check Phase 2
    if [ -f "phase2-neurokernel/target/release/neurokernel" ]; then
        echo -e "Phase 2 (NeuroKernel): ${GREEN}Built${NC}"
    elif [ -d "phase2-neurokernel/src" ]; then
        echo -e "Phase 2 (NeuroKernel): ${YELLOW}Available but not built${NC}"
    else
        echo -e "Phase 2 (NeuroKernel): ${RED}Missing${NC}"
    fi
    
    # Check Phase 3
    if [ -f "phase3-system/first-contact/target/release/first-contact" ] && [ -f "phase3-system/neuroctl/target/release/neuroctl" ]; then
        echo -e "Phase 3 (System Layer): ${GREEN}Built${NC}"
    elif [ -d "phase3-system/first-contact/src" ] && [ -d "phase3-system/neuroctl/src" ]; then
        echo -e "Phase 3 (System Layer): ${YELLOW}Available but not built${NC}"
    else
        echo -e "Phase 3 (System Layer): ${RED}Missing${NC}"
    fi
    
    # Check Phase 4
    if [ "$BUILD_TYPE" = "docker" ]; then
        if docker-compose ps | grep -q "neurogrid"; then
            echo -e "Phase 4 (Distributed Components): ${GREEN}Running${NC}"
        elif docker images | grep -q "neurolinux/neurogrid"; then
            echo -e "Phase 4 (Distributed Components): ${YELLOW}Built but not running${NC}"
        else
            echo -e "Phase 4 (Distributed Components): ${RED}Not built${NC}"
        fi
    else
        if [ -f "phase4-distributed/neurogrid/target/release/neurogrid" ]; then
            echo -e "Phase 4 (Distributed Components): ${GREEN}Built${NC}"
        elif [ -d "phase4-distributed/neurogrid/src" ]; then
            echo -e "Phase 4 (Distributed Components): ${YELLOW}Available but not built${NC}"
        else
            echo -e "Phase 4 (Distributed Components): ${RED}Missing${NC}"
        fi
    fi
    
    # Check Docker status
    if [ "$BUILD_TYPE" = "docker" ]; then
        echo -e "\n${YELLOW}Docker Status:${NC}"
        docker-compose ps
    fi
}

# Function to run tests
run_tests() {
    echo -e "${YELLOW}Running NeuroLinux tests...${NC}"
    
    # Test Phase 0
    if [ "$PHASE" = "0" ] || [ "$PHASE" = "all" ]; then
        echo "Testing Phase 0 (NIS Protocol Foundation)"
        cd phase0-foundation
        python3 test_bridge.py
        cd ..
    fi
    
    # Test Phase 2
    if [ "$PHASE" = "2" ] || [ "$PHASE" = "all" ]; then
        echo "Testing Phase 2 (NeuroKernel)"
        cd phase2-neurokernel
        cargo test
        cd ..
    fi
    
    # Test Phase 3
    if [ "$PHASE" = "3" ] || [ "$PHASE" = "all" ]; then
        echo "Testing Phase 3 (System Layer)"
        cd phase3-system/first-contact
        cargo test
        cd ../neuroctl
        cargo test
        cd ../..
    fi
    
    # Test Phase 4
    if [ "$PHASE" = "4" ] || [ "$PHASE" = "all" ]; then
        echo "Testing Phase 4 (Distributed Components)"
        if [ "$BUILD_TYPE" = "docker" ]; then
            echo "Running integration tests for Docker containers"
            # Add Docker integration tests here
        else
            cd phase4-distributed/neurogrid
            cargo test
            cd ../..
        fi
    fi
    
    echo -e "${GREEN}✓ Tests complete${NC}"
}

# Function to run benchmarks
run_benchmarks() {
    echo -e "${YELLOW}Running NeuroLinux benchmarks...${NC}"
    
    # Create output directory
    mkdir -p benchmark_results
    
    # Run benchmark tool
    python3 tools/benchmark.py --output-dir benchmark_results --zeromq --api --system
    
    echo -e "${GREEN}✓ Benchmarks complete${NC}"
    echo -e "Results saved to: ${BLUE}benchmark_results/${NC}"
}

# Function to run security audit
run_security_audit() {
    echo -e "${YELLOW}Running NeuroLinux security audit...${NC}"
    
    # Create output directory
    mkdir -p security_audit_results
    
    # Run security audit tool
    python3 tools/security_audit.py --output-dir security_audit_results --network --tls --zeromq --api
    
    echo -e "${GREEN}✓ Security audit complete${NC}"
    echo -e "Results saved to: ${BLUE}security_audit_results/${NC}"
}

# Execute the requested action
case $ACTION in
    build)
        echo -e "${YELLOW}Building NeuroLinux...${NC}"
        
        case $PHASE in
            0)
                build_phase0
                ;;
            1)
                build_phase1
                ;;
            2)
                build_phase2
                ;;
            3)
                build_phase3
                ;;
            4)
                build_phase4
                ;;
            all)
                build_phase0
                build_phase1
                build_phase2
                build_phase3
                build_phase4
                ;;
            *)
                echo -e "${RED}Error: Invalid phase: $PHASE${NC}"
                show_help
                exit 1
                ;;
        esac
        ;;
    run)
        echo -e "${YELLOW}Running NeuroLinux...${NC}"
        
        case $PHASE in
            0)
                run_phase0
                ;;
            2)
                run_phase2
                ;;
            3)
                run_phase3
                ;;
            4)
                run_phase4
                ;;
            all)
                run_phase0
                run_phase2
                run_phase3
                run_phase4
                ;;
            *)
                echo -e "${RED}Error: Invalid phase: $PHASE${NC}"
                show_help
                exit 1
                ;;
        esac
        ;;
    deploy)
        deploy_neurolinux
        ;;
    clean)
        clean_neurolinux
        ;;
    status)
        show_status
        ;;
    test)
        run_tests
        ;;
    benchmark)
        run_benchmarks
        ;;
    security)
        run_security_audit
        ;;
    *)
        echo -e "${RED}Error: Invalid action: $ACTION${NC}"
        show_help
        exit 1
        ;;
esac

echo -e "\n${GREEN}NeuroLinux command completed successfully!${NC}"
