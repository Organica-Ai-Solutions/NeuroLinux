# NeuroLinux Architecture Audit
**Date:** December 16, 2025  
**Status:** Comprehensive System Analysis

---

## 🏗️ Service Architecture Overview

### Running Services on Raspberry Pi 5

| Service | Port | Process | Location | Status |
|---------|------|---------|----------|--------|
| **neurolinux-core** | 8080 | python3 | `/opt/neurolinux/neurolinux_core.py` | ✅ Active |
| **neurolinux-agent** | 8001 | python | `neurolinux-agent.py` | ✅ Active |
| **NIS Protocol (Docker)** | 8000 | python | Docker container | ✅ Active |
| **MCP Server** | 8090 | python3 | `/opt/neurolinux/mcp_server.py` | ✅ Active |
| **BitNet Service** | 8091 | python3 | `/opt/neurolinux/bitnet_service.py` | ✅ Active |
| **NeuroHub UI** | 3000 | next.js | `/home/pi/neurohub-ui` | ✅ Active |
| **NeuroKernel** | 5559/5560 | binary | `/usr/local/bin/neurokernel` | ✅ Active |
| **Redis** | 6379 | Docker | `neurolinux-redis` | ✅ Healthy |
| **Kafka** | 9092 | Docker | `neurolinux-kafka` | ✅ Healthy |
| **nis-protocol (systemd)** | 8080 | python3 | `/home/pi/NeuroLinux/phase0-foundation/nis_protocol` | ⚠️ INACTIVE (port conflict) |

---

## 🔴 Critical Issues Identified

### 1. **Port 8080 Conflict**
- **Problem:** Two services configured for port 8080
  - `neurolinux-core.service` → `/opt/neurolinux/neurolinux_core.py`
  - `nis-protocol.service` → `/home/pi/NeuroLinux/phase0-foundation/nis_protocol/main.py`
- **Current State:** `neurolinux-core` wins, `nis-protocol` is inactive
- **Impact:** NIS Protocol's full 240+ endpoints are NOT available

### 2. **Duplicate Functionality**
- `neurolinux_core.py` duplicates many NIS Protocol endpoints:
  - `/v4/can/*` endpoints
  - `/v4/camera/*` endpoints
  - `/v4/agents` endpoints
  - `/health` endpoint
- **Problem:** Two codebases doing similar things, maintenance nightmare

### 3. **Service Communication Confusion**
Services reference different ports inconsistently:
```python
NIS_API = 'http://localhost:8000'      # Docker NIS
CORE_API = 'http://localhost:8080'     # neurolinux-core
MCP_SERVER = 'http://localhost:8090'   # MCP
BITNET_SERVER = 'http://localhost:8091' # BitNet
```

---

## 📊 Data Flow Analysis

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           NEUROLINUX ARCHITECTURE                            │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                │
│  │  NeuroHub UI │────▶│ neurolinux-  │────▶│    Redis     │                │
│  │   (3000)     │     │   core       │     │   (6379)     │                │
│  └──────────────┘     │   (8080)     │     └──────────────┘                │
│         │             └──────┬───────┘            │                         │
│         │                    │                    │                         │
│         ▼                    ▼                    ▼                         │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                │
│  │ NIS Protocol │◀───▶│  NeuroKernel │◀───▶│    Kafka     │                │
│  │   (8000)     │     │ (5559/5560)  │     │   (9092)     │                │
│  │   Docker     │     └──────────────┘     └──────────────┘                │
│  └──────────────┘            │                                              │
│         │                    │                                              │
│         ▼                    ▼                                              │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                │
│  │  MCP Server  │     │ BitNet Svc   │     │  Autonomous  │                │
│  │   (8090)     │     │   (8091)     │     │   Service    │                │
│  └──────────────┘     └──────────────┘     └──────────────┘                │
│                                                                              │
│  ┌──────────────────────────────────────────────────────────────────────┐  │
│  │                        HARDWARE LAYER                                 │  │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐    │  │
│  │  │ Camera  │  │ CAN Bus │  │  GPIO   │  │  I2C    │  │  SPI    │    │  │
│  │  │(IMX708) │  │(Arduino)│  │         │  │         │  │         │    │  │
│  │  └─────────┘  └─────────┘  └─────────┘  └─────────┘  └─────────┘    │  │
│  └──────────────────────────────────────────────────────────────────────┘  │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 File Locations

### /opt/neurolinux/ (Runtime Services)
```
/opt/neurolinux/
├── neurolinux_core.py      # Main API server (8080) - 75KB
├── autonomous_service.py   # Autonomous task execution
├── mcp_server.py          # Model Context Protocol server (8090)
├── bitnet_service.py      # BitNet LLM service (8091)
├── federation_service.py  # mDNS device discovery
├── neurolinux-panel.py    # Terminal UI panel
├── ota_updater.py         # Over-the-air updates
└── neurolinux/            # Python package
```

