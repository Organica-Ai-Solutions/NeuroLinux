# LTE Agent Documentation

4G/LTE connectivity for cloud synchronization.

## Overview

The LTE Agent manages cellular connectivity for remote vehicle monitoring. It handles modem control, offline message queuing, and cloud synchronization with the NIS Hub.

**File:** `deployments/automotive/lte_agent.py`  
**Port:** 8008  

## Features

- ModemManager integration (mmcli)
- Automatic connection management
- Offline message queue (persistent)
- Cloud sync with NIS Hub
- Exponential backoff reconnection
- Signal strength monitoring

## Architecture

```text
┌─────────────────────────────────────────────────────────────┐
│                       LTE Agent                              │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────┐    ┌─────────────────────────────┐    │
│  │  Modem Manager  │    │      Connection Manager     │    │
│  │                 │    │                             │    │
│  │  - mmcli        │    │  - Auto-connect             │    │
│  │  - Signal       │    │  - Reconnect backoff        │    │
│  │  - APN config   │    │  - Health monitoring        │    │
│  └────────┬────────┘    └──────────────┬──────────────┘    │
│           │                            │                    │
│           └────────────┬───────────────┘                    │
│                        │                                    │
│           ┌────────────▼────────────┐                       │
│           │     Offline Queue       │                       │
│           │   (JSON file backed)    │                       │
│           └────────────┬────────────┘                       │
│                        │                                    │
│           ┌────────────▼────────────┐                       │
│           │      Cloud Sync         │                       │
│           │                         │                       │
│           │  - Push telemetry       │                       │
│           │  - Batch messages       │                       │
│           │  - Pull commands        │                       │
│           └────────────┬────────────┘                       │
│                        │                                    │
│                        ▼                                    │
│              ┌─────────────────┐                            │
│              │    NIS Hub      │                            │
│              │    (Cloud)      │                            │
│              └─────────────────┘                            │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

## API Endpoints

### Health Check

```http
GET /health
```

**Response:**

```json
{
  "status": "healthy",
  "service": "lte_agent"
}
```

### Connection Status

```http
GET /status
```

**Response:**

```json
{
  "connected": true,
  "signal_strength": -67,
  "signal_quality": 75,
  "operator": "T-Mobile",
  "technology": "LTE",
  "ip_address": "10.0.0.100",
  "queue_size": 0,
  "last_sync": "2025-12-08T16:30:00Z"
}
```

### Force Sync

```http
POST /sync
```

**Response:**

```json
{
  "status": "synced",
  "messages_sent": 15,
  "commands_received": 2
}
```

### Queue Message

```http
POST /queue
Content-Type: application/json
```

**Request:**

```json
{
  "type": "telemetry",
  "data": {
    "speed": 45.5,
    "rpm": 2500
  }
}
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `NIS_HUB_URL` | `https://hub.neurolinux.io` | Cloud hub URL |
| `NIS_HUB_API_KEY` | - | API key for authentication |
| `NIS_DEVICE_ID` | auto | Device identifier |
| `LTE_APN` | `internet` | Carrier APN |
| `OFFLINE_QUEUE_FILE` | `/var/lib/neurolinux/offline_queue.json` | Queue file path |
| `SYNC_INTERVAL` | `30` | Sync interval (seconds) |

### Systemd Service

```ini
[Unit]
Description=NIS Car LTE Connectivity Agent
After=network.target ModemManager.service
Wants=ModemManager.service

[Service]
Type=simple
User=root
ExecStart=/usr/bin/python3 /opt/neurolinux/automotive/lte_agent.py
Restart=always
RestartSec=10
Environment=NIS_HUB_URL=https://hub.neurolinux.io
EnvironmentFile=-/etc/neurolinux/lte.env

[Install]
WantedBy=multi-user.target
```

## Modem Setup

### Supported Modems

| Modem | Interface | Notes |
|-------|-----------|-------|
| Quectel EC25 | USB | Recommended |
| SIMCom SIM7600 | USB | Good coverage |
| Huawei E3372 | USB | Budget option |

