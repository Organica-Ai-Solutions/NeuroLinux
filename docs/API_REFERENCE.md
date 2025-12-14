# NeuroLinux API Reference

Complete API documentation for all NeuroLinux edge services.

## Services Overview

| Service | Port | Description |
|---------|------|-------------|
| BitNet | 8001 | LLM inference (llama.cpp) |
| Federation | 8002 | mDNS discovery & P2P mesh |
| Voice | 8003 | Speech recognition (Vosk) |
| Vision | 8004 | Camera & YOLO detection |

---

## BitNet Service (Port 8001)

Local LLM inference using llama.cpp with TinyLlama.

### Endpoints

#### `GET /health`
Health check.

**Response:**
```json
{
  "status": "healthy",
  "service": "bitnet",
  "model_loaded": true,
  "backend": "llama_cpp"
}
```

#### `GET /status`
Get service status and model info.

**Response:**
```json
{
  "model_loaded": true,
  "model_name": "tinyllama-1.1b-chat-v1.0.Q2_K.gguf",
  "backend": "llama_cpp",
  "inference_count": 42,
  "last_inference": "2025-12-13T22:30:00Z"
}
```

#### `POST /generate`
Generate text from prompt.

**Request:**
```json
{
  "prompt": "What is artificial intelligence?",
  "max_tokens": 100,
  "temperature": 0.7
}
```

**Response:**
```json
{
  "response": "Artificial intelligence is...",
  "tokens_generated": 85,
  "inference_time_ms": 5400
}
```

---

## Federation Service (Port 8002)

mDNS device discovery and P2P mesh networking.

### Discovery Endpoints

#### `GET /health`
Health check.

#### `GET /status`
Get federation status.

**Response:**
```json
{
  "running": true,
  "local_node": {
    "node_id": "NeuroLinux",
    "address": "192.168.1.162",
    "port": 8002,
    "capabilities": ["llm", "camera", "compute"]
  },
  "discovered_nodes": 3
}
```

#### `POST /start`
Start federation service.

#### `POST /stop`
Stop federation service.

#### `GET /nodes`
List all discovered nodes.

**Response:**
```json
[
  {
    "node_id": "pi-kitchen",
    "name": "Kitchen Pi",
    "address": "192.168.1.163",
    "port": 8002,
    "capabilities": ["llm", "camera"],
    "status": "online"
  }
]
```

#### `GET /nodes/{node_id}`
Get specific node details.

#### `GET /nodes/capability/{capability}`
Get nodes with specific capability (e.g., `llm`, `camera`, `can`).

### P2P Messaging

#### `POST /p2p/broadcast`
Broadcast message to all mesh nodes.

**Request:**
```json
{
  "topic": "alert",
  "payload": {"message": "Motion detected"},
  "ttl": 3
}
```

#### `POST /p2p/send/{target_node}`
Send direct message to specific node.

**Query Parameters:**
- `topic`: Message topic
- `payload`: JSON payload

#### `POST /p2p/ping/{target_node}`
Ping a node and measure latency.

**Response:**
```json
{
  "status": "success",
  "target": "pi-kitchen",
  "latency_ms": 12.5
}
```

#### `GET /p2p/peers`
List connected peers.

#### `GET /mesh/topology`
Get full mesh network topology.

### Task Distribution

#### `POST /task`
Submit task for distributed execution.

**Request:**
```json
{
  "task_type": "llm",
  "payload": {"prompt": "Hello", "max_tokens": 50},
  "target_node": null
}
```

**Response:**
```json
{
  "task_id": "abc123",
  "status": "completed",
  "result": {"response": "..."},
  "executed_by": "pi-kitchen"
}
```

---

## Voice Service (Port 8003)

Offline speech recognition with Vosk.

### Endpoints

#### `GET /health`
Health check.

#### `GET /status`
Get voice service status.

**Response:**
```json
{
  "running": true,
  "listening": true,
  "wake_word_active": false,
  "wake_word": "hey neuro",
  "model_loaded": true,
  "commands_processed": 15
}
```

#### `POST /start`
Start voice recognition.

#### `POST /stop`
Stop voice recognition.

#### `POST /command`
Process text command (as if spoken).

**Request:**
```json
{
  "text": "what time is it"
}
```

**Response:**
```json
{
  "input": "what time is it",
  "response": "The time is 10:30 PM",
  "timestamp": "2025-12-13T22:30:00Z"
}
```

#### `GET /commands`
List available voice commands.

**Response:**
```json
{
  "wake_word": "hey neuro",
  "commands": ["status", "help", "stop listening", "what time is it", "system info", "ask"]
}
```

#### `GET /history`
Get command history.

**Query Parameters:**
- `limit`: Number of entries (default: 10)

#### `WebSocket /ws`
Real-time voice recognition results.

**Messages:**
```json
{"type": "recognition", "text": "hello world", "confidence": 0.95}
{"type": "response", "text": "Hi there!"}
```

