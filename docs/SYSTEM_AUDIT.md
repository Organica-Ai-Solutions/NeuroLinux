# NeuroLinux System Audit Report
**Generated:** December 18, 2025

## Executive Summary

NeuroLinux is a comprehensive AI-powered robotics operating system running on Raspberry Pi 5. This audit documents all components, services, APIs, and their integration status.

---

## 🟢 Running Services (7 Active)

| Service | Port | Status | Description |
|---------|------|--------|-------------|
| **NeuroLinux Core** | 8080 | ✅ Healthy | Central API hub, CAN bus, sensors, safety |
| **BitNet** | 8091 | ✅ Healthy | Local LLM inference (1-bit quantized) |
| **MCP Server** | 8090 | ✅ Healthy | Model Context Protocol server |
| **Cognitive** | 8007 | ✅ Healthy | AI consciousness, meta-cognition, planning |
| **Vision** | 8004 | ✅ Healthy | Camera, YOLO object detection |
| **Voice** | 8003 | ✅ Healthy | Speech recognition, TTS |
| **NeuroHub UI** | 3000 | ✅ Healthy | Web dashboard (Next.js) |

### Additional Background Services
- `neurokernel.service` - Cognitive Agent Manager
- `neurokernel-bridge.service` - ZeroMQ Bridge
- `neurolinux-autonomous.service` - Autonomous Task System

---

## 📡 API Endpoints by Service

### Core API (Port 8080)

#### System
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/v4/system/status` | GET | System metrics |
| `/v4/system/reboot` | POST | Reboot system |

#### CAN Bus / Robotics
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/can/connect` | POST | Connect to CAN bus |
| `/v4/can/disconnect` | POST | Disconnect CAN |
| `/v4/can/send` | POST | Send CAN message |
| `/v4/can/status` | GET | CAN connection status |
| `/v4/robotics/motor` | POST | Motor control |
| `/v4/robotics/arm` | POST | Arm position control |
| `/v4/robotics/gripper` | POST | Gripper control |

#### Sensors
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/sensors/imu` | GET | IMU/accelerometer data |
| `/v4/sensors/gps` | GET | GPS position |
| `/v4/sensors/distance` | GET | Distance sensors |
| `/v4/sensors/battery` | GET | Battery status |
| `/v4/sensors/all` | GET | All sensor data |

#### Safety
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/safety/status` | GET | Safety system status |
| `/v4/safety/heartbeat` | POST | Watchdog heartbeat |
| `/v4/safety/config` | POST | Configure safety |
| `/v4/safety/emergency_stop` | POST | Trigger e-stop |
| `/v4/safety/reset` | POST | Reset e-stop |

#### Automation
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/automation/tasks` | GET/POST | Scheduled tasks |
| `/v4/automation/scripts` | GET | Automation scripts |
| `/v4/automation/run/{id}` | POST | Run automation |

#### Fleet Management
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/fleet/devices` | GET | mDNS device discovery |
| `/v4/fleet/broadcast` | POST | Broadcast to fleet |

#### Authentication
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/auth/status` | GET | Auth system status |
| `/v4/auth/login` | POST | Get JWT token |
| `/v4/auth/keys` | GET/POST/DELETE | API key management |
| `/v4/auth/me` | GET | Current user info |

#### Camera
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/camera/stream` | GET | MJPEG stream |
| `/v4/camera/snapshot` | GET | Single frame |
| `/v4/camera/status` | GET | Camera status |

#### AI/Agentic
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/v4/nis/chat` | POST | Agentic AI chat |
| `/v4/agentic/command` | POST | Execute command |
| `/v4/nis/autonomous/task` | POST | Create autonomous task |

### Cognitive Service (Port 8007)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/v4/consciousness/status` | GET | Consciousness state |
| `/v4/consciousness/genesis` | POST | Create AI agent |
| `/v4/consciousness/evolve` | POST | Evolve agent |
| `/reasoning/debate` | POST | Multi-perspective reasoning |

### Vision Service (Port 8004)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/detect` | POST | Object detection |
| `/stream` | GET | Video stream with detection |

### Voice Service (Port 8003)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/transcribe` | POST | Speech to text |
| `/speak` | POST | Text to speech |

