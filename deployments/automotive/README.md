# NIS Car - Automotive Deployment

Vehicle telemetry system for NeuroLinux, featuring OBD-II integration and real-time dashboard.

## Components

### 1. Telemetry Server (`telemetry_server.py`)
FastAPI WebSocket server that bridges OBD-II data to the dashboard.

**Endpoints:**
- `GET /health` - Health check
- `GET /api/telemetry` - Latest telemetry (REST)
- `GET /api/status` - System status
- `WS /ws/telemetry` - Real-time telemetry stream

**Features:**
- WebSocket broadcast to multiple clients
- Redis pub/sub integration
- Simulation mode when no data source

### 2. OBD-II Agent (`obd2_agent.py`)
Python agent that reads vehicle data via CAN bus and streams to Kafka/Redis.

**Supported Hardware:**
- Longan Serial CAN Module (UART → slcand)
- MCP2515 SPI CAN Controller
- ELM327 Bluetooth/USB adapters

**Supported PIDs:**
- Speed, RPM, Engine Load
- Coolant/Intake/Oil Temperature
- Throttle Position, MAF
- Fuel Level, Battery Voltage
- And more...

### 3. Dashboard (`dashboard/`)
React-based real-time telemetry dashboard with:
- Circular gauges (Speed, RPM, Temp, Fuel)
- Live charts (Speed/RPM history, Temperature)
- GPS map view with heading indicator
- System status monitoring
- DTC (Diagnostic Trouble Codes) display

### 4. GPS Agent (`gps_agent.py`)
Location tracking agent supporting:
- NMEA serial devices (NEO-M8N, etc.)
- gpsd daemon integration
- Redis location publishing
- Simulation mode for testing

### 5. Camera Agent (`camera_agent.py`)
Computer vision agent with:
- Lane detection (Canny + Hough)
- Object detection placeholder (YOLO ready)
- Sign recognition placeholder
- Dashcam recording to MP4

### 6. Voice Agent (`voice_agent.py`)
Hands-free voice control with:
- Wake word detection ("Hey NIS")
- Vosk offline speech recognition
- pyttsx3 text-to-speech responses
- Commands: navigation, media, climate, dashcam

## Quick Start

### On Raspberry Pi

```bash
# 1. Install dependencies
pip3 install -r requirements.txt

# 2. Start telemetry server (runs in simulation mode)
python3 telemetry_server.py &

# 3. Start dashboard
cd dashboard
npm install
npm run dev
# Access at http://NeuroLinux.local:3000

# 4. (Optional) Set up CAN interface when hardware ready
sudo ./setup-serial-can.sh

# 5. (Optional) Run OBD-II agent with real CAN data
CAN_INTERFACE=slcan0 python3 obd2_agent.py
```

### Using Docker

```bash
# Start full stack
docker-compose up -d

# Access dashboard at http://NeuroLinux.local:3000
# Telemetry API at http://NeuroLinux.local:8002
```

### Install as Services

```bash
# Install all NIS Car services
sudo ./install-services.sh

# Manage services
sudo systemctl start nis-car-*
sudo systemctl stop nis-car-*
sudo systemctl status nis-car-*

# View logs
journalctl -u nis-car-telemetry -f
```

### Environment Variables

```bash
export CAN_INTERFACE=slcan0          # CAN interface name
export KAFKA_BOOTSTRAP_SERVERS=localhost:9092
export REDIS_HOST=localhost
export REDIS_PORT=6379
export VEHICLE_ID=nis-car-001
```

## Hardware Setup

### Longan Serial CAN Module

```
Raspberry Pi 5          Longan CAN Module
─────────────────       ─────────────────
GPIO 14 (TX) ────────── RX
GPIO 15 (RX) ────────── TX
3.3V ────────────────── VCC (⚠️ Use level shifter for 5V!)
GND ─────────────────── GND

Longan CAN Module       OBD-II Port
─────────────────       ─────────────────
CAN_H ───────────────── Pin 6 (CAN High)
CAN_L ───────────────── Pin 14 (CAN Low)
```

⚠️ **IMPORTANT**: Use a logic level shifter (3.3V ↔ 5V) between Pi and Longan module!

### MCP2515 SPI Module

```
Raspberry Pi 5          MCP2515 Module
─────────────────       ─────────────────
GPIO 10 (MOSI) ──────── SI
GPIO 9 (MISO) ───────── SO
GPIO 11 (SCLK) ──────── SCK
GPIO 8 (CE0) ────────── CS
GPIO 25 ─────────────── INT
3.3V ────────────────── VCC
GND ─────────────────── GND
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        NIS Car                               │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────┐    ┌──────────────┐    ┌─────────────────┐   │
│  │ OBD-II   │───►│ CAN Module   │───►│ obd2_agent.py   │   │
│  │ Port     │    │ (Longan/MCP) │    │                 │   │
│  └──────────┘    └──────────────┘    └────────┬────────┘   │
│                                               │             │
│                                               ▼             │
│                         ┌─────────────────────────────────┐ │
│                         │         Kafka / Redis           │ │
│                         └─────────────────────────────────┘ │
│                                               │             │
│                                               ▼             │
│                         ┌─────────────────────────────────┐ │
│                         │      Dashboard (React)          │ │
│                         │      http://pi:3000             │ │
│                         └─────────────────────────────────┘ │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Telemetry Topics

### Kafka Topics
- `vehicle.telemetry` - Real-time telemetry data
- `vehicle.dtc` - Diagnostic trouble codes
- `vehicle.events` - Vehicle events (start, stop, etc.)

### Redis Keys
- `vehicle:{id}:telemetry` - Latest telemetry (TTL: 60s)
- `vehicle:{id}:dtc` - Active DTCs

## Development

### Running in Simulation Mode

If no CAN hardware is connected, the agent runs in simulation mode with mock data:

```bash
python3 obd2_agent.py
# Output: Running in simulation mode
```

### Dashboard Development

```bash
cd dashboard
npm install
npm run dev
# Open http://localhost:3000
```

## License

MIT License - Part of NeuroLinux Project
