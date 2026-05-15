# Hiwonder xArm Setup

Connect a Hiwonder xArm to NeuroLinux on a Raspberry Pi 5.

> **Two driver paths exist.** Pick the one for your arm:
> - **xArm 1S** (recommended, the one v0.8.0 ships against) → **native USB HID**, no serial adapter, jump to [Section A](#a-xarm-1s--usb-hid-default)
> - **xArm 1.6** (older) → **USB-to-TTL serial**, jump to [Section B](#b-xarm-16--legacy-serial)

For the bill-of-materials, wiring diagram, and where to buy the arm, see [HARDWARE.md → Tier 3](../HARDWARE.md#tier-3--robot-arm-90).

---

## A. xArm 1S — USB HID (default)

The v0.8.0 driver in `drivers/xarm_hid.py` opens the controller's HID interface directly. No `/dev/ttyUSB*`, no `dialout` group, no baud rate.

| Property | Value |
|---|---|
| **VID / PID** | `0x0483` / `0x5750` |
| **Device node** | `/dev/hidraw*` (auto-detected) |
| **Servos** | 6 (servo IDs 1–6, range 0–1000) |
| **Driver** | `drivers/xarm_hid.py` + `drivers/hiwonder_xarm.py` wrapper |

### 1. Wire it up

1. Plug the xArm controller's USB cable into any USB-A port on the Pi.
2. Connect the bundled 12V/3A barrel PSU to the arm (the arm cannot run on Pi USB power).
3. Power on the arm. The status LED on the controller should be solid.

### 2. Verify the Pi sees the HID device

```bash
# Listed by hidraw node
ls -la /dev/hidraw*

# Confirm VID/PID match
lsusb | grep -i "0483:5750"

# udev rule for non-root access (already in the v0.8.0 image)
cat /etc/udev/rules.d/99-xarm-hid.rules 2>/dev/null
# Expected:
# SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="5750", MODE="0666"
```

If the udev rule is missing on a hand-flashed system, drop it in and `sudo udevadm control --reload-rules && sudo udevadm trigger`.

### 3. Confirm the agent picked it up

```bash
# Pi agent — runs on port 8085
curl http://neurolinux.local:8085/arm/status

# Expected: {"connected": true, "servo_count": 6, "positions": {...}}

# Read current hardware positions
curl http://neurolinux.local:8085/arm/read_hw_positions
```

If `connected` is `false`, see [Troubleshooting](#troubleshooting) below.

### 4. Send your first move

```bash
# Go to the home position (named preset)
curl -X POST http://neurolinux.local:8085/arm/named/home

# Move servo 1 (base rotation) to 700 in 1s
curl -X POST http://neurolinux.local:8085/arm/move \
  -H "Content-Type: application/json" \
  -d '{"servo_id": 1, "position": 700, "duration_ms": 1000}'

# Move all 6 servos at once
curl -X POST http://neurolinux.local:8085/arm/group_move \
  -H "Content-Type: application/json" \
  -d '{"positions": {"1":100,"2":500,"3":310,"4":870,"5":680,"6":500}, "duration_ms": 1500}'

# Open / close gripper
curl -X POST http://neurolinux.local:8085/arm/gripper/open
curl -X POST http://neurolinux.local:8085/arm/gripper/close
```

### 5. Run the Cosmos Cookoff demo

```bash
# Full embodiment loop: camera → reasoner → physics check → arm execution
ssh neurolinux@neurolinux.local
cd /opt/neurolinux
python demos/cosmos_xarm_demo.py --dof 6
```

Or open the Cookoff panel in the dashboard at `http://neurolinux.local:3000`.

---

## B. xArm 1.6 — legacy serial

Older Hiwonder xArm 1.6 controllers expose USB-to-TTL serial instead of HID.

| Property | Value |
|---|---|
| **Device** | `/dev/ttyUSB0` or `/dev/ttyACM0` |
| **Baud** | 9600 or 115200 (check controller sticker) |
| **Driver** | the same `hiwonder_xarm.py` wrapper, with serial backend |

### Setup

```bash
# 1. Check for the device
ls -la /dev/ttyUSB* /dev/ttyACM*

# 2. Permissions (one-time)
sudo usermod -aG dialout $USER
# log out / back in, then verify with `groups`

# 3. Tell the agent where it is
export XARM_PORT=/dev/ttyUSB0
export XARM_BAUD=9600          # 1.6 controllers often use 9600
sudo systemctl restart neurolinux-agent
```

### NeuroHub API (port 8080)

The legacy v4 endpoints are unchanged for xArm 1.6:

```bash
curl http://neurolinux.local:3000/v4/xarm/status
curl http://neurolinux.local:3000/v4/xarm/ports     # list candidate serial ports
curl http://neurolinux.local:3000/v4/devices
```

---

## Pi Agent API Reference (port 8085)

All endpoints work identically for HID and serial backends — only the driver underneath changes.

| Method | Path | Body / Notes |
|---|---|---|
| `GET` | `/arm/status` | `{connected, servo_count, positions}` |
| `GET` | `/arm/read_hw_positions` | Current servo positions read from hardware |
| `POST` | `/arm/move` | `{servo_id, position, duration_ms}` |
| `POST` | `/arm/group_move` | `{positions: {"1":500,...}, duration_ms}` |
| `POST` | `/arm/named/{name}` | Named preset: `home`, `ready`, `pick_table`, `place_bin` |
| `POST` | `/arm/gripper/open` | — |
| `POST` | `/arm/gripper/close` | — |
| `POST` | `/arm/wave` | Built-in greeting motion |
| `POST` | `/arm/stop` | Emergency stop |
| `POST` | `/arm/save_touch_pose` | `{name}` — save current HW pose as named preset |
| `GET` | `/arm/touch_poses` | List saved touch poses |
| `POST` | `/arm/pick_and_place` | Run full pick-place sequence |
| `POST` | `/arm/action_group/{group_id}/run` | Run a recorded sequence |
| `POST` | `/arm/raw_hid` | Send raw HID frame (debugging) |

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `/arm/status` returns `connected: false` (HID) | udev rule missing / permission denied on `/dev/hidraw*` | Add `99-xarm-hid.rules` (see Section A.2) and reload |
| `/arm/status` returns `connected: false` (HID) | Wrong VID/PID — clone arm? | Run `lsusb` and update `XARM_VID` / `XARM_PID` env or `drivers/xarm_hid.py` |
| Arm jitters or won't reach commanded position | PSU undervolt — Pi 27W not enough under arm load | Use a dedicated 12V/3A PSU for the arm, not the Pi |
| Gripper drops the object | Default GRIP servo 1 = 500 too loose | Set GRIP = 700 (see `cookoff.py` `GRIP` constant) |
| Serial: no `/dev/ttyUSB*` (1.6) | Cable or controller firmware | Try `lsusb` to confirm USB enumeration; swap cable |
| Serial: permission denied (1.6) | User not in `dialout` | `sudo usermod -aG dialout $USER` and re-login |
| Serial: no response | Wrong baud | Try `XARM_BAUD=9600` (1.6 default) or `115200` (1S) |

---

## Calibration

The pick-and-place demo needs hand-eye calibration before it'll hit a target reliably. See `_calibration/calib_photos/` for reference poses and `_calibration/_recal_interactive.py` for the calibration workflow.

Calibration produces a `~/.neurolinux/calibration.json` that the agent loads on boot. Reset with:

```bash
curl -X POST http://neurolinux.local:8085/arm/load_calibration \
  -H "Content-Type: application/json" \
  -d '{"reset": true}'
```
