#!/bin/bash
# NeuroLinux Jetson Orin Nano Setup Script
# Configures Jetson for optimal NeuroLinux performance

set -e

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║         NeuroLinux Jetson Orin Nano Setup                    ║"
echo "╚══════════════════════════════════════════════════════════════╝"

# Check if running on Jetson
if [ ! -f /etc/nv_tegra_release ]; then
    echo "ERROR: This script must be run on a Jetson device"
    exit 1
fi

echo ""
echo "=== System Information ==="
cat /etc/nv_tegra_release
echo ""

# Set max performance mode
echo "=== Setting Performance Mode ==="
sudo nvpmodel -m 0  # MAXN mode (max performance)
sudo jetson_clocks  # Lock clocks at max

# Check CUDA
echo ""
echo "=== CUDA Status ==="
if [ -d /usr/local/cuda ]; then
    echo "CUDA found at /usr/local/cuda"
    /usr/local/cuda/bin/nvcc --version
else
    echo "WARNING: CUDA not found"
fi

# Check TensorRT
echo ""
echo "=== TensorRT Status ==="
if dpkg -l | grep -q tensorrt; then
    dpkg -l | grep tensorrt | head -1
else
    echo "WARNING: TensorRT not installed"
    echo "Install with: sudo apt install tensorrt"
fi

# Install Docker if not present
echo ""
echo "=== Docker Setup ==="
if ! command -v docker &> /dev/null; then
    echo "Installing Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sudo sh get-docker.sh
    sudo usermod -aG docker $USER
    rm get-docker.sh
    echo "Docker installed. Please log out and back in."
else
    echo "Docker already installed: $(docker --version)"
fi

# Configure Docker for NVIDIA runtime
echo ""
echo "=== Configuring NVIDIA Docker Runtime ==="
if ! grep -q "nvidia" /etc/docker/daemon.json 2>/dev/null; then
    sudo tee /etc/docker/daemon.json > /dev/null <<EOF
{
    "runtimes": {
        "nvidia": {
            "path": "nvidia-container-runtime",
            "runtimeArgs": []
        }
    },
    "default-runtime": "nvidia"
}
EOF
    sudo systemctl restart docker
    echo "NVIDIA runtime configured"
else
    echo "NVIDIA runtime already configured"
fi

# Create NeuroLinux directories
echo ""
echo "=== Creating NeuroLinux Directories ==="
sudo mkdir -p /opt/neurolinux/{scripts,config,models,data,logs}
sudo mkdir -p /var/lib/neurolinux/{updates,backup}
sudo chown -R $USER:$USER /opt/neurolinux /var/lib/neurolinux

# Install Python dependencies
echo ""
echo "=== Installing Python Dependencies ==="
pip3 install --upgrade pip
pip3 install redis aiokafka fastapi uvicorn

# Setup swap (Jetson has limited RAM)
echo ""
echo "=== Configuring Swap ==="
if [ ! -f /swapfile ]; then
    sudo fallocate -l 8G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "8GB swap configured"
else
    echo "Swap already configured"
fi

# Enable CAN bus (if hardware present)
echo ""
echo "=== CAN Bus Setup ==="
if lsmod | grep -q mttcan; then
    echo "Jetson native CAN (mttcan) detected"
    sudo ip link set can0 type can bitrate 500000 2>/dev/null || echo "CAN0 not available"
else
    echo "No CAN hardware detected (will use simulation mode)"
fi

# Create systemd service
echo ""
echo "=== Creating Systemd Service ==="
sudo tee /etc/systemd/system/neurolinux.service > /dev/null <<EOF
[Unit]
Description=NeuroLinux Edge AI Runtime
After=docker.service
Requires=docker.service

[Service]
Type=simple
Restart=always
RestartSec=10
ExecStartPre=-/usr/bin/docker stop neurolinux
ExecStartPre=-/usr/bin/docker rm neurolinux
ExecStart=/usr/bin/docker run --rm --name neurolinux \\
    --runtime nvidia \\
    --network host \\
    -e NVIDIA_VISIBLE_DEVICES=all \\
    -e NEUROLINUX_PLATFORM=jetson \\
    -e REDIS_HOST=localhost \\
    -e KAFKA_BOOTSTRAP_SERVERS=localhost:9092 \\
    -v /opt/neurolinux/models:/app/models \\
    -v /opt/neurolinux/data:/app/data \\
    -v /opt/neurolinux/logs:/app/logs \\
    neurolinux/jetson:latest
ExecStop=/usr/bin/docker stop neurolinux

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
echo "Systemd service created"

# Summary
echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║                    Setup Complete!                           ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""
echo "Next steps:"
echo "  1. Build Jetson image:"
echo "     docker build -f docker/base/Dockerfile.jetson -t neurolinux/jetson:latest ."
echo ""
echo "  2. Start infrastructure:"
echo "     docker compose -f docker/docker-compose.modular.yml up -d redis kafka"
echo ""
echo "  3. Start NeuroLinux:"
echo "     sudo systemctl enable neurolinux"
echo "     sudo systemctl start neurolinux"
echo ""
echo "  4. Check status:"
echo "     curl http://localhost:8000/health"
echo ""
echo "GPU Memory: $(cat /sys/kernel/debug/nvmap/iovmm/maps 2>/dev/null | head -1 || echo 'N/A')"
echo ""
