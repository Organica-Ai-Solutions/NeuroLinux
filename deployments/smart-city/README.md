# NeuroLinux Smart City Deployment

Deploy NIS Protocol AI agents on smart city edge nodes.

## Use Cases

| Application | Sensors | Agents |
|-------------|---------|--------|
| **Traffic Management** | Cameras, Radar | Vehicle detection, flow optimization |
| **Street Lighting** | Light sensors, Motion | Adaptive brightness, energy saving |
| **Parking** | Ultrasonic, Camera | Spot detection, guidance |
| **Air Quality** | PM2.5, CO2, NO2 | Monitoring, alerts |
| **Waste Management** | Fill sensors | Route optimization |
| **Public Safety** | Cameras, Audio | Anomaly detection |

## Hardware Options

### Edge Node (~$200)
- Raspberry Pi 5 (8GB)
- PoE HAT (power over ethernet)
- Industrial enclosure (IP65)
- Environmental sensors
- Optional: Camera module

### Gateway Node (~$500)
- Jetson Orin Nano
- Multiple camera inputs
- 4G/5G modem
- GPS module
- Industrial enclosure

## Quick Start

```bash
# 1. Flash NeuroLinux
./build-neurolinux.sh --machine raspberrypi5 --profile smart-city

# 2. Deploy smart city agents
neuroctl deploy city-stack

# 3. Configure sensors
neuroctl config sensors

# 4. Connect to city network
neuroctl mesh join city-network
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    City Control Center                   │
│                       (NIS-HUB)                          │
└─────────────────────────┬───────────────────────────────┘
                          │ LoRaWAN / 5G / Fiber
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
┌───────▼───────┐ ┌───────▼───────┐ ┌───────▼───────┐
│  Traffic      │ │  Lighting     │ │  Environment  │
│  Node         │ │  Node         │ │  Node         │
├───────────────┤ ├───────────────┤ ├───────────────┤
│  NeuroLinux   │ │  NeuroLinux   │ │  NeuroLinux   │
│  Pi 5 + Cam   │ │  Pi 5 + Relay │ │  Pi 5 + Sens  │
└───────────────┘ └───────────────┘ └───────────────┘
        │                 │                 │
        └─────────────────┴─────────────────┘
                    Mesh Network
```

## Included Agents

1. **traffic_agent.py** - Vehicle detection, counting, flow analysis
2. **lighting_agent.py** - Adaptive street lighting control
3. **environment_agent.py** - Air quality, weather monitoring
4. **parking_agent.py** - Spot detection, availability
5. **anomaly_agent.py** - Unusual event detection

## Sensor Integration

### Traffic Monitoring

```yaml
# /etc/neurolinux/traffic.yaml
traffic:
  camera:
    device: /dev/video0
    resolution: 1920x1080
    fps: 15
    
  detection:
    model: yolov8n
    classes: [car, truck, bus, motorcycle, bicycle, person]
    confidence: 0.5
    
  counting:
    lines:
      - name: northbound
        points: [[100, 500], [700, 500]]
      - name: southbound
        points: [[100, 600], [700, 600]]
        
  output:
    mqtt_topic: city/traffic/intersection_01
    interval: 60  # seconds
```

### Environmental Sensors

| Sensor | Interface | Measurement |
|--------|-----------|-------------|
| BME280 | I2C | Temperature, Humidity, Pressure |
| SDS011 | UART | PM2.5, PM10 |
| MH-Z19 | UART | CO2 |
| MICS-6814 | ADC | NO2, CO, NH3 |

```yaml
# /etc/neurolinux/environment.yaml
environment:
  sensors:
    - type: bme280
      address: 0x76
      interval: 60
      
    - type: sds011
      port: /dev/ttyUSB0
      interval: 300
      
    - type: mhz19
      port: /dev/ttyUSB1
      interval: 60
      
  thresholds:
    pm25:
      warning: 35
      critical: 55
    co2:
      warning: 1000
      critical: 2000
      
  output:
    mqtt_topic: city/environment/node_01
```

