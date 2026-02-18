---
name: system-monitor
description: >
  Monitor NeuroLinux system health: CPU, memory, temperature, disk, services,
  and connected hardware. Use when the user asks about system status, service
  health, device connections, or wants to restart services.
metadata:
  {
    "neurolinux": {
      "emoji": "📊",
      "category": "system",
      "requires": {},
      "os": ["linux"],
      "always": true
    }
  }
---

# System Monitor Skill

Always-available skill for monitoring NeuroLinux system health.

## Commands via `/agent/chat`

| Intent | Message |
|---|---|
| Full status | `system status` or `how are you` |
| List hardware | `list devices` or `what hardware is connected` |
| Service status | `service status` |
| Temperature | `temperature` or `how hot` |
| Memory | `memory usage` |
| Disk | `disk space` |
| Restart service | `restart core` / `restart agent` / `restart camera` |

## Direct API

```
GET /system
→ {
  "hostname": "NeuroLinux",
  "version": "0.7.0",
  "uptime": "up 2 hours",
  "ip": "192.168.1.163",
  "cpu_pct": 25.0,
  "mem_pct": 58.0,
  "mem_str": "1.1Gi/1.9Gi",
  "disk": "5.8G/14G (46%)",
  "temp": "59.8C",
  "xarm": {"detected": true, "port": "/dev/ttyUSB0"},
  "camera": {"detected": true, "count": 1},
  "services": {
    "neurolinux-agent": "active",
    "neurolinux-core": "active",
    "neurolinux-camera": "active",
    "neurohub-ui": "active",
    "redis-server": "active",
    "docker": "active"
  }
}
```

## Service Management

```
POST /system/restart
{ "service": "neurolinux-agent" | "neurolinux-core" | "neurohub-ui" | "redis-server" }
```

## Thresholds

- CPU > 85%: Warning
- Temp > 80°C: Warning (throttling may occur above 85°C)
- Disk > 85%: Warning
- Memory > 90%: Critical
