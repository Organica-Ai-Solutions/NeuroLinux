# Hiwonder xArm Setup Guide

Connect your Hiwonder xArm to NeuroLinux on Raspberry Pi 5.

> **As of v0.8.0** the xArm 1S is driven via **native USB HID** (no serial adapter needed). The legacy USB-to-TTL serial path below still works for the older xArm 1.6.

## Hardware

| Model | Interface | Port |
|---|---|---|
| **xArm 1S** (recommended) | Native USB HID — `VID=0x0483 PID=0x5750` | No `/dev/tty*` — driver opens HID directly |
| **xArm 1.6** (legacy) | USB-to-TTL serial | `/dev/ttyUSB0` or `/dev/ttyACM0` |

For the BOM, wiring diagram, and procurement links see [HARDWARE.md](../HARDWARE.md#tier-3--robot-arm-90).

## 1. Physical Connection

1. Connect xArm controller to Raspberry Pi via USB
2. Power on the xArm
3. Check that the device appears:
   ```bash
   ls -la /dev/ttyUSB*
   # or
   ls -la /dev/ttyACM*
   ```

## 2. Permissions

```bash
# Add user to dialout for serial access
sudo usermod -aG dialout $USER

# Or temporary:
sudo chmod 666 /dev/ttyUSB0
```

## 3. Verify Detection

NeuroLinux Core auto-detects xArm on startup:

```bash
# Check xArm status
curl http://localhost:8080/v4/xarm/status

# List serial ports
curl http://localhost:8080/v4/xarm/ports

# Devices (includes xArm when detected)
curl http://localhost:8080/v4/devices
```

## 4. Baud Rate

- **xArm 1S**: 115200 (default)
- **xArm 1.6**: 9600 or 115200 (check controller docs)

Set via environment if needed:
```bash
export XARM_BAUD=9600   # for xArm 1.6
export XARM_PORT=/dev/ttyUSB0
```

## 5. Cosmos Cookoff

With xArm connected, run the Cosmos demo:

```bash
cd demos
python cosmos_xarm_demo.py --dof 6
```

Or use the Cosmos Cookoff UI in the NeuroLinux dashboard.

## 6. Troubleshooting

| Issue | Fix |
|-------|-----|
| No `/dev/ttyUSB*` | Check USB cable, try another port |
| Permission denied | `sudo chmod 666 /dev/ttyUSB0` |
| No response from arm | Try baud 9600 for xArm 1.6 |
| Wrong port | Use `ls /dev/tty*` to find correct device |

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /v4/xarm/status` | Detection and connection status |
| `GET /v4/xarm/ports` | List of candidate serial ports |
| `GET /v4/devices` | All devices including xArm |
