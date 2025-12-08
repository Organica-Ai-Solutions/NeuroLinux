# NeuroLinux Production Enclosure Design

## Overview

This document specifies the production-ready enclosure design for NIS Car deployments, optimized for automotive environments.

## Requirements

### Environmental
- **Operating Temperature**: -20°C to +70°C
- **Storage Temperature**: -40°C to +85°C
- **Humidity**: 0-95% non-condensing
- **Vibration**: Automotive grade (ISO 16750-3)
- **IP Rating**: IP54 minimum (dust protected, splash resistant)

### Electrical
- **Input Voltage**: 9-32V DC (automotive 12V/24V compatible)
- **Power Consumption**: <25W typical, <40W peak
- **EMC**: Automotive EMC compliance (CISPR 25)
- **ESD Protection**: ±8kV contact, ±15kV air

### Mechanical
- **Dimensions**: 180mm x 120mm x 45mm (target)
- **Weight**: <500g
- **Mounting**: DIN rail or VESA 75mm compatible
- **Material**: Aluminum alloy (heat dissipation) + ABS housing

---

## Enclosure Design

### External View

```
┌─────────────────────────────────────────────────────────────┐
│  ○ ○ ○                    NIS CAR                      LED  │
│  PWR NET ACT              NeuroLinux                   ████ │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│    ┌─────────────────────────────────────────────────┐     │
│    │                                                 │     │
│    │              Ventilation Grille                 │     │
│    │                                                 │     │
│    └─────────────────────────────────────────────────┘     │
│                                                             │
└─────────────────────────────────────────────────────────────┘

Front Panel:
- 3x Status LEDs (Power, Network, Activity)
- Ventilation grille with dust filter
- Product branding
```

### Rear Panel

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  ┌────┐  ┌────┐  ┌────┐  ┌────┐  ┌────┐  ┌────────────┐   │
│  │PWR │  │ETH │  │USB │  │USB │  │CAN │  │   OBD-II   │   │
│  │12V │  │RJ45│  │ A  │  │ C  │  │DB9 │  │  (Direct)  │   │
│  └────┘  └────┘  └────┘  └────┘  └────┘  └────────────┘   │
│                                                             │
│  ┌────┐  ┌────┐  ┌────────────────────┐                    │
│  │GPS │  │4G  │  │    Expansion       │                    │
│  │SMA │  │SMA │  │    (GPIO/I2C)      │                    │
│  └────┘  └────┘  └────────────────────┘                    │
│                                                             │
└─────────────────────────────────────────────────────────────┘

Connectors:
- 12V DC barrel jack (5.5x2.1mm) with locking
- Gigabit Ethernet (RJ45, automotive rated)
- 2x USB-A 3.0 (camera, microphone)
- 1x USB-C (debug/programming)
- CAN bus (DB9 or terminal block)
- OBD-II direct connector option
- GPS antenna (SMA)
- 4G/LTE antenna (SMA)
- Expansion header (GPIO, I2C, SPI)
```

### Internal Layout

```
┌─────────────────────────────────────────────────────────────┐
│                                                             │
│  ┌───────────────────────┐  ┌─────────────────────────┐    │
│  │                       │  │                         │    │
│  │    Raspberry Pi 5     │  │    Power Management     │    │
│  │    (or Jetson)        │  │    Board (UPS HAT)      │    │
│  │                       │  │                         │    │
│  └───────────────────────┘  └─────────────────────────┘    │
│                                                             │
│  ┌───────────────────────┐  ┌─────────────────────────┐    │
│  │                       │  │                         │    │
│  │    CAN Interface      │  │    4G/LTE Modem         │    │
│  │    (MCP2515/Longan)   │  │    (Quectel EC25)       │    │
│  │                       │  │                         │    │
│  └───────────────────────┘  └─────────────────────────┘    │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │                   Heatsink / Thermal Pad            │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Bill of Materials (BOM)

### Core Components

| Component | Part Number | Qty | Notes |
|-----------|-------------|-----|-------|
| Raspberry Pi 5 (4GB) | SC1111 | 1 | Or 8GB variant |
| Active Cooler | SC1148 | 1 | Official Pi cooler |
| NVMe SSD 256GB | Various | 1 | For OS and data |
| UPS HAT (X728) | X728-V2.3 | 1 | Battery backup |
| 4G LTE Modem | EC25-AF | 1 | Quectel mini PCIe |
| CAN Interface | MCP2515 | 1 | SPI CAN controller |
| GPS Module | NEO-M8N | 1 | u-blox GNSS |

### Enclosure Parts

| Component | Specification | Qty | Notes |
|-----------|---------------|-----|-------|
| Aluminum Base | 180x120x3mm | 1 | 6061-T6, anodized |
| ABS Top Cover | Custom molded | 1 | UL94 V-0 rated |
| Thermal Pad | 2mm silicone | 1 | 6 W/mK |
| Dust Filter | IP54 mesh | 1 | Replaceable |
| Rubber Feet | M3 vibration | 4 | Automotive grade |
| Cable Glands | PG7/PG9 | 6 | IP68 rated |

### Connectors

| Connector | Type | Qty | Notes |
|-----------|------|-----|-------|
| DC Jack | 5.5x2.1mm locking | 1 | 5A rated |
| RJ45 | Shielded, automotive | 1 | Cat6 |
| USB-A | Panel mount | 2 | USB 3.0 |
| USB-C | Panel mount | 1 | Debug |
| DB9 | CAN bus | 1 | Optional |
| SMA | Antenna | 2 | GPS + LTE |
| OBD-II | 16-pin male | 1 | Optional direct |

