#!/bin/bash
#
# NeuroLinux Docker Deployment Script
#
# This script helps set up and run the NeuroLinux distributed ecosystem using Docker.
#

set -e

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Print header
echo -e "${BLUE}=======================================${NC}"
echo -e "${BLUE}    NeuroLinux Docker Deployment      ${NC}"
echo -e "${BLUE}=======================================${NC}"
echo

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo -e "${RED}Error: Docker is not installed${NC}"
    echo "Please install Docker and try again."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo -e "${RED}Error: Docker Compose is not installed${NC}"
    echo "Please install Docker Compose and try again."
    exit 1
fi

# Check if .env file exists, create from template if not
if [ ! -f .env ]; then
    echo -e "${YELLOW}No .env file found. Creating from template...${NC}"
    cp .env-docker-example .env
    echo -e "${GREEN}Created .env file. Please edit it with your settings.${NC}"
    echo
fi

# Function to show help
show_help() {
    echo "Usage: $0 [COMMAND]"
    echo
    echo "Commands:"
    echo "  start       Start all NeuroLinux services"
    echo "  stop        Stop all NeuroLinux services"
    echo "  restart     Restart all NeuroLinux services"
    echo "  status      Show status of all NeuroLinux services"
    echo "  logs        Show logs from all services"
    echo "  build       Build all Docker images"
    echo "  clean       Remove all containers and volumes"
    echo "  help        Show this help message"
    echo
}

# Process command line arguments
case "$1" in
    start)
        echo -e "${YELLOW}Starting NeuroLinux services...${NC}"
        docker-compose up -d
        echo -e "${GREEN}NeuroLinux services started.${NC}"
        echo
        echo -e "${BLUE}Access points:${NC}"
        echo "  NeuroHub Dashboard: http://localhost"
        echo "  NeuroStore Registry: http://localhost:81"
        echo "  NeuroHub API: http://localhost:8000"
        echo "  NeuroStore API: http://localhost:8002"
        echo "  NeuroGrid API: http://localhost:8001"
        echo "  Grafana: http://localhost:3000"
        echo "  Prometheus: http://localhost:9090"
        ;;
    stop)
        echo -e "${YELLOW}Stopping NeuroLinux services...${NC}"
        docker-compose down
        echo -e "${GREEN}NeuroLinux services stopped.${NC}"
        ;;
    restart)
        echo -e "${YELLOW}Restarting NeuroLinux services...${NC}"
        docker-compose down
        docker-compose up -d
        echo -e "${GREEN}NeuroLinux services restarted.${NC}"
        ;;
    status)
        echo -e "${YELLOW}NeuroLinux services status:${NC}"
        docker-compose ps
        ;;
    logs)
        echo -e "${YELLOW}Showing logs from NeuroLinux services:${NC}"
        docker-compose logs -f
        ;;
    build)
        echo -e "${YELLOW}Building NeuroLinux Docker images...${NC}"
        docker-compose build
        echo -e "${GREEN}NeuroLinux Docker images built.${NC}"
        ;;
    clean)
        echo -e "${YELLOW}Removing all NeuroLinux containers and volumes...${NC}"
        docker-compose down -v
        echo -e "${GREEN}NeuroLinux containers and volumes removed.${NC}"
        ;;
    help|*)
        show_help
        ;;
esac