### ModemManager Commands

```bash
# List modems
mmcli -L

# Get modem status
mmcli -m 0

# Get signal strength
mmcli -m 0 --signal-get

# Connect
mmcli -m 0 --simple-connect="apn=internet"

# Disconnect
mmcli -m 0 --simple-disconnect
```

### APN Configuration

Common APNs:

| Carrier | APN |
|---------|-----|
| T-Mobile | `fast.t-mobile.com` |
| AT&T | `broadband` |
| Verizon | `vzwinternet` |

## Offline Queue

### Queue Format

```json
{
  "messages": [
    {
      "id": "msg-001",
      "timestamp": "2025-12-08T16:30:00Z",
      "type": "telemetry",
      "data": {"speed": 45.5, "rpm": 2500},
      "retries": 0
    }
  ]
}
```

### Queue Management

```python
# Add to queue
queue.add({
    "type": "telemetry",
    "data": telemetry_data
})

# Process queue (on reconnect)
await queue.flush()
```

## Cloud Sync

### Push Telemetry

```python
async def push_telemetry(self, data: Dict):
    await self.session.post(
        f"{self.hub_url}/api/v1/devices/{self.device_id}/telemetry",
        json=data,
        headers={"Authorization": f"Bearer {self.api_key}"}
    )
```

### Batch Messages

```python
async def sync_batch(self, messages: List[Dict]):
    await self.session.post(
        f"{self.hub_url}/api/v1/devices/{self.device_id}/batch",
        json={"messages": messages}
    )
```

### Pull Commands

```python
async def pull_commands(self) -> List[Dict]:
    response = await self.session.get(
        f"{self.hub_url}/api/v1/devices/{self.device_id}/commands"
    )
    return response.json()["commands"]
```

## Integration

### With Telemetry Server

```python
# Telemetry server pushes to LTE agent
async def on_telemetry(data):
    await lte_agent.queue_message({
        "type": "telemetry",
        "data": data
    })
```

### With Redis

```python
# Subscribe to telemetry channel
pubsub = redis.pubsub()
pubsub.subscribe("neurolinux:telemetry")

for message in pubsub.listen():
    await lte_agent.queue_message(message["data"])
```

## Error Handling

### Connection Loss

```python
async def on_disconnect(self):
    logger.warning("Connection lost, queuing messages")
    self.connected = False
    
    # Start reconnection with backoff
    await self.reconnect_with_backoff()
```

### Reconnection Backoff

```python
async def reconnect_with_backoff(self):
    delay = 5
    max_delay = 300
    
    while not self.connected:
        try:
            await self.connect()
            await self.flush_queue()
            break
        except Exception:
            await asyncio.sleep(delay)
            delay = min(delay * 2, max_delay)
```

## Monitoring

### Signal Strength

```bash
# Check signal
mmcli -m 0 --signal-get

# Output:
# Signal quality: 75% (recent)
# RSSI: -67 dBm
# RSRP: -95 dBm
# RSRQ: -10 dB
```

### Data Usage

```bash
# Check data usage (if supported)
mmcli -m 0 --command="AT+QGDCNT?"
```

## Troubleshooting

### Modem Not Detected

```bash
# Check USB devices
lsusb

# Check ModemManager
systemctl status ModemManager

# Restart ModemManager
sudo systemctl restart ModemManager
```

### Connection Fails

```bash
# Check APN
mmcli -m 0 --simple-connect="apn=YOUR_APN"

# Check SIM
mmcli -m 0 | grep "state"

# Check signal
mmcli -m 0 --signal-get
```

### Queue Growing

```bash
# Check queue file
cat /var/lib/neurolinux/offline_queue.json | jq '.messages | length'

# Force sync
curl -X POST http://localhost:8008/sync
```

## Related

- [Fleet Manager](fleet-manager.md)
- [Predictive Maintenance](predictive-maintenance.md)
- [Mobile App](../guides/mobile-app.md)