### Street Lighting

```yaml
# /etc/neurolinux/lighting.yaml
lighting:
  zones:
    - id: zone_01
      lights: [1, 2, 3, 4, 5]
      schedule:
        sunset_offset: -30  # minutes before sunset
        sunrise_offset: 30  # minutes after sunrise
        
  motion:
    sensor_pin: 17
    timeout: 300  # seconds
    
  adaptive:
    enabled: true
    min_brightness: 30  # percent
    max_brightness: 100
    
  control:
    type: pwm  # or: relay, dali
    pins: [12, 13, 18, 19]
```

## Communication

### MQTT Topics

```
city/
├── traffic/
│   ├── intersection_01/count
│   ├── intersection_01/flow
│   └── intersection_01/incidents
├── environment/
│   ├── node_01/air_quality
│   ├── node_01/weather
│   └── node_01/alerts
├── lighting/
│   ├── zone_01/status
│   └── zone_01/energy
└── parking/
    ├── lot_01/availability
    └── lot_01/guidance
```

### LoRaWAN Integration

```yaml
# /etc/neurolinux/lorawan.yaml
lorawan:
  enabled: true
  frequency: EU868  # or: US915, AS923
  
  gateway:
    host: lorawan.city.local
    port: 1700
    
  device:
    dev_eui: "0000000000000001"
    app_eui: "0000000000000001"
    app_key: "00000000000000000000000000000001"
```

## Example: Traffic Counting

```python
from neurolinux.city import TrafficAgent

async def traffic_monitoring():
    agent = TrafficAgent()
    await agent.start()
    
    # Define counting lines
    agent.add_counting_line(
        name="northbound",
        start=(100, 500),
        end=(700, 500)
    )
    
    # Start counting
    while True:
        counts = await agent.get_counts(interval=60)
        
        print(f"Vehicles (last minute):")
        print(f"  Cars: {counts['car']}")
        print(f"  Trucks: {counts['truck']}")
        print(f"  Bikes: {counts['bicycle']}")
        
        # Publish to city network
        await agent.publish_counts(counts)
        
        await asyncio.sleep(60)
```

## Example: Adaptive Lighting

```python
from neurolinux.city import LightingAgent

async def adaptive_lighting():
    agent = LightingAgent()
    await agent.start()
    
    while True:
        # Check ambient light
        ambient = await agent.read_light_sensor()
        
        # Check motion
        motion = await agent.detect_motion()
        
        # Calculate brightness
        if ambient < 100:  # Dark
            if motion:
                brightness = 100
            else:
                brightness = 30
        else:
            brightness = 0
            
        # Set lights
        await agent.set_brightness(brightness)
        
        await asyncio.sleep(1)
```

## Dashboard Integration

The smart city nodes integrate with NeuroHub dashboard:

- Real-time traffic flow visualization
- Air quality heatmaps
- Energy consumption graphs
- Alert management
- Historical analytics

## Security

- **Encrypted communication** - TLS for all connections
- **Authentication** - Certificate-based node auth
- **Firewall** - Only required ports open
- **Updates** - Signed OTA updates
- **Audit logging** - All actions logged

## Deployment Checklist

### Hardware
- [ ] Industrial enclosure rated for environment
- [ ] PoE or solar power
- [ ] Surge protection
- [ ] Proper mounting

### Network
- [ ] Static IP or DHCP reservation
- [ ] Firewall rules configured
- [ ] VPN to city network
- [ ] Backup connectivity (4G)

### Software
- [ ] NeuroLinux image verified
- [ ] Agents configured
- [ ] MQTT broker connected
- [ ] Alerts configured
- [ ] Monitoring enabled

### Compliance
- [ ] Privacy assessment (cameras)
- [ ] Data retention policy
- [ ] GDPR compliance (if applicable)
- [ ] Local regulations checked