### BitNet Service (Port 8091)
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/generate` | POST | Text generation |
| `/training/force` | POST | Force training |

---

## 🖥️ UI Pages (NeuroHub Dashboard)

| Page | Route | Description |
|------|-------|-------------|
| Dashboard | `/` | Main overview |
| Chat | `/chat` | AI chat interface |
| Robotics | `/robotics` | Motor/arm/gripper control |
| Voice | `/voice` | Voice control with wake word |
| Automation | `/automation` | Scripts & scheduled tasks |
| Sensors | `/sensors` | IMU, GPS, distance, battery |
| Safety | `/safety` | E-stop, watchdog, collision |
| Fleet | `/fleet` | Multi-device management |
| AI | `/ai` | LLM chat, vision AI |
| Docs | `/docs` | User manual, API reference |
| Terminal | `/terminal` | Web terminal |
| Settings | `/settings` | System configuration |

---

## 🔐 Security Features

| Feature | Status | Details |
|---------|--------|---------|
| API Key Auth | ✅ Ready | Header: `X-API-Key` |
| JWT Auth | ✅ Ready | Header: `Authorization: Bearer` |
| Rate Limiting | ✅ Active | 100 req/min per IP |
| Security Headers | ✅ Active | X-Frame-Options, XSS, etc. |
| HTTPS/TLS | ✅ Ready | Self-signed cert script |
| CORS | ✅ Configurable | Via env vars |
| Role-Based Access | ✅ Ready | viewer/operator/admin |

**Note:** Auth is DISABLED by default. Set `NEUROLINUX_AUTH_ENABLED=true` to enable.

---

## 📁 File Structure

```
/opt/neurolinux/
├── neurolinux_core.py      # Main API server (114KB)
├── cognitive_service.py    # AI consciousness (84KB)
├── vision_service.py       # Camera/YOLO (45KB)
├── voice_service.py        # Speech (16KB)
├── bitnet_service.py       # Local LLM (16KB)
├── neurostore_service.py   # Data storage (54KB)
├── federation_service.py   # Multi-device (24KB)
├── embodiment_service.py   # Robotics (34KB)
├── integration_service.py  # Service mesh (34KB)
├── key_manager.py          # API key management
├── llm_client.py           # LLM client
├── mcp_server.py           # MCP protocol
├── ota_updater.py          # OTA updates
├── yolov8n.pt              # YOLO model (6.5MB)
└── requirements.txt
```

---

## 🔌 Hardware Integration

| Hardware | Status | Interface |
|----------|--------|-----------|
| CAN Bus | ✅ Connected | /dev/ttyACM0 (Arduino) |
| Pi Camera 3 | ✅ Detected | /dev/video0 |
| IMU (MPU6050) | ⚠️ Simulated | I2C (when connected) |
| GPS | ⚠️ Simulated | Serial (when connected) |
| Ultrasonic | ⚠️ Simulated | GPIO (when connected) |
| Battery Monitor | ⚠️ Simulated | I2C INA219 (when connected) |

---

## 🚨 Known Issues / Gaps

1. **NIS Protocol (8000)** - Service file exists but not running
2. **Torch not available** - BitNet running without PyTorch
3. **YOLO not loaded** - Vision service missing ultralytics
4. **Vosk not available** - Voice service missing speech recognition
5. **Sensors simulated** - No physical IMU/GPS connected

---

## 📊 Resource Usage

- **Memory:** ~700MB used by Python services
- **CPU:** Low idle, spikes during inference
- **Storage:** ~10GB for OS + services + models

---

## 🔧 Environment Variables

```bash
# Authentication
NEUROLINUX_AUTH_ENABLED=false
NEUROLINUX_JWT_SECRET=your-secret
NEUROLINUX_ADMIN_PASSWORD=neurolinux
NEUROLINUX_RATE_LIMIT=100

# HTTPS
NEUROLINUX_SSL_CERT=/etc/neurolinux/ssl/cert.pem
NEUROLINUX_SSL_KEY=/etc/neurolinux/ssl/key.pem

# Services
NEUROLINUX_PORT=8080
NIS_API=http://localhost:8000
BITNET_SERVER=http://localhost:8091
```

---

## ✅ Integration Status

| Component A | Component B | Status |
|-------------|-------------|--------|
| UI → Core API | 8080 | ✅ Connected |
| UI → Sensors | 8080 | ✅ Connected |
| UI → Safety | 8080 | ✅ Connected |
| Core → CAN Bus | /dev/ttyACM0 | ✅ Connected |
| Core → Camera | /dev/video0 | ✅ Connected |
| Core → BitNet | 8091 | ✅ Connected |
| Core → Cognitive | 8007 | ✅ Connected |
| Core → Vision | 8004 | ✅ Connected |
| Core → Voice | 8003 | ✅ Connected |

---

## 📝 Recommendations

1. **Install PyTorch** for BitNet inference
2. **Install ultralytics** for YOLO object detection
3. **Install vosk** for offline speech recognition
4. **Connect physical sensors** (IMU, GPS, ultrasonic)
5. **Enable authentication** for production deployment
6. **Generate SSL certificates** for HTTPS
7. **Start NIS Protocol service** if needed

---

*Report generated by NeuroLinux System Audit*