---

## Thermal Design

### Heat Sources
- Raspberry Pi 5: ~8W under load
- LTE Modem: ~3W during transmission
- CAN Interface: ~0.5W
- Power regulation: ~2W loss

### Cooling Strategy
1. **Passive**: Aluminum base acts as heatsink
2. **Active**: Pi active cooler (PWM controlled)
3. **Thermal Interface**: 2mm thermal pad to base
4. **Airflow**: Ventilation grilles (front/rear)

### Thermal Simulation Results
- Ambient 25°C: CPU ~55°C (normal)
- Ambient 50°C: CPU ~75°C (throttling starts at 80°C)
- Ambient 70°C: CPU ~85°C (requires derating)

---

## Power Architecture

```
                    ┌─────────────────────────────────────┐
                    │         Power Management            │
                    │                                     │
 12V Vehicle ──────►│  ┌─────────┐    ┌─────────────┐   │
    Input           │  │ Input   │    │   UPS HAT   │   │
                    │  │ Filter  │───►│  (X728)     │   │
                    │  │ + TVS   │    │             │   │
                    │  └─────────┘    │  ┌───────┐  │   │
                    │                 │  │18650  │  │   │
                    │                 │  │Battery│  │   │
                    │                 │  └───────┘  │   │
                    │                 └──────┬──────┘   │
                    │                        │          │
                    │                   5V @ 5A        │
                    │                        │          │
                    │                        ▼          │
                    │              ┌─────────────────┐  │
                    │              │  Raspberry Pi   │  │
                    │              │  + Peripherals  │  │
                    │              └─────────────────┘  │
                    │                                   │
                    └───────────────────────────────────┘

Features:
- Wide input range: 9-32V DC
- Reverse polarity protection
- Transient suppression (automotive load dump)
- Battery backup: ~30 min runtime
- Graceful shutdown on power loss
- Ignition-controlled power (ACC wire)
```

---

## Mounting Options

### Option 1: Under-dash Mount
- VESA 75mm bracket
- Hidden installation
- Access to OBD-II port

### Option 2: DIN Rail Mount
- Standard 35mm DIN rail
- Industrial/fleet applications
- Easy service access

### Option 3: Trunk Mount
- Flat surface mounting
- 4x M4 threaded inserts
- Vibration dampening feet

---

## Wiring Diagram

```
                                    ┌─────────────────┐
                                    │   NIS CAR Box   │
                                    │                 │
    ┌─────────┐                     │  ┌───────────┐ │
    │ Vehicle │                     │  │           │ │
    │ Battery ├──────12V───────────►│  │  Power    │ │
    │  12V    │                     │  │  Input    │ │
    └─────────┘                     │  └───────────┘ │
                                    │                 │
    ┌─────────┐                     │  ┌───────────┐ │
    │ OBD-II  │                     │  │           │ │
    │  Port   ├──────CAN H/L───────►│  │   CAN     │ │
    │         │                     │  │  Input    │ │
    └─────────┘                     │  └───────────┘ │
                                    │                 │
    ┌─────────┐                     │  ┌───────────┐ │
    │ Dashcam │                     │  │           │ │
    │ Camera  ├──────USB────────────►│  │   USB    │ │
    │         │                     │  │  Ports    │ │
    └─────────┘                     │  └───────────┘ │
                                    │                 │
    ┌─────────┐                     │  ┌───────────┐ │
    │  GPS    │                     │  │           │ │
    │ Antenna ├──────SMA────────────►│  │   GPS    │ │
    │         │                     │  │  Input    │ │
    └─────────┘                     │  └───────────┘ │
                                    │                 │
    ┌─────────┐                     │  ┌───────────┐ │
    │  LTE    │                     │  │           │ │
    │ Antenna ├──────SMA────────────►│  │   LTE    │ │
    │         │                     │  │  Input    │ │
    └─────────┘                     │  └───────────┘ │
                                    │                 │
                                    └─────────────────┘
```

---

## Manufacturing Notes

### Enclosure Production
1. **Prototype**: 3D printed (SLS nylon)
2. **Low Volume (<100)**: CNC machined aluminum + injection molded ABS
3. **High Volume (>1000)**: Die-cast aluminum + injection molded ABS

### Assembly Process
1. Install thermal pad on aluminum base
2. Mount Raspberry Pi with standoffs
3. Connect UPS HAT
4. Install CAN interface board
5. Install LTE modem
6. Route antenna cables
7. Connect power harness
8. Install top cover
9. Apply product labels
10. Final QC test

### Quality Control
- Visual inspection
- Power-on test
- Network connectivity test
- CAN bus loopback test
- GPS acquisition test
- LTE registration test
- Thermal stress test (1 hour at 50°C)

---

## Certifications Required

### Automotive
- [ ] ISO 16750 (Environmental testing)
- [ ] CISPR 25 (EMC)
- [ ] ISO 11452 (Immunity)

### Safety
- [ ] CE Mark (Europe)
- [ ] FCC Part 15 (USA)
- [ ] IC (Canada)
- [ ] RoHS Compliant

### Wireless
- [ ] FCC ID (LTE modem)
- [ ] PTCRB (Carrier certification)

---

## Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | Dec 8, 2025 | Initial design specification |

---

## Contact

**Organica AI Solutions**  
Engineering Team  
hardware@neurolinux.io
