# NeuroLinux Demo Walkthrough

This document provides a step-by-step guide to demonstrate NeuroLinux's key features.

## Prerequisites

- Raspberry Pi 5 (2GB+ RAM) running NeuroLinux
- Network connection (for mDNS discovery)
- Optional: Arduino + MCP2515 CAN Shield (for CAN bus demo)

## 1. Local AI with llama.cpp (BitNet)

NeuroLinux runs a local LLM on the Pi without internet connection.

### Verify Model

```bash
# SSH into the Pi
ssh pi@neurolinux.local

# Check model is downloaded
ls -lh ~/NeuroLinux/models/bitnet/
# Should show: tinyllama-1.1b-chat-v1.0.Q2_K.gguf (461MB)

# Check llama.cpp is built
ls ~/llama.cpp/build/bin/llama-cli
```

### Test Inference

```bash
# Run a simple prompt
~/llama.cpp/build/bin/llama-cli \
  -m ~/NeuroLinux/models/bitnet/tinyllama-1.1b-chat-v1.0.Q2_K.gguf \
  -p "What is artificial intelligence?" \
  -n 50 \
  --no-display-prompt

# Expected: ~15.8 tokens/sec on Pi 5
```

### Via BitNet Service API

```bash
# Start the BitNet service
cd /opt/neurolinux
python3 bitnet_service.py &

# Test via API
curl -X POST http://localhost:8001/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello, I am", "max_tokens": 30}'
```

## 2. Federation (mDNS Device Discovery)

NeuroLinux devices automatically discover each other on the local network.

### Start Federation Service

```bash
# Install dependencies (if not already)
pip3 install zeroconf httpx --break-system-packages

# Start federation service
cd /opt/neurolinux
python3 federation_service.py &

# Check status
curl http://localhost:8002/status
```

### Expected Output

```json
{
  "running": true,
  "local_node": {
    "node_id": "NeuroLinux",
    "name": "NeuroLinux",
    "address": "192.168.1.162",
    "port": 8002,
    "capabilities": ["llm", "compute", "storage", "camera"],
    ...
  },
  "discovered_nodes": 1,
  "zeroconf_available": true
}
```

### List Discovered Nodes

```bash
curl http://localhost:8002/nodes
```

### Submit Distributed Task

```bash
# Submit an LLM task (will be executed locally or forwarded to capable node)
curl -X POST http://localhost:8002/task \
  -H "Content-Type: application/json" \
  -d '{"task_type": "llm", "payload": {"prompt": "Hello", "max_tokens": 20}}'
```

## 3. CAN Bus (Arduino Bridge)

Connect to automotive/robotics CAN networks via Arduino.

### Hardware Setup

1. Connect Arduino Uno to MCP2515 CAN Shield
2. Flash firmware: `neurolinux-os/arduino/neurolinux_can_bridge/neurolinux_can_bridge.ino`
3. Connect Arduino to Pi via USB

### Test CAN Bridge

```bash
# Install pyserial
pip3 install pyserial --break-system-packages

# Run CAN bridge test
cd /opt/neurolinux
python3 -c "
import asyncio
from arduino_can_bridge import ArduinoCANBridge, ArduinoCANConfig, NISMessageID

async def test():
    bridge = ArduinoCANBridge(ArduinoCANConfig(auto_detect=True))
    if await bridge.connect():
        print('Connected to Arduino CAN')
        await bridge.send_nis(NISMessageID.HEARTBEAT, uptime_sec=1)
        print('Sent heartbeat')
        await bridge.disconnect()
    else:
        print('No Arduino detected')

asyncio.run(test())
"
```

## 4. NeuroHub Web UI

Access the web dashboard at `http://neurolinux.local:3000`

### Key Pages

| Page | URL | Description |
|------|-----|-------------|
| Dashboard | `/` | System overview, metrics |
| Agents | `/agents` | AI agent management |
| Terminal | `/terminal` | Command execution |
| Camera | `/camera` | Vision/camera feed |
| CAN Bus | `/can` | CAN message monitor |
| Models | `/models` | LLM model management |
| NeuroGrid | `/neurogrid` | Distributed compute mesh |
| Settings | `/settings` | System configuration |

## 5. System Services

Check running services:

```bash
# Core services
systemctl status neurokernel
systemctl status nis-protocol
systemctl status neurohub-ui

# Optional services
systemctl status federation
systemctl status can-bridge
```

## 6. API Endpoints

| Service | Port | Endpoints |
|---------|------|-----------|
| NIS Protocol | 8000 | `/health`, `/v4/nis/chat`, `/v4/system/metrics` |
| BitNet | 8001 | `/health`, `/status`, `/generate` |
| Federation | 8002 | `/health`, `/status`, `/nodes`, `/task` |
| NeuroHub UI | 3000 | Web interface |

## Quick Demo Script

```bash
#!/bin/bash
# Quick NeuroLinux demo

echo "=== NeuroLinux Demo ==="

echo -e "\n1. System Info"
cat /proc/cpuinfo | grep "Model" | head -1
free -h | head -2

echo -e "\n2. LLM Test"
timeout 30 ~/llama.cpp/build/bin/llama-cli \
  -m ~/NeuroLinux/models/bitnet/*.gguf \
  -p "NeuroLinux is" -n 20 --no-display-prompt 2>/dev/null | \
  grep -v "llama_\|build\|model\|▄\|██"

echo -e "\n3. Services"
systemctl is-active neurokernel nis-protocol neurohub-ui 2>/dev/null || echo "Services not running as systemd"

echo -e "\n4. API Health"
curl -s http://localhost:8000/health 2>/dev/null || echo "NIS Protocol not running"

echo -e "\n=== Demo Complete ==="
```

## Troubleshooting

### LLM Not Working

```bash
# Check if model exists
ls ~/NeuroLinux/models/bitnet/*.gguf

# Check if llama.cpp is built
ls ~/llama.cpp/build/bin/llama-cli

# Rebuild if needed
cd ~/llama.cpp/build && cmake .. -DLLAMA_CURL=OFF && make -j2 llama-cli
```

### Federation Not Discovering Nodes

```bash
# Check zeroconf is installed
python3 -c "import zeroconf; print('OK')"

# Check mDNS is working
avahi-browse -a -t

# Check firewall
sudo iptables -L
```

### CAN Bridge Not Connecting

```bash
# Check Arduino is detected
ls /dev/ttyACM*

# Check permissions
sudo chmod 666 /dev/ttyACM0

# Check Arduino firmware is flashed
# LED should blink 3 times on power-up
```

## Performance Benchmarks

| Metric | Value |
|--------|-------|
| LLM Inference | 15.8 tokens/sec |
| Model Load Time | ~5 seconds |
| Memory Usage | ~617MB (LLM loaded) |
| Boot Time | <10 seconds |
| mDNS Discovery | <3 seconds |

---

*NeuroLinux v0.5.0-alpha - Edge AI Runtime*
