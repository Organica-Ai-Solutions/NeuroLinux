#!/usr/bin/env bash
# Quick simulation stack test
set -e

cd "$(dirname "$0")/.."

echo "=== NeuroLinux Simulation Stack ==="
echo ""

# Check docker
if ! command -v docker &>/dev/null; then
    echo "ERROR: Docker not installed"
    exit 1
fi

echo "Starting simulation stack..."
docker compose -f docker/simulation/docker-compose.yml up -d

echo ""
echo "Services:"
echo "  NIS Mock API:    http://localhost:8000"
echo "  Hardware Mock:   http://localhost:8085"
echo "  ZMQ Bridge PUB:  tcp://localhost:5559"
echo "  ZMQ Bridge SUB:  tcp://localhost:5560"
echo ""
echo "To send a test action:"
echo "  python3 -c \""
echo "    import zmq, json"
echo "    ctx = zmq.Context()"
echo "    s = ctx.socket(zmq.PUB)"
echo "    s.connect('tcp://localhost:5559')"
echo "    import time; time.sleep(0.5)"
echo "    msg = json.dumps({'topic': 'action.execute', 'data': {'type': 'motor_command', 'params': {'motor_id': 0, 'velocity': 0.5}}})"
echo "    s.send_string(f'action.execute {msg}')"
echo "    print('Action sent')"
echo "  \""
echo ""
echo "To view logs: docker compose -f docker/simulation/docker-compose.yml logs -f"
echo "To stop:      docker compose -f docker/simulation/docker-compose.yml down"
