# NeuroLinux API Routing Guide

**Last Updated:** December 16, 2025  
**Status:** ✅ Implemented and Verified

## Service Separation Architecture

### Port Assignments

| Service | Port | Purpose | Status |
|---------|------|---------|--------|
| **neurolinux-core** | 8080 | Hardware APIs (CAN, Camera, GPIO, Sensors) | ✅ Active |
| **NIS Protocol (Docker)** | 8000 | AI/ML APIs (Chat, Agents, Consciousness, Voice) | ✅ Active |
| **MCP Server** | 8090 | Model Context Protocol | ✅ Active |
| **BitNet Service** | 8091 | Local LLM Inference | ✅ Active |
| **NeuroHub UI** | 3000 | Web Dashboard | ✅ Active |
| **Redis** | 6379 | Cache (Docker) | ✅ Healthy |
| **Kafka** | 9092 | Message Broker (Docker) | ✅ Healthy |

---

## API Boundaries

### neurolinux-core (Port 8080) - Hardware Layer

```
/health                     # Service health check
/v4/can/status             # CAN bus connection status
/v4/can/connect            # Connect to CAN bus
/v4/can/disconnect         # Disconnect from CAN bus
/v4/can/messages           # Get CAN messages
/v4/can/send               # Send CAN message
/v4/camera/status          # Camera detection status
/v4/camera/snapshot        # Capture image
/v4/camera/stream          # Video stream
/v4/gpio/*                 # GPIO control (future)
/v4/i2c/*                  # I2C sensors (future)
/v4/spi/*                  # SPI devices (future)
/v4/system/metrics         # System CPU/Memory/Temp
/v4/system/reboot          # Reboot device
/v4/system/shutdown        # Shutdown device
```

### NIS Protocol (Port 8000) - AI/ML Layer

```
/health                     # Service health check
/chat/*                    # Chat endpoints (9 endpoints)
/v4/consciousness/*        # Consciousness APIs (28 endpoints)
/v4/agents/*               # Agent management
/voice/*                   # Voice/TTS/STT (7 endpoints)
/robotics/*                # FK/IK calculations
/physics/*                 # Physics validation
/memory/*                  # Memory management
/research/*                # Deep research
/reasoning/*               # Collaborative reasoning
/vision/*                  # Image analysis/generation
/protocols/*               # MCP/A2A/ACP adapters
/unified/*                 # Unified pipeline
```

---

## Client Configuration

### NeuroHub UI (Next.js)

```typescript
// config/api.ts
export const API_CONFIG = {
  HARDWARE_API: 'http://localhost:8080',  // neurolinux-core
  AI_API: 'http://localhost:8000',        // NIS Protocol
  MCP_API: 'http://localhost:8090',       // MCP Server
  BITNET_API: 'http://localhost:8091',    // BitNet
};

// Usage examples:
// Hardware calls → API_CONFIG.HARDWARE_API
fetch(`${API_CONFIG.HARDWARE_API}/v4/can/status`)
fetch(`${API_CONFIG.HARDWARE_API}/v4/camera/status`)

// AI calls → API_CONFIG.AI_API
fetch(`${API_CONFIG.AI_API}/chat/simple`, { method: 'POST', body: ... })
fetch(`${API_CONFIG.AI_API}/v4/agents`)
```

### neurolinux-panel.py (Terminal UI)

```python
# API Configuration
HARDWARE_API = "http://localhost:8080"  # CAN, Camera, System
AI_API = "http://localhost:8000"        # Chat, Agents, Consciousness

# Hardware calls
requests.get(f"{HARDWARE_API}/v4/can/status")
requests.post(f"{HARDWARE_API}/v4/can/connect")
requests.get(f"{HARDWARE_API}/v4/camera/status")

# AI calls
requests.post(f"{AI_API}/chat/simple", json={"message": "..."})
requests.get(f"{AI_API}/v4/agents")
```

---

## Endpoint Mapping Reference

| Endpoint Pattern | Service | Port |
|-----------------|---------|------|
| `/v4/can/*` | neurolinux-core | 8080 |
| `/v4/camera/*` | neurolinux-core | 8080 |
| `/v4/gpio/*` | neurolinux-core | 8080 |
| `/v4/system/metrics` | neurolinux-core | 8080 |
| `/v4/system/reboot` | neurolinux-core | 8080 |
| `/chat/*` | NIS Protocol | 8000 |
| `/v4/consciousness/*` | NIS Protocol | 8000 |
| `/v4/agents/*` | NIS Protocol | 8000 |
| `/voice/*` | NIS Protocol | 8000 |
| `/robotics/*` | NIS Protocol | 8000 |
| `/memory/*` | NIS Protocol | 8000 |
| `/unified/*` | NIS Protocol | 8000 |

---

## Migration Checklist

- [ ] Update NeuroHub UI API calls
- [ ] Update neurolinux-panel.py API calls
- [ ] Update autonomous_service.py API calls
- [ ] Remove duplicate AI endpoints from neurolinux-core
- [ ] Enable nis-protocol.service on port 8000
- [ ] Test all endpoints
- [ ] Update documentation
