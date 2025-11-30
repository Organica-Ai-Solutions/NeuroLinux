# NeuroLinux Drone Deployment

Deploy NIS Protocol v4.0 AI agents on autonomous drones with full CAN Bus integration.

## 🆕 NIS Protocol v4.0 CAN Bus Integration

NeuroLinux now integrates with NIS Protocol's production-grade CAN Bus system:

- **DroneCAN/UAVCAN** - Standard drone protocol
- **CANopen** - Industrial robotics
- **J1939** - Vehicle systems
- **NIS Custom Protocol** - AI/Consciousness messaging

### CAN Bus Features

- 400Hz motor control loop
- Extended Kalman Filter state estimation
- Multi-sensor fusion (IMU, GPS, Baro, Mag)
- Priority-based message handling
- Watchdog and health monitoring

## Supported Hardware

| Component | Recommended | Budget |
|-----------|-------------|--------|
| **Compute** | Raspberry Pi 5 (8GB) | Pi 5 (4GB) |
| **Flight Controller** | Pixhawk 6C | Pixhawk 4 Mini |
| **CAN Interface** | UAVCAN Node | CANable |
| **GPS** | Here3 | BN-880 |
| **Frame** | S500 Quadcopter | F450 |
| **Motors** | 2216 920KV | 2212 920KV |
| **ESC** | 30A BLHeli_32 (CAN) | 30A PWM |
| **Battery** | 4S 5000mAh | 3S 3000mAh |
| **Camera** | Pi Camera 3 | Pi Camera 2 |

**Total Cost**: $400-800 (excluding Pi)

## Quick Start

```bash
# 1. Flash NeuroLinux to SD card
./build-neurolinux.sh --machine raspberrypi5 --profile drone

# 2. Boot and connect
ssh neuro@neurolinux.local

# 3. Deploy drone agents
neuroctl deploy drone-stack

# 4. Connect to flight controller
neuroctl mavlink connect /dev/ttyAMA0
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Ground Station                         │
│                   (NIS-HUB)                              │
└─────────────────────────┬───────────────────────────────┘
                          │ Telemetry (915MHz/2.4GHz)
                          │
┌─────────────────────────▼───────────────────────────────┐
│                    NeuroLinux                            │
│                  (Raspberry Pi 5)                        │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │   Flight    │  │   Vision    │  │   Swarm     │     │
│  │   Agent     │  │   Agent     │  │   Agent     │     │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘     │
│         │                │                │             │
│  ┌──────▼────────────────▼────────────────▼──────┐     │
│  │              NIS Protocol v4.0                │     │
│  │         (Agent Coordination Layer)            │     │
│  └──────────────────────┬────────────────────────┘     │
│                         │                               │
│  ┌──────────────────────▼────────────────────────┐     │
│  │              NeuroKernel                       │     │
│  │         (Real-time Scheduler)                 │     │
│  └──────────────────────┬────────────────────────┘     │
└─────────────────────────┼───────────────────────────────┘
                          │ MAVLink (UART)
┌─────────────────────────▼───────────────────────────────┐
│                  Flight Controller                       │
│                  (PX4 / ArduPilot)                       │
├─────────────────────────────────────────────────────────┤
│  GPS  │  IMU  │  Barometer  │  Compass  │  ESCs/Motors │
└─────────────────────────────────────────────────────────┘
```

## Included Agents

1. **flight_agent.py** - MAVLink interface, flight commands
2. **vision_agent.py** - Object detection, tracking
3. **navigation_agent.py** - Path planning, obstacle avoidance
4. **swarm_agent.py** - Multi-drone coordination
5. **safety_agent.py** - Geofencing, emergency procedures

## Wiring

### Pi 5 to Pixhawk

| Pi 5 Pin | Pixhawk Port | Function |
|----------|--------------|----------|
| GPIO 14 (TXD) | TELEM2 RX | MAVLink TX |
| GPIO 15 (RXD) | TELEM2 TX | MAVLink RX |
| GND | TELEM2 GND | Ground |

### Camera

- Use CSI ribbon cable to Pi Camera port
- Or USB for external cameras

## Configuration

Edit `/etc/neurolinux/drone.yaml`:

```yaml
drone:
  type: quadcopter
  frame: x  # x, +, h
  
mavlink:
  port: /dev/ttyAMA0
  baud: 921600
  system_id: 1
  
safety:
  geofence:
    enabled: true
    radius: 100  # meters
    max_altitude: 50  # meters
  failsafe:
    low_battery: return_to_home
    lost_link: land
    
vision:
  camera: /dev/video0
  resolution: 640x480
  fps: 30
  model: yolov8n  # nano model for Pi
```

## Flight Modes

| Mode | Description | Agent Control |
|------|-------------|---------------|
| **MANUAL** | RC control only | None |
| **STABILIZE** | Attitude hold | None |
| **LOITER** | Position hold | Partial |
| **AUTO** | Waypoint mission | Full |
| **GUIDED** | NIS Protocol control | Full |

## Example: Autonomous Survey

```python
from neurolinux.drone import DroneAgent

async def survey_mission():
    drone = DroneAgent()
    
    # Arm and takeoff
    await drone.arm()
    await drone.takeoff(altitude=20)
    
    # Survey pattern
    waypoints = [
        (47.397742, 8.545594, 20),
        (47.397842, 8.545594, 20),
        (47.397842, 8.545694, 20),
        (47.397742, 8.545694, 20),
    ]
    
    for lat, lon, alt in waypoints:
        await drone.goto(lat, lon, alt)
        await drone.capture_image()
    
    # Return and land
    await drone.return_to_home()
    await drone.land()
```

## Safety Checklist

- [ ] Battery fully charged
- [ ] Props secure and undamaged
- [ ] GPS lock (>8 satellites)
- [ ] Compass calibrated
- [ ] Geofence configured
- [ ] Failsafes tested
- [ ] Weather acceptable
- [ ] Airspace cleared
