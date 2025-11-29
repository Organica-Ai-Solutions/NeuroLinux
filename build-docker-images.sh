#!/bin/bash

# This script builds and runs all NeuroLinux Docker images defined in docker-compose.yml.

set -e

# --- Colors for better output ---
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== NeuroLinux Docker Build and Run ===${NC}"
echo "This script will build all Docker images and start the NeuroLinux distributed components."
echo -e "${BLUE}=======================================${NC}"
echo ""

# --- Check Docker and Docker Compose ---
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker not found. Please install Docker Desktop: https://www.docker.com/products/docker-desktop${NC}"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo -e "${YELLOW}Warning: docker-compose not found, trying 'docker compose'.${NC}"
    DOCKER_COMPOSE_CMD="docker compose"
else
    DOCKER_COMPOSE_CMD="docker-compose"
fi

echo -e "${GREEN}✓ Docker found${NC}"
echo ""

# --- Create necessary directories if they don't exist ---
echo -e "${BLUE}Creating necessary directories...${NC}"
mkdir -p phase4-distributed/neurogrid/config \
         phase4-distributed/neurohub/backend \
         phase4-distributed/neurohub/frontend \
         phase4-distributed/neurostore/api \
         phase4-distributed/neurostore/frontend \
         phase4-distributed/nis-integration/config \
         docker/postgres \
         docker/prometheus

echo -e "${GREEN}✓ Directories created${NC}"
echo ""

# --- Build Docker Images ---
echo -e "${BLUE}Building all NeuroLinux Docker images...${NC}"
$DOCKER_COMPOSE_CMD build
echo -e "${GREEN}✓ All Docker images built successfully.${NC}"
echo ""

# --- Start Docker Containers ---
echo -e "${BLUE}Starting NeuroLinux distributed components...${NC}"
$DOCKER_COMPOSE_CMD up -d
echo -e "${GREEN}✓ NeuroLinux components started in detached mode.${NC}"
echo ""

# --- Check Running Containers ---
echo -e "${BLUE}Running Docker containers:${NC}"
$DOCKER_COMPOSE_CMD ps
echo ""

# --- Access Information ---
echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}NeuroLinux Docker Environment is Ready!${NC}"
echo -e "${BLUE}=======================================${NC}"
echo ""
echo -e "${YELLOW}Access NeuroHub Dashboard: http://localhost:80${NC}"
echo -e "${YELLOW}Access NeuroStore Registry: http://localhost:81${NC}"
echo -e "${YELLOW}Access Grafana Monitoring: http://localhost:3000 (admin/admin)${NC}"
echo ""
echo -e "${YELLOW}To stop all components: $DOCKER_COMPOSE_CMD down${NC}"
echo -e "${YELLOW}To view logs: $DOCKER_COMPOSE_CMD logs -f${NC}"