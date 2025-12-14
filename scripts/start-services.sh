#!/bin/bash
# NeuroLinux Service Startup Script
# Starts all core services for Pi deployment

set -e

echo "🧠 Starting NeuroLinux Services..."

# Start BitNet Service
echo "Starting BitNet Service on port 8001..."
cd /app/neurolinux
python3 bitnet_service.py &
BITNET_PID=$!

# Wait for BitNet to be ready
sleep 3

# Start Federation Service
echo "Starting Federation Service on port 8002..."
python3 federation_service.py &
FEDERATION_PID=$!

echo "✅ Services started:"
echo "   - BitNet Service (PID: $BITNET_PID) - http://localhost:8001"
echo "   - Federation Service (PID: $FEDERATION_PID) - http://localhost:8002"

# Wait for any process to exit
wait -n

# Exit with status of process that exited first
exit $?