### /home/pi/NeuroLinux/ (Development Repository)
```
/home/pi/NeuroLinux/
├── phase0-foundation/
│   └── nis_protocol/      # Full NIS Protocol (240+ endpoints)
│       ├── main.py
│       ├── routes/        # 25 route modules
│       └── src/           # Core services
├── phase4-distributed/
│   └── neurohub-ui/       # React/Next.js dashboard
└── scripts/
```

### Docker Containers
```
neurolinux        # NIS Protocol + Agent (port 8000)
neurolinux-redis  # Redis cache (port 6379)
neurolinux-kafka  # Kafka message broker (port 9092)
```

---

## ⚠️ Redundancy Analysis

### Duplicate Endpoints (neurolinux_core.py vs NIS Protocol)

| Endpoint | neurolinux_core (8080) | NIS Protocol (8000) |
|----------|------------------------|---------------------|
| `/health` | ✅ | ✅ |
| `/v4/can/status` | ✅ | ✅ |
| `/v4/can/connect` | ✅ | ✅ |
| `/v4/can/disconnect` | ✅ (fixed) | ✅ |
| `/v4/camera/status` | ✅ | ✅ |
| `/v4/agents` | ✅ | ✅ |
| `/v4/consciousness/*` | ❌ | ✅ (28 endpoints) |
| `/robotics/*` | ❌ | ✅ (full FK/IK) |
| `/chat/*` | ❌ | ✅ (9 endpoints) |
| `/voice/*` | ❌ | ✅ (7 endpoints) |

**Result:** neurolinux_core.py is a simplified subset of NIS Protocol

---

## 🔧 Recommended Improvements

### Option A: Consolidate to Single Service (Recommended)
1. **Disable** `neurolinux-core.service`
2. **Enable** `nis-protocol.service` on port 8080
3. **Update** all service references to use port 8080
4. **Merge** unique features from neurolinux_core.py into NIS Protocol

### Option B: Separate Concerns
1. **neurolinux-core** (8080): Hardware-only APIs (CAN, Camera, GPIO)
2. **NIS Protocol** (8000): AI/ML APIs (Chat, Agents, Consciousness)
3. **Update** NeuroHub UI to call appropriate service

### Option C: API Gateway
1. Add nginx/traefik as reverse proxy on port 8080
2. Route `/v4/hardware/*` → neurolinux-core
3. Route `/v4/ai/*` → NIS Protocol
4. Single entry point for all APIs

---

## 📋 Service Dependency Matrix

| Service | Depends On | Provides To |
|---------|------------|-------------|
| neurolinux-core | Docker, Redis | NeuroHub UI, Panel |
| NIS Protocol | Redis, Kafka | (currently unused) |
| NeuroKernel | - | Agent management |
| NeuroHub UI | neurolinux-core | User interface |
| MCP Server | - | LLM tool calling |
| BitNet Service | - | Local LLM inference |
| Autonomous Service | neurolinux-core | Task automation |

---

## 🎯 Action Items

### Immediate (Critical)
- [ ] Decide on architecture: consolidate or separate
- [ ] Fix port 8080 conflict
- [ ] Update documentation

### Short-term
- [ ] Merge neurolinux_core.py features into NIS Protocol
- [ ] Create unified health check endpoint
- [ ] Add service discovery/registry

### Long-term
- [ ] Implement API gateway
- [ ] Add OpenTelemetry tracing
- [ ] Create Kubernetes/Docker Compose orchestration
- [ ] Add automated failover

---

## 📊 Resource Usage

| Service | Memory | CPU | Notes |
|---------|--------|-----|-------|
| neurolinux-core | ~85MB | 1-5% | Lightweight |
| NIS Protocol (Docker) | ~500MB | 3-10% | Full AI stack |
| NeuroKernel | ~30MB | <1% | Rust binary |
| Redis | ~15MB | <1% | Cache |
| Kafka | ~200MB | 2-5% | Message broker |
| NeuroHub UI | ~100MB | <1% | Next.js |

**Total:** ~1GB RAM for all services

---

## 🔐 Security Considerations

1. **All services bind to 0.0.0.0** - exposed to network
2. **No authentication** on most endpoints
3. **No TLS/HTTPS** configured
4. **Root processes** running some services

### Recommendations
- Add API key authentication
- Enable TLS with Let's Encrypt
- Run services as non-root user
- Implement rate limiting

---

*Generated by NeuroLinux Architecture Audit Tool*
