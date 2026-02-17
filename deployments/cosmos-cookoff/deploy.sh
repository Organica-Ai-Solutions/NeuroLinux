#!/bin/bash
# Cosmos Cookoff Deployment Script
# Deploys NeuroLinux + Cosmos Reason 2 to edge device
#
# Usage:
#   ./deploy.sh              # Deploy locally
#   ./deploy.sh jetson       # Deploy to Jetson
#   ./deploy.sh pi           # Deploy to Raspberry Pi

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

echo "🚀 Cosmos Cookoff Deployment"
echo "=============================="
echo ""

# Detect platform
detect_platform() {
    if command -v nvidia-smi &> /dev/null; then
        if nvidia-smi | grep -q "Jetson"; then
            echo "jetson"
        else
            echo "nvidia"
        fi
    elif [[ -f /proc/device-tree/model ]] && grep -q "Raspberry Pi" /proc/device-tree/model; then
        echo "pi"
    else
        echo "generic"
    fi
}

PLATFORM=${1:-$(detect_platform)}
echo "📍 Platform: $PLATFORM"
echo ""

# Platform-specific configuration
case $PLATFORM in
    jetson)
        echo "🟢 NVIDIA Jetson detected"
        export COSMOS_QUANTIZATION="4bit"
        export PRELOAD_COSMOS="true"
        ;;
    nvidia)
        echo "🟢 NVIDIA GPU detected"
        export COSMOS_QUANTIZATION="4bit"
        export PRELOAD_COSMOS="true"
        ;;
    pi)
        echo "🟡 Raspberry Pi detected (simulation mode)"
        export COSMOS_QUANTIZATION="none"
        export PRELOAD_COSMOS="false"
        ;;
    *)
        echo "⚪ Generic platform (simulation mode)"
        export COSMOS_QUANTIZATION="none"
        export PRELOAD_COSMOS="false"
        ;;
esac

echo ""
echo "📦 Building containers..."
cd "$SCRIPT_DIR"

# Build Cosmos agent
docker build -f Dockerfile.cosmos -t neurolinux-cosmos "$PROJECT_ROOT"

echo ""
echo "🚀 Starting services..."
docker-compose up -d cosmos-agent

echo ""
echo "⏳ Waiting for services to start..."
sleep 5

# Health check
echo ""
echo "🔍 Health check..."
if curl -s http://localhost:8009/health | grep -q "healthy"; then
    echo "✅ Cosmos Agent is healthy!"
else
    echo "⚠️ Cosmos Agent may still be starting..."
fi

echo ""
echo "=============================="
echo "🎉 Deployment complete!"
echo ""
echo "Endpoints:"
echo "  - Cosmos Agent: http://localhost:8009"
echo "  - Health:       http://localhost:8009/health"
echo "  - Status:       http://localhost:8009/status"
echo "  - WebSocket:    ws://localhost:8009/ws/stream"
echo ""
echo "Test with:"
echo "  curl -X POST http://localhost:8009/reason \\"
echo "    -H 'Content-Type: application/json' \\"
echo "    -d '{\"query\": \"Pick up the red cube\"}'"
echo ""
