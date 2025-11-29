#!/bin/bash
# Run script for NeuroLinux distributed components

# Exit on error
set -e

# Set default values
ACTION=${1:-start}
SERVICES=${2:-all}

# Print usage
usage() {
  echo "Usage: $0 [action] [services]"
  echo "Actions:"
  echo "  start       Start the containers (default)"
  echo "  stop        Stop the containers"
  echo "  restart     Restart the containers"
  echo "  status      Show container status"
  echo "  logs        Show container logs"
  echo "  build       Build the containers"
  echo "  clean       Remove containers and volumes"
  echo "Services:"
  echo "  all         All services (default)"
  echo "  neurogrid   NeuroGrid distributed communication"
  echo "  neurohub    NeuroHub cloud controller"
  echo "  neurostore  NeuroStore package registry"
  echo "  nis-bridge  NIS Protocol integration bridge"
  echo "  infra       Infrastructure services (PostgreSQL, Redis)"
  echo "  monitoring  Monitoring services (Prometheus, Grafana)"
  echo "Example:"
  echo "  $0 start neurohub"
  echo "  $0 logs nis-bridge"
}

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
  echo "Error: Docker is not installed. Please install Docker and try again."
  exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
  echo "Error: Docker Compose is not installed. Please install Docker Compose and try again."
  exit 1
fi

# Function to start containers
start_containers() {
  local services=$1
  
  echo "Starting NeuroLinux containers: $services"
  if [ "$services" = "all" ]; then
    docker-compose up -d
  else
    docker-compose up -d $services
  fi
  
  echo "Containers started successfully!"
  echo "Access points:"
  echo "- NeuroHub Dashboard:  http://localhost:80"
  echo "- NeuroStore Registry: http://localhost:81"
  echo "- Grafana Monitoring:  http://localhost:3000 (admin/admin)"
}

# Function to stop containers
stop_containers() {
  local services=$1
  
  echo "Stopping NeuroLinux containers: $services"
  if [ "$services" = "all" ]; then
    docker-compose down
  else
    docker-compose stop $services
  fi
  
  echo "Containers stopped successfully!"
}

# Function to restart containers
restart_containers() {
  local services=$1
  
  echo "Restarting NeuroLinux containers: $services"
  if [ "$services" = "all" ]; then
    docker-compose restart
  else
    docker-compose restart $services
  fi
  
  echo "Containers restarted successfully!"
}

# Function to show container status
show_status() {
  echo "NeuroLinux container status:"
  docker-compose ps
}

# Function to show container logs
show_logs() {
  local services=$1
  
  if [ "$services" = "all" ]; then
    echo "Showing logs for all NeuroLinux containers:"
    docker-compose logs --tail=100
  else
    echo "Showing logs for NeuroLinux containers: $services"
    docker-compose logs --tail=100 $services
  fi
}

# Function to build containers
build_containers() {
  local services=$1
  
  echo "Building NeuroLinux containers: $services"
  if [ "$services" = "all" ]; then
    docker-compose build
  else
    docker-compose build $services
  fi
  
  echo "Containers built successfully!"
}

# Function to clean containers and volumes
clean_containers() {
  echo "Cleaning NeuroLinux containers and volumes..."
  
  # Stop and remove containers
  docker-compose down -v
  
  echo "Containers and volumes removed successfully!"
}

# Parse services argument
if [ "$SERVICES" = "neurogrid" ]; then
  SERVICES="neurogrid"
elif [ "$SERVICES" = "neurohub" ]; then
  SERVICES="neurohub-backend neurohub-frontend"
elif [ "$SERVICES" = "neurostore" ]; then
  SERVICES="neurostore-api neurostore-frontend"
elif [ "$SERVICES" = "nis-bridge" ]; then
  SERVICES="nis-bridge"
elif [ "$SERVICES" = "infra" ]; then
  SERVICES="postgres redis"
elif [ "$SERVICES" = "monitoring" ]; then
  SERVICES="prometheus grafana"
elif [ "$SERVICES" = "all" ]; then
  SERVICES="all"
else
  echo "Error: Unknown services: $SERVICES"
  usage
  exit 1
fi

# Execute the requested action
case $ACTION in
  start)
    start_containers $SERVICES
    ;;
  stop)
    stop_containers $SERVICES
    ;;
  restart)
    restart_containers $SERVICES
    ;;
  status)
    show_status
    ;;
  logs)
    show_logs $SERVICES
    ;;
  build)
    build_containers $SERVICES
    ;;
  clean)
    clean_containers
    ;;
  help)
    usage
    ;;
  *)
    echo "Error: Unknown action: $ACTION"
    usage
    exit 1
    ;;
esac
