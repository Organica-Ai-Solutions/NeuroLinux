# Jetson Orin Nano Deployment Guide

GPU-accelerated NeuroLinux deployment on NVIDIA Jetson.

## Overview

The Jetson Orin Nano provides GPU acceleration for AI inference, enabling:

- 10x faster vision inference vs Raspberry Pi
- Local LLM inference (7B parameter models)
- Real-time ADAS processing
- TensorRT optimization

## Hardware Requirements

| Component | Specification |
|-----------|---------------|
| Board | Jetson Orin Nano (8GB) |
| Storage | 128GB+ NVMe SSD |
| Power | 15W power supply |
| Cooling | Active fan required |

## Software Requirements

- JetPack 5.1.2+ (L4T 35.4.1)
- Docker with NVIDIA runtime
- CUDA 11.4+
- TensorRT 8.5+

## Initial Setup

### 1. Flash JetPack

Use NVIDIA SDK Manager to flash JetPack:

```bash
# On host machine
sdkmanager --cli install --logintype devzone \
  --product Jetson --version 5.1.2 \
  --targetos Linux --host --target JETSON_ORIN_NANO_TARGETS
```

### 2. First Boot Configuration

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Verify CUDA
nvcc --version

# Verify TensorRT
dpkg -l | grep tensorrt
```

### 3. Run Setup Script

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux
./scripts/setup-jetson.sh
```

The script will:

- Set max performance mode
- Configure Docker NVIDIA runtime
- Create swap file
- Install Python dependencies
- Create systemd service

## Docker Deployment

### Build Jetson Image

```bash
docker build -f docker/base/Dockerfile.jetson -t neurolinux/jetson:latest .
```

### Run Container

```bash
docker run -d \
  --name neurolinux \
  --runtime nvidia \
  --gpus all \
  --network host \
  -e NVIDIA_VISIBLE_DEVICES=all \
  -e NEUROLINUX_PLATFORM=jetson \
  -v ./models:/app/models \
  -v ./data:/app/data \
  neurolinux/jetson:latest
```

### Docker Compose

```yaml
version: '3.8'

services:
  neurolinux:
    image: neurolinux/jetson:latest
    runtime: nvidia
    environment:
      - NVIDIA_VISIBLE_DEVICES=all
      - NEUROLINUX_PLATFORM=jetson
      - REDIS_HOST=redis
    volumes:
      - ./models:/app/models
      - ./data:/app/data
    ports:
      - "8000:8000"
      - "8001:8001"
      - "8002:8002"
      - "8003:8003"
    depends_on:
      - redis

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
```

## Performance Mode

### Max Performance (MAXN)

```bash
# Set max performance
sudo nvpmodel -m 0
sudo jetson_clocks

# Verify
sudo nvpmodel -q
```

### Power Modes

| Mode | Power | Performance |
|------|-------|-------------|
| MAXN (0) | 15W | Maximum |
| 15W (1) | 15W | Balanced |
| 10W (2) | 10W | Power saving |

## GPU-Accelerated Inference

### Vision (YOLO + TensorRT)

```python
from ultralytics import YOLO

# Export to TensorRT
model = YOLO('yolov8n.pt')
model.export(format='engine', device=0)

# Use TensorRT model
model = YOLO('yolov8n.engine')
results = model(image)
```

### Voice (Whisper + CUDA)

```python
from faster_whisper import WhisperModel

# Use GPU
model = WhisperModel("base", device="cuda", compute_type="float16")
segments, info = model.transcribe(audio)
```

### Reasoning (Transformers + CUDA)

```python
from transformers import AutoModelForCausalLM

model = AutoModelForCausalLM.from_pretrained(
    "model_name",
    device_map="cuda",
    torch_dtype=torch.float16
)
```

## Performance Benchmarks

### Vision (YOLOv8)

| Model | Pi 5 (CPU) | Jetson (GPU) | Speedup |
|-------|------------|--------------|---------|
| yolov8n | 150ms | 15ms | 10x |
| yolov8s | 300ms | 25ms | 12x |
| yolov8m | 600ms | 40ms | 15x |

### Voice (Whisper)

| Model | Pi 5 (CPU) | Jetson (GPU) | Speedup |
|-------|------------|--------------|---------|
| tiny | 0.3x RT | 0.05x RT | 6x |
| base | 0.5x RT | 0.08x RT | 6x |
| small | 1.2x RT | 0.15x RT | 8x |

### Reasoning (LLM)

| Model | Pi 5 | Jetson | Notes |
|-------|------|--------|-------|
| 1B params | N/A | ~20 tok/s | Phi-2 |
| 7B params | N/A | ~5 tok/s | Llama 2 (4-bit) |

## Memory Management

### GPU Memory

```bash
# Check GPU memory
tegrastats

# Monitor continuously
tegrastats --interval 1000
```

### Swap Configuration

```bash
# Add 8GB swap (recommended)
sudo fallocate -l 8G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

## Systemd Service

```bash
# Enable service
sudo systemctl enable neurolinux
sudo systemctl start neurolinux

# Check status
sudo systemctl status neurolinux

# View logs
journalctl -u neurolinux -f
```

## Monitoring

### GPU Utilization

```bash
# Real-time stats
tegrastats

# Output example:
# RAM 3456/7772MB (lfb 1024x4MB) SWAP 0/8192MB
# CPU [25%@1420,20%@1420,15%@1420,10%@1420]
# GPU 45%@921 EMC 30%@1600
```

### Temperature

```bash
# Check thermal zones
cat /sys/devices/virtual/thermal/thermal_zone*/temp
```

### Power Consumption

```bash
# Current power draw
cat /sys/bus/i2c/drivers/ina3221x/*/iio:device*/in_power*_input
```

## Troubleshooting

### CUDA Not Available

```bash
# Verify CUDA
python3 -c "import torch; print(torch.cuda.is_available())"

# If False, check installation
nvcc --version
```

### Out of GPU Memory

```bash
# Reduce batch size
BATCH_SIZE=1

# Use smaller models
YOLO_MODEL=yolov8n.pt
WHISPER_MODEL_SIZE=tiny
```

### Docker GPU Access

```bash
# Verify NVIDIA runtime
docker info | grep -i nvidia

# If missing, configure daemon.json
sudo tee /etc/docker/daemon.json << EOF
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
```

### Thermal Throttling

```bash
# Check if throttling
cat /sys/devices/virtual/thermal/thermal_zone*/trip_point_*_temp

# Improve cooling or reduce power mode
sudo nvpmodel -m 2  # 10W mode
```

## Related

- [Raspberry Pi Deployment](raspberry-pi.md)
- [Docker Quick Start](docker-quickstart.md)
- [Modular Docker Architecture](../architecture/modular-docker.md)
