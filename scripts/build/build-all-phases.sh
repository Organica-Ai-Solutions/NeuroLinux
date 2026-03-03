#!/bin/bash

# This script builds and runs all phases of NeuroLinux in Docker

set -e

# --- Colors for better output ---
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== NeuroLinux All Phases Build ===${NC}"
echo "This script will build Docker images for all phases of NeuroLinux."
echo -e "${BLUE}=======================================${NC}"
echo ""

# --- Check Docker and Docker Compose ---
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker not found. Please install Docker Desktop: https://www.docker.com/products/docker-desktop${NC}"
    exit 1
fi

# Check if we should use 'docker compose' or 'docker-compose'
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

echo -e "${GREEN}✓ Docker found${NC}"
echo ""

# --- Create necessary directories ---
mkdir -p phase4-distributed/neurogrid/config

# --- Build Docker Images for Each Phase ---
echo -e "${BLUE}Building Docker images for all phases...${NC}"

echo -e "${YELLOW}Building Phase 0: Foundation (NIS Protocol)...${NC}"
docker build -t neurolinux/phase0-nis-protocol:latest phase0-foundation

echo -e "${YELLOW}Building Phase 1: Runtime (Yocto)...${NC}"
docker build -t neurolinux/phase1-runtime:latest phase1-runtime

echo -e "${YELLOW}Building Phase 2: NeuroKernel...${NC}"
docker build -t neurolinux/phase2-neurokernel:latest phase2-neurokernel

echo -e "${YELLOW}Building Phase 3: System Services...${NC}"
docker build -t neurolinux/phase3-system:latest phase3-system

echo -e "${YELLOW}Building Phase 4: Distributed Components...${NC}"
echo -e "${YELLOW}  - Building neurogrid...${NC}"
docker build -t neurolinux/neurogrid:latest phase4-distributed/neurogrid

echo -e "${YELLOW}  - Building neurohub-backend...${NC}"
docker build -t neurolinux/neurohub-backend:latest phase4-distributed/neurohub/backend

echo -e "${YELLOW}  - Building neurohub-frontend...${NC}"
docker build -t neurolinux/neurohub-frontend:latest phase4-distributed/neurohub/frontend

echo -e "${YELLOW}  - Building neurostore-api...${NC}"
docker build -t neurolinux/neurostore-api:latest phase4-distributed/neurostore/api

echo -e "${YELLOW}  - Building neurostore-frontend...${NC}"
docker build -t neurolinux/neurostore-frontend:latest phase4-distributed/neurostore/frontend

echo -e "${YELLOW}  - Building nis-bridge...${NC}"
docker build -t neurolinux/nis-bridge:latest phase4-distributed/nis-integration

echo -e "${GREEN}✓ All Docker images built successfully.${NC}"
echo ""

# --- Start Docker Containers ---
echo -e "${BLUE}Starting all NeuroLinux phases...${NC}"
$DOCKER_COMPOSE -f all-phases-docker-compose.yml up -d
echo -e "${GREEN}✓ All NeuroLinux phases started in detached mode.${NC}"
echo ""

# --- Check Running Containers ---
echo -e "${BLUE}Running Docker containers:${NC}"
$DOCKER_COMPOSE -f all-phases-docker-compose.yml ps
echo ""

# --- Access Information ---
echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}NeuroLinux All Phases Environment is Ready!${NC}"
echo -e "${BLUE}=======================================${NC}"
echo ""
echo -e "${YELLOW}Phase 0: NIS Protocol - http://localhost:8080${NC}"
echo -e "${YELLOW}Phase 1: Yocto Runtime - Access via: docker exec -it neurolinux-phase1 /bin/bash${NC}"
echo -e "${YELLOW}Phase 2: NeuroKernel - Ports 5555-5556${NC}"
echo -e "${YELLOW}Phase 3: System Services - Running in background${NC}"
echo -e "${YELLOW}Phase 4: Distributed Components${NC}"
echo -e "${YELLOW}  - NeuroHub Dashboard: http://localhost:80${NC}"
echo -e "${YELLOW}  - NeuroStore Registry: http://localhost:81${NC}"
echo -e "${YELLOW}  - Grafana Monitoring: http://localhost:3000 (admin/admin)${NC}"
echo ""
echo -e "${YELLOW}To stop all components: $DOCKER_COMPOSE -f all-phases-docker-compose.yml down${NC}"
echo -e "${YELLOW}To view logs: $DOCKER_COMPOSE -f all-phases-docker-compose.yml logs -f${NC}"