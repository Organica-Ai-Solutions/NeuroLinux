# NeuroLinux API Reference

> Complete API documentation for NeuroLinux Core (port 8080) and NIS Protocol (port 8000)

**Version**: 0.5.0 | **Last Updated**: December 2025

## Base URLs

| Service | URL | Description |
|---------|-----|-------------|
| NeuroLinux Core | `http://neurolinux.local:8080` | System control, hardware, AgenticOS |
| NIS Protocol | `http://neurolinux.local:8000` | AI/LLM, agents, consciousness |

---

## Command Safety Levels

All API endpoints are classified by safety level:

| Level | Icon | Description | Examples |
|-------|------|-------------|----------|
| **Safe** | 🟢 | Read-only, no side effects | `GET /health`, `GET /v4/system/metrics` |
| **Privileged** | 🟡 | Mutates state, logged | `POST /v4/nis/chat?message=restart%20docker` |
| **Hardware-Critical** | 🔴 | Direct hardware control | `POST /v4/can/send`, `POST /v4/robotics/command` |

See [SAFETY.md](SAFETY.md) for detailed security documentation.

---

## NeuroLinux Core API (Port 8080)

### Health & Status

#### GET /health
Health check endpoint.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-12-13T00:00:00.000000",
  "can_connected": false,
  "camera_detected": true
}
```

#### GET /v4/system/metrics
Get real-time system metrics.

**Response:**
```json
{
  "cpu_usage": 15.2,
  "memory_usage": 64.8,
  "disk_usage": 66.0,
  "temperature": 52.3,
  "uptime": 3600,
  "can_connected": false,
  "camera_detected": true,
  "active_agents": 4,
  "total_agents": 5,
  "active_devices": 1,
  "total_devices": 1
}
```

---

### Agentic AI (AgenticOS)

#### POST /v4/nis/chat
Execute natural language commands via AgenticOS.

**Query Parameters:**
- `message` (required): Natural language command

**Example:**
```bash
curl -X POST 'http://neurolinux.local:8080/v4/nis/chat?message=system%20status'
```

**Response:**
```json
{
  "action": "system_status",
  "success": true,
  "response": "System Status:\n• CPU: 15.2%\n• Memory: 64.8%\n• Disk: 66.0%\n• Temperature: 52.3°C\n• Uptime: 1h 0m\n• Active Agents: 4/5",
  "data": { ... }
}
```

**Supported Commands:**

| Command | Example | Description |
|---------|---------|-------------|
| System Status | "system status", "how is the system" | Get CPU, memory, disk, temp |
| List Services | "list services", "what's running" | Show systemd and Docker services |
| Restart Service | "restart docker" | Restart a systemd service |
| Stop Service | "stop neurohub-ui" | Stop a service |
| Start Service | "start docker" | Start a service |
| CPU Usage | "cpu usage", "how is cpu" | Get CPU percentage |
| Memory Usage | "memory usage", "ram usage" | Get memory percentage |
| Disk Usage | "disk usage", "storage" | Get disk percentage |
| Temperature | "temperature", "how hot" | Get CPU temperature |
| List Agents | "list agents", "show agents" | List AI agents |
| Run Command | "run command df -h" | Execute shell command |
| CAN Connect | "connect to can" | Connect to CAN bus |
| CAN Disconnect | "disconnect from can" | Disconnect from CAN |
| Camera Snapshot | "take a snapshot" | Capture camera image |
| Reboot | "reboot", "restart system" | Reboot the Pi |
| Shutdown | "shutdown", "power off" | Shutdown the Pi |
| Help | "help", "what can you do" | Show available commands |

For commands not matching these patterns, AgenticOS forwards to NIS Protocol's LLM for intelligent responses.

---

### Dashboard

#### GET /v4/dashboard/complete
Get complete dashboard data.

**Response:**
```json
{
  "system": { ... },
  "agents": [ ... ],
  "devices": [ ... ],
  "recentActivity": [ ... ]
}
```

#### GET /v4/agents
List all AI agents.

**Response:**
```json
[
  {
    "id": "can-1",
    "name": "CAN Bus Agent",
    "type": "hardware",
    "status": "idle",
    "lastActive": "2025-12-13T00:00:00.000000",
    "metrics": { "messages": 0, "port": "/dev/ttyACM0" }
  },
  ...
]
```

---

### CAN Bus

#### GET /v4/can/status
Get CAN bus connection status.

**Response:**
```json
{
  "connected": false,
  "interface": "arduino",
  "port": "/dev/ttyACM0",
  "bitrate": 500000,
  "messages_sent": 0,
  "messages_received": 0
}
```

#### POST /v4/can/connect
Connect to CAN bus.

#### POST /v4/can/disconnect
Disconnect from CAN bus.

#### POST /v4/can/send
Send a CAN message.

**Query Parameters:**
- `msg_id`: CAN message ID (hex or decimal)
- `data`: Data bytes (hex string)

**Example:**
```bash
curl -X POST 'http://neurolinux.local:8080/v4/can/send?msg_id=256&data=01020304'
```

---

### Camera

#### GET /v4/camera/status
Get camera status.

**Response:**
```json
{
  "detected": true,
  "model": "Pi Camera 3 (IMX708)",
  "streaming": false
}
```

#### POST /v4/camera/snapshot
Capture a snapshot.

**Response:**
```json
{
  "success": true,
  "path": "/tmp/snapshot_20251213_000000.jpg"
}
```

---

### OTA Updates

#### GET /v4/ota/status
Get OTA system status.

**Response:**
```json
{
  "current_version": {
    "neurolinux": "0.5.0-alpha",
    "nis-protocol": "4.0.1",
    "neurohub-ui": "1.0.0"
  },
  "update_server": "https://updates.neurolinux.ai",
  "components": ["neurolinux-core", "neurohub-ui", "nis-protocol", "neurolinux-panel"],
  "backups": []
}
```

#### GET /v4/ota/check
Check for available updates.

#### POST /v4/ota/backup/{component}
Backup a component before updating.

#### GET /v4/ota/backups
List available backups.

---

## NIS Protocol API (Port 8000)

### Health

#### GET /health
NIS Protocol health check.

**Response:**
```json
{
  "status": "healthy",
  "version": "4.0.1",
  "provider": ["anthropic"],
  "model": ["claude-sonnet-4-20250514"],
  "real_ai": ["anthropic"],
  "modular_routes": 23
}
```

### Chat

#### POST /chat/simple
Simple chat with LLM.

**Request Body:**
```json
{
  "message": "What is quantum computing?",
  "user_id": "anonymous"
}
```

**Response:**
```json
{
  "response": "Quantum computing is...",
  "status": "success",
  "provider": "anthropic",
  "model": "claude-sonnet-4-20250514",
  "tokens_used": 150,
  "real_ai": true
}
```

### Vision

#### POST /vision/analyze
Analyze an image with AI.

### Voice

#### POST /voice/transcribe
Transcribe audio to text.

#### POST /voice/synthesize
Synthesize text to speech.

### Research

#### POST /research/deep
Perform deep research on a topic.

### Robotics

#### GET /robotics/capabilities
Get robotics capabilities.

### Consciousness

#### GET /v4/consciousness/status
Get consciousness pipeline status.

---

## Error Handling

All endpoints return errors in this format:

```json
{
  "error": "Error message",
  "detail": "Detailed error description"
}
```

HTTP Status Codes:
- `200` - Success
- `400` - Bad Request
- `404` - Not Found
- `500` - Internal Server Error

---

## Authentication

Currently, NeuroLinux APIs do not require authentication for local network access. For production deployments, configure API keys via environment variables.

---

## Rate Limiting

No rate limiting is enforced by default. NIS Protocol LLM calls are subject to provider rate limits.
