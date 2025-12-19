#!/bin/bash
# Deploy NeuroKernel Agents to Raspberry Pi
# Usage: ./deploy.sh [pi_host] [pi_user]

PI_HOST="${1:-NeuroLinux.local}"
PI_USER="${2:-pi}"
AGENT_DIR="/usr/lib/neurolinux/agents"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== NeuroKernel Agent Deployment ==="
echo "Target: ${PI_USER}@${PI_HOST}"
echo "Agent Directory: ${AGENT_DIR}"
echo ""

# Create agent directory on Pi
echo "Creating agent directory..."
ssh ${PI_USER}@${PI_HOST} "sudo mkdir -p ${AGENT_DIR} && sudo chown ${PI_USER}:${PI_USER} ${AGENT_DIR}"

# Copy base agent
echo "Copying base_agent.py..."
scp ${SCRIPT_DIR}/base_agent.py ${PI_USER}@${PI_HOST}:${AGENT_DIR}/

# Copy ZMQ bridge
echo "Copying zmq_bridge.py..."
scp ${SCRIPT_DIR}/zmq_bridge.py ${PI_USER}@${PI_HOST}:${AGENT_DIR}/

# Copy requirements
echo "Copying requirements.txt..."
scp ${SCRIPT_DIR}/requirements.txt ${PI_USER}@${PI_HOST}:${AGENT_DIR}/

# Copy agent directories
for agent in vision memory reasoning emotion action; do
    echo "Copying ${agent} agent..."
    ssh ${PI_USER}@${PI_HOST} "mkdir -p ${AGENT_DIR}/${agent}"
    scp ${SCRIPT_DIR}/${agent}/${agent}_agent.py ${PI_USER}@${PI_HOST}:${AGENT_DIR}/${agent}/
    
    # Create symlink for NeuroKernel to find
    ssh ${PI_USER}@${PI_HOST} "ln -sf ${AGENT_DIR}/${agent}/${agent}_agent.py ${AGENT_DIR}/${agent}_agent"
done

# Install Python dependencies
echo "Installing Python dependencies..."
ssh ${PI_USER}@${PI_HOST} "pip3 install -r ${AGENT_DIR}/requirements.txt"

# Make agents executable
echo "Setting permissions..."
ssh ${PI_USER}@${PI_HOST} "chmod +x ${AGENT_DIR}/*.py ${AGENT_DIR}/*/*.py"

# Create systemd service for ZMQ bridge
echo "Creating ZMQ bridge service..."
ssh ${PI_USER}@${PI_HOST} "sudo tee /etc/systemd/system/neurokernel-bridge.service > /dev/null << 'EOF'
[Unit]
Description=NeuroKernel ZeroMQ Bridge
After=network.target neurolinux-core.service
Wants=neurolinux-core.service

[Service]
Type=simple
User=pi
Environment=NIS_PROTOCOL_URL=http://localhost:8000
Environment=HARDWARE_API_URL=http://localhost:8080
ExecStart=/usr/bin/python3 /usr/lib/neurolinux/agents/zmq_bridge.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF"

# Reload systemd and enable service
echo "Enabling ZMQ bridge service..."
ssh ${PI_USER}@${PI_HOST} "sudo systemctl daemon-reload && sudo systemctl enable neurokernel-bridge"

echo ""
echo "=== Deployment Complete ==="
echo ""
echo "To start the ZMQ bridge:"
echo "  ssh ${PI_USER}@${PI_HOST} 'sudo systemctl start neurokernel-bridge'"
echo ""
echo "To test an agent manually:"
echo "  ssh ${PI_USER}@${PI_HOST} 'python3 ${AGENT_DIR}/vision/vision_agent.py'"
echo ""
echo "Agent locations:"
for agent in vision memory reasoning emotion action; do
    echo "  ${agent}: ${AGENT_DIR}/${agent}_agent"
done
