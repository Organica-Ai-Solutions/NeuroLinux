# Cosmos Cookoff Deployment Profile

## NVIDIA Cosmos Cookoff Challenge Deployment

This deployment profile configures NeuroLinux for the NVIDIA Cosmos Cookoff Challenge.

### Features

- Cosmos Reason 2 Agent for edge vision-language reasoning
- Connection to NIS Protocol for physics validation
- Real-time video analytics via WebSocket
- Safety monitoring for physical AI
- Optimized for NVIDIA Jetson and Raspberry Pi 5

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                 Cosmos Cookoff Edge Stack                    │
├─────────────────────────────────────────────────────────────┤
│  Cosmos Agent (Port 8009)                                    │
│  - Cosmos Reason 2 (quantized for edge)                     │
│  - Real-time video analysis                                  │
│  - Safety monitoring                                         │
├─────────────────────────────────────────────────────────────┤
│  NeuroLinux Core (Port 8080)                                 │
│  - Agentic AI control                                        │
│  - Hardware abstraction                                      │
├─────────────────────────────────────────────────────────────┤
│  NIS Protocol (Port 8000) - Optional                         │
│  - Physics validation (PINN)                                 │
│  - Full cognitive pipeline                                   │
├─────────────────────────────────────────────────────────────┤
│  Hardware: NVIDIA Jetson / Raspberry Pi 5 / x86             │
└─────────────────────────────────────────────────────────────┘
```

### Quick Start

```bash
# 1. Deploy to edge device
cd NeuroLinux/deployments/cosmos-cookoff
./deploy.sh

# 2. Start services
docker-compose up -d

# 3. Test Cosmos Agent
curl http://localhost:8009/health

# 4. Run reasoning
curl -X POST http://localhost:8009/reason \
  -H "Content-Type: application/json" \
  -d '{"query": "Pick up the red cube"}'
```

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `COSMOS_AGENT_PORT` | 8009 | Cosmos Agent port |
| `PRELOAD_COSMOS` | false | Pre-load model on startup |
| `NIS_PROTOCOL_URL` | http://localhost:8000 | NIS Protocol URL |
| `COSMOS_QUANTIZATION` | 4bit | Model quantization (4bit, 8bit, none) |

### Hardware Requirements

| Platform | RAM | GPU | Notes |
|----------|-----|-----|-------|
| NVIDIA Jetson Orin | 8GB+ | Integrated | Best performance |
| NVIDIA Jetson Xavier | 8GB+ | Integrated | Good performance |
| Raspberry Pi 5 | 8GB | None | CPU only, simulation mode |
| x86 with NVIDIA GPU | 8GB+ | RTX 3060+ | Full model support |

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/status` | GET | Detailed status |
| `/load` | POST | Load Cosmos model |
| `/reason` | POST | Physical AI reasoning |
| `/safety-check` | POST | Safety monitoring |
| `/video-frame` | POST | Single frame analysis |
| `/ws/stream` | WS | Real-time video stream |

### Use Cases

1. **Robot Manipulation**
   ```bash
   curl -X POST http://localhost:8009/reason \
     -d '{"query": "Pick up the red cube and place it on shelf"}'
   ```

2. **Safety Monitoring**
   ```bash
   curl -X POST http://localhost:8009/safety-check \
     -d '{"environment": "industrial"}'
   ```

3. **Real-Time Video**
   ```javascript
   const ws = new WebSocket('ws://localhost:8009/ws/stream');
   ws.send(JSON.stringify({type: 'frame', data: '<base64>', query: 'analyze'}));
   ```

### Integration with NIS Protocol

When NIS Protocol is running, the Cosmos Agent automatically validates reasoning outputs with physics:

```
Cosmos Reason 2  ──►  NIS Protocol Physics  ──►  Validated Output
     (VLM)                (PINN)                 (Safe Actions)
```

### Performance

| Metric | Jetson Orin | Raspberry Pi 5 |
|--------|-------------|----------------|
| Latency (4-bit) | ~200ms | N/A (CPU) |
| Latency (simulation) | ~50ms | ~50ms |
| Memory usage | ~4GB | ~500MB |

### Troubleshooting

**Model won't load:**
- Check GPU memory: `nvidia-smi`
- Try simulation mode: `PRELOAD_COSMOS=false`
- Reduce quantization: `COSMOS_QUANTIZATION=8bit`

**Connection to NIS Protocol fails:**
- Verify NIS Protocol is running: `curl http://localhost:8000/health`
- Physics validation will fallback to local

---

*Part of the NVIDIA Cosmos Cookoff Challenge submission by Organica AI Solutions*
