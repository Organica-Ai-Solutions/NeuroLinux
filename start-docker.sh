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

# Check if we should use 'docker compose' or 'docker-compose'
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
else
    DOCKER_COMPOSE="docker-compose"
fi

echo -e "${GREEN}✓ Docker found${NC}"
echo ""

# --- Build Docker Images Individually ---
echo -e "${BLUE}Building Docker images individually...${NC}"

echo -e "${YELLOW}Building neurogrid...${NC}"
docker build -t neurolinux/neurogrid:latest phase4-distributed/neurogrid

echo -e "${YELLOW}Building neurohub-backend...${NC}"
docker build -t neurolinux/neurohub-backend:latest phase4-distributed/neurohub/backend

echo -e "${YELLOW}Building neurohub-frontend...${NC}"
docker build -t neurolinux/neurohub-frontend:latest phase4-distributed/neurohub/frontend

echo -e "${YELLOW}Building neurostore-api...${NC}"
docker build -t neurolinux/neurostore-api:latest phase4-distributed/neurostore/api

echo -e "${YELLOW}Building neurostore-frontend...${NC}"
docker build -t neurolinux/neurostore-frontend:latest phase4-distributed/neurostore/frontend

echo -e "${YELLOW}Building nis-bridge...${NC}"
docker build -t neurolinux/nis-bridge:latest phase4-distributed/nis-integration

echo -e "${GREEN}✓ All Docker images built successfully.${NC}"
echo ""

# --- Start Docker Containers ---
echo -e "${BLUE}Starting NeuroLinux distributed components...${NC}"
$DOCKER_COMPOSE up -d
echo -e "${GREEN}✓ NeuroLinux components started in detached mode.${NC}"
echo ""

# --- Check Running Containers ---
echo -e "${BLUE}Running Docker containers:${NC}"
$DOCKER_COMPOSE ps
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
echo -e "${YELLOW}To stop all components: $DOCKER_COMPOSE down${NC}"
echo -e "${YELLOW}To view logs: $DOCKER_COMPOSE logs -f${NC}"
