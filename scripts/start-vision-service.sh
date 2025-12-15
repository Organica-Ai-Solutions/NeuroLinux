#!/bin/bash
# Start NeuroLinux Vision Service
# This script starts the vision service for camera streaming and YOLO detection

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NEUROLINUX_DIR="$(dirname "$SCRIPT_DIR")"
VISION_SERVICE="$NEUROLINUX_DIR/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux/vision_service.py"

echo "🎥 Starting NeuroLinux Vision Service..."
echo "   Port: 8004"
echo "   Features: Camera streaming, YOLO detection, WALDO tracking"
echo ""

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found. Please install Python 3.8+"
    exit 1
fi

# Check if vision service exists
if [ ! -f "$VISION_SERVICE" ]; then
    echo "❌ Vision service not found at: $VISION_SERVICE"
    exit 1
fi

# Check for required packages
echo "📦 Checking dependencies..."
python3 -c "import cv2" 2>/dev/null || echo "⚠️  OpenCV not installed (pip install opencv-python)"
python3 -c "import fastapi" 2>/dev/null || echo "⚠️  FastAPI not installed (pip install fastapi uvicorn)"
python3 -c "import ultralytics" 2>/dev/null || echo "⚠️  Ultralytics not installed (pip install ultralytics)"

echo ""
echo "🚀 Starting vision service..."
echo "   Press Ctrl+C to stop"
echo ""

cd "$(dirname "$VISION_SERVICE")"
python3 "$VISION_SERVICE"
