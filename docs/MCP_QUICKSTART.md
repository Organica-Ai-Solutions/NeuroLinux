# NeuroLinux MCP Quick Start

Control your NeuroLinux robot directly from VS Code using GitHub Copilot or other MCP-compatible AI assistants.

## Setup

### 1. Configure VS Code MCP Server

Add to `~/.vscode/mcp-servers.json`:

```json
{
  "mcpServers": {
    "neurolinux": {
      "url": "http://neurolinux.local:8090"
    }
  }
}
```

Or for local development:

```json
{
  "mcpServers": {
    "neurolinux": {
      "url": "http://localhost:8090"
    }
  }
}
```

### 2. Verify Connection

```bash
curl http://neurolinux.local:8090/health
# {"status":"healthy","server":"neurolinux-mcp","version":"2.0.0","tools":14}
```

## Usage with Copilot

Once configured, you can ask Copilot to control your robot:

### Sensor Commands
- "Get the robot status"
- "What are the current IMU readings?"
- "Show me the GPS location"
- "Get all sensor data"

### Movement Commands
- "Move the robot forward"
- "Turn left for 1 second"
- "Set motors to 100, 100"
- "Stop the robot"

### Arm Control
- "Move the shoulder joint to 90 degrees"
- "Open the gripper"
- "Close the gripper"

### Actions
- "Make the robot wave"
- "Do a dance"
- "Nod the robot"

### AI & Voice
- "Make the robot say hello"
- "Chat with the AI about the weather"
- "Detect objects in the camera"

### Safety
- "Emergency stop!"
- "Reset the emergency stop"
- "Check safety status"

## Available MCP Tools

| Tool | Description |
|------|-------------|
| `get_status` | Get robot health status |
| `get_imu` | Get IMU sensor data |
| `get_gps` | Get GPS location |
| `get_all_sensors` | Get all sensors |
| `set_motors` | Control motors (-255 to 255) |
| `stop_motors` | Stop all motors |
| `move_arm` | Move arm joint |
| `set_gripper` | Open/close gripper |
| `emergency_stop` | Emergency stop |
| `reset_estop` | Reset emergency stop |
| `chat` | Chat with AI |
| `speak` | Text to speech |
| `detect_objects` | Vision detection |
| `execute_action` | Run predefined action |

## CLI Usage

The NeuroLinux CLI provides direct command-line control:

```bash
# Status
neurolinux status
neurolinux sensors
neurolinux imu
neurolinux gps

# Movement
neurolinux motor 100 100      # Set motor speeds
neurolinux stop               # Stop motors
neurolinux forward --speed 100 --duration 2
neurolinux left --duration 0.5

# Arm
neurolinux arm shoulder 90
neurolinux gripper open

# Actions
neurolinux action wave
neurolinux action dance

# AI
neurolinux speak "Hello world"
neurolinux chat "What time is it?"

# Safety
neurolinux estop
neurolinux reset
neurolinux safety

# Monitoring
neurolinux monitor            # Real-time sensor display
```

## WebSocket Sensor Streaming

Connect to `ws://neurolinux.local:8090/ws/sensors` for real-time sensor data at 10Hz.

```javascript
const ws = new WebSocket('ws://neurolinux.local:8090/ws/sensors');
ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  console.log('IMU:', data.imu);
  console.log('GPS:', data.gps);
};
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/mcp/initialize` | POST | Initialize MCP connection |
| `/mcp/tools` | GET | List available tools |
| `/mcp/tools/call` | POST | Call a tool |
| `/actions` | GET | List predefined actions |
| `/ws/sensors` | WS | Real-time sensor stream |

## Example: Tool Call

```bash
curl -X POST http://neurolinux.local:8090/mcp/tools/call \
  -H "Content-Type: application/json" \
  -d '{"tool": "get_imu", "arguments": {}}'
```

Response:
```json
{
  "success": true,
  "result": {
    "accel": {"x": 0.01, "y": -0.02, "z": 9.81},
    "gyro": {"x": 0.1, "y": -0.1, "z": 0.0},
    "temperature": 32.5
  }
}
```

## Predefined Actions

| Action | Description |
|--------|-------------|
| `wave` | Wave arm back and forth |
| `nod` | Nod motion |
| `dance` | Spin left and right |

## Troubleshooting

### MCP Server Not Responding
```bash
ssh pi@neurolinux.local
sudo systemctl status neurolinux-mcp
sudo systemctl restart neurolinux-mcp
```

### Core Service Issues
```bash
sudo systemctl restart neurolinux-core
curl http://localhost:8080/health
```

### Check All Services
```bash
for port in 8080 8090 8002 8003 8004; do
  echo -n "Port $port: "
  curl -s --max-time 2 http://localhost:$port/health | head -c 50
  echo
done
```
