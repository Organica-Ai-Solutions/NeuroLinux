# Raspberry Pi 5 Deployment Guide

Complete guide for deploying NeuroLinux on Raspberry Pi 5.

## Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| Raspberry Pi | Pi 5 (2GB) | Pi 5 (4GB/8GB) |
| Storage | 32GB microSD | 128GB+ NVMe SSD |
| Power | 5V/3A USB-C | Official 27W PSU |
| Cooling | Passive heatsink | Active cooler |

## Software Requirements

- Raspberry Pi OS (64-bit, Bookworm)
- Docker 24.0+
- Python 3.11+

## Initial Setup

### 1. Flash OS

```bash
# Use Raspberry Pi Imager
# Select: Raspberry Pi OS (64-bit)
# Enable SSH, set hostname, configure WiFi
```

### 2. First Boot Configuration

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install Docker
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# Reboot
sudo reboot
```

### 3. Clone NeuroLinux

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux
```

## Memory Optimization

### For 2GB Pi

The 2GB model requires careful memory management:

```bash
# Reduce GPU memory (headless)
sudo raspi-config
# Advanced Options → Memory Split → 16

# Add swap
sudo dphys-swapfile swapoff
sudo sed -i 's/CONF_SWAPSIZE=.*/CONF_SWAPSIZE=2048/' /etc/dphys-swapfile
sudo dphys-swapfile setup
sudo dphys-swapfile swapon
```

### Recommended Configuration

```bash
# .env file for 2GB Pi
WHISPER_MODEL_SIZE=tiny
YOLO_MODEL=yolov8n.pt
PRELOAD_MODEL=false
```

## Deployment Options

### Option 1: Core Only (~200MB RAM)

Best for basic telemetry and API gateway.

```bash
./docker/build-modular.sh core
docker compose -f docker/docker-compose.modular.yml up -d redis core
```

### Option 2: Core + Vision (~1.5GB RAM)

For camera-based applications.

```bash
./docker/build-modular.sh core vision
./scripts/download-models.sh vision --small
docker compose -f docker/docker-compose.modular.yml --profile vision up -d
```

### Option 3: Core + Voice (~1GB RAM)

For voice control applications.

```bash
./docker/build-modular.sh core voice
./scripts/download-models.sh voice --small
docker compose -f docker/docker-compose.modular.yml --profile voice up -d
```

## NIS Car Deployment

For automotive applications:

### 1. Install Dependencies

```bash
# CAN bus tools
sudo apt install -y can-utils

# Python packages
pip3 install python-can obd redis aiokafka
```

### 2. Configure CAN Bus

For Longan Serial CAN module:

```bash
# Run setup script
./deployments/automotive/setup-serial-can.sh

# Verify
candump can0
```

### 3. Start Automotive Services

```bash
# Start infrastructure
docker compose -f docker/docker-compose.modular.yml up -d redis kafka

# Start OBD-II agent
python3 deployments/automotive/obd2_agent.py &

# Start telemetry server
python3 deployments/automotive/telemetry_server.py &

# Start dashboard
cd deployments/automotive/dashboard
npm install && npm run build
npm run preview &
```

### 4. Install Systemd Services

```bash
# Copy service files
sudo cp deployments/automotive/*.service /etc/systemd/system/

# Enable services
sudo systemctl enable nis-car-telemetry
sudo systemctl enable nis-car-dashboard

# Start services
sudo systemctl start nis-car-telemetry
sudo systemctl start nis-car-dashboard
```

## Performance Tuning

### CPU Governor

```bash
# Set performance mode
echo performance | sudo tee /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor
```

### Docker Optimization

```bash
# Limit container memory
docker run --memory=1g --memory-swap=1g neurolinux/core:latest

# Use host network (faster)
docker run --network host neurolinux/core:latest
```

### Disable Unused Services

```bash
# Disable Bluetooth (if not needed)
sudo systemctl disable bluetooth

# Disable GUI (headless)
sudo systemctl set-default multi-user.target
```

## Monitoring

### System Resources

```bash
# CPU/Memory
htop

# Temperature
vcgencmd measure_temp

# Docker stats
docker stats
```

### Health Endpoints

```bash
# Core API
curl http://localhost:8000/health

# System status
curl http://localhost:8000/status
```

## Auto-Start on Boot

### Using Systemd

```bash
# Create service file
sudo tee /etc/systemd/system/neurolinux.service << EOF
[Unit]
Description=NeuroLinux Edge AI Runtime
After=docker.service
Requires=docker.service

[Service]
Type=simple
Restart=always
RestartSec=10
WorkingDirectory=/home/pi/NeuroLinux
ExecStart=/usr/bin/docker compose -f docker/docker-compose.modular.yml up
ExecStop=/usr/bin/docker compose -f docker/docker-compose.modular.yml down

[Install]
WantedBy=multi-user.target
EOF

# Enable
sudo systemctl enable neurolinux
sudo systemctl start neurolinux
```

## Backup & Recovery

### Backup Configuration

```bash
# Backup config and data
tar -czvf neurolinux-backup.tar.gz \
  ~/NeuroLinux/config \
  ~/NeuroLinux/models \
  ~/NeuroLinux/data
```

### Recovery

```bash
# Restore from backup
tar -xzvf neurolinux-backup.tar.gz -C ~/
```

## Troubleshooting

### Docker Won't Start

```bash
# Check Docker status
sudo systemctl status docker

# Restart Docker
sudo systemctl restart docker
```

### Out of Memory

```bash
# Check memory
free -h

# Kill memory-heavy containers
docker stop neurolinux-vision

# Use smaller models
WHISPER_MODEL_SIZE=tiny
```

### Overheating

```bash
# Check temperature
vcgencmd measure_temp

# If >80°C, add cooling or reduce load
docker stop neurolinux-vision
```

### CAN Bus Not Working

```bash
# Check interface
ip link show can0

# Restart interface
sudo ip link set can0 down
sudo ip link set can0 type can bitrate 500000
sudo ip link set can0 up
```

## Next Steps

- [Jetson Deployment](jetson-orin.md)
- [Production Checklist](production.md)
- [CAN Bus Setup](../guides/can-bus-setup.md)