---

## Vision Service (Port 8004)

Camera and YOLO object detection.

### Endpoints

#### `GET /health`
Health check.

#### `GET /status`
Get vision service status.

**Response:**
```json
{
  "running": true,
  "camera_open": true,
  "yolo_loaded": true,
  "fps": 28.5,
  "total_frames": 1250,
  "total_detections": 89,
  "motion_enabled": true,
  "motion_detected": false
}
```

#### `POST /start`
Start vision service.

**Query Parameters:**
- `enable_yolo`: Enable YOLO detection (default: true)

#### `POST /stop`
Stop vision service.

#### `GET /snapshot`
Get current frame as JPEG image.

**Query Parameters:**
- `detect`: Draw detection boxes (default: false)

**Response:** `image/jpeg`

#### `GET /snapshot/base64`
Get current frame as base64.

**Response:**
```json
{
  "frame_id": 1250,
  "timestamp": "2025-12-13T22:30:00Z",
  "image_base64": "/9j/4AAQ...",
  "detections": [
    {"class_name": "person", "confidence": 0.92, "bbox": [100, 50, 300, 400]}
  ]
}
```

#### `GET /detections`
Get latest detections.

#### `POST /detect`
Run detection on current frame.

**Response:**
```json
{
  "frame_id": 1251,
  "inference_time_ms": 125.5,
  "detections": [
    {"class_name": "person", "confidence": 0.92, "bbox": [100, 50, 300, 400], "class_id": 0}
  ]
}
```

#### `POST /motion/enable`
Enable motion detection.

#### `POST /motion/disable`
Disable motion detection.

#### `GET /motion`
Get motion detection status.

#### `GET /stream`
MJPEG video stream.

**Response:** `multipart/x-mixed-replace; boundary=frame`

#### `WebSocket /ws`
Real-time detection results.

**Messages:**
```json
{
  "type": "frame",
  "frame_id": 1252,
  "fps": 28.5,
  "detections": [...],
  "motion_detected": true
}
```

---

## NIS Hub Device Discovery API

Device discovery and access control (runs on NIS Hub).

### Discovery

#### `GET /devices/discovery/status`
Get discovery service status.

#### `POST /devices/discovery/start`
Start mDNS discovery.

#### `POST /devices/discovery/stop`
Stop discovery.

#### `GET /devices/`
List discovered devices.

**Query Parameters:**
- `user_id`: Filter by user access

#### `GET /devices/{device_id}`
Get device details.

#### `GET /devices/{device_id}/health`
Check device health.

### Access Control

#### `POST /devices/{device_id}/claim`
Claim ownership of unclaimed device.

**Request:**
```json
{
  "user_id": "user123"
}
```

#### `POST /devices/{device_id}/access/grant`
Grant access to device.

**Request:**
```json
{
  "owner_id": "user123",
  "target_user_id": "user456",
  "access_level": "control"
}
```

**Access Levels:**
- `none` - No access
- `view` - Read-only
- `control` - Send commands
- `admin` - Full control
- `owner` - Manage access

#### `POST /devices/{device_id}/access/revoke`
Revoke user access.

#### `POST /devices/{device_id}/access/request`
Request access to device.

#### `GET /devices/access/requests`
List pending access requests.

#### `POST /devices/access/requests/{request_id}/approve`
Approve access request.

#### `POST /devices/access/requests/{request_id}/deny`
Deny access request.

### Commands

#### `POST /devices/{device_id}/command`
Send command to device.

**Request:**
```json
{
  "user_id": "user123",
  "command": "ping",
  "params": {}
}
```

---

## Quick Start

### Start All Services on Pi

```bash
# Start services
cd /opt/neurolinux
python3 bitnet_service.py &      # Port 8001
python3 federation_service.py &  # Port 8002
python3 voice_service.py &       # Port 8003
python3 vision_service.py &      # Port 8004
```

### Test Endpoints

```bash
# Health checks
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health

# Generate text
curl -X POST http://localhost:8001/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Hello", "max_tokens": 50}'

# Get mesh topology
curl http://localhost:8002/mesh/topology

# Process voice command
curl -X POST http://localhost:8003/command \
  -H "Content-Type: application/json" \
  -d '{"text": "what time is it"}'

# Get camera snapshot
curl http://localhost:8004/snapshot -o snapshot.jpg
```

---

## WebSocket Connections

All services support WebSocket for real-time updates:

```javascript
// Voice recognition
const voiceWs = new WebSocket('ws://neurolinux.local:8003/ws');
voiceWs.onmessage = (e) => console.log(JSON.parse(e.data));

// Vision detections
const visionWs = new WebSocket('ws://neurolinux.local:8004/ws');
visionWs.onmessage = (e) => console.log(JSON.parse(e.data));
```

---

*NeuroLinux v0.5.0-alpha - Edge AI Runtime*
