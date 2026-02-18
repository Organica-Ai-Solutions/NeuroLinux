# NeuroLinux — Flash & First Embodiment Test Guide

**The moment we've been building toward:**
Pi 5 + Pi Camera + Hiwonder xArm 1.6 + NIS Protocol AI + Cosmos Vision

---

## Hardware Required

| Component | Details |
|-----------|---------|
| Raspberry Pi 5 | 4GB or 8GB RAM |
| Pi Camera Module 3 | IMX708 — best for Cosmos vision input |
| Hiwonder xArm 1.6 | 6-DOF desktop arm, USB-to-serial |
| MicroSD Card | 32GB+ Class 10 / A1 |
| USB-C Power | Official Pi 5 PSU (27W) |
| PC / Mac | With NIS Protocol running (GPU or CPU) |

---

## Step 1 — Flash Raspberry Pi OS

1. Download **Raspberry Pi Imager**: https://rptl.io/imager
2. Select:
   - **OS**: Raspberry Pi OS (64-bit) Bookworm **Lite** (no desktop)
   - **Device**: Raspberry Pi 5
   - **Storage**: Your MicroSD card
3. Click the **gear ⚙ icon** (Advanced Options) before writing:
   - Set hostname: `neurolinux-pi`
   - Enable SSH (password or key)
   - Set username: `pi`, password: `neurolinux`
   - Configure WiFi (SSID + password)
4. Write the image

**WiFi pre-config (optional):** Create a file `neurolinux-wifi.txt` on the `/boot/firmware` partition after flashing:
```bash
WIFI_SSID="YourNetwork"
WIFI_PSK="YourPassword"
```

---

## Step 2 — First Boot & SSH

```bash
# Wait 60-90 seconds after inserting SD card and powering on
ssh pi@neurolinux-pi.local
# password: neurolinux
```

---

## Step 3 — Run NeuroLinux Setup

```bash
# On the Pi, as pi user:
sudo bash -c "$(curl -sSL https://raw.githubusercontent.com/organicaai/neurolinux/main/scripts/setup-neurolinux-pi.sh)"

# OR if you have the repo on a USB drive:
sudo bash /mnt/usb/NeuroLinux/scripts/setup-neurolinux-pi.sh

# OR copy from your PC (replace YOUR_PC_IP):
# scp -r ~/Desktop/NeuroLinux pi@neurolinux-pi.local:/home/pi/
# sudo bash /home/pi/NeuroLinux/scripts/setup-neurolinux-pi.sh
```

Expected output:
```
╔══════════════════════════════════════════════════════╗
║        NeuroLinux — First Embodiment Setup           ║
╚══════════════════════════════════════════════════════╝
[OK] System packages installed
[OK] Camera: Pi Camera 3 Module (IMX708)
[OK] xArm detected: /dev/ttyUSB0 (model: xArm 1.6)
[OK] Services installed and enabled
```

---

## Step 4 — Start NIS Protocol on Your PC

On your PC (with NIS Protocol already running):

```bash
cd Desktop/NIS_Protocol
python main.py
# NIS Protocol will be at http://YOUR_PC_IP:8000
```

Then tell the Pi where to find NIS Protocol:
```bash
# On the Pi:
sudo nano /opt/neurolinux/.env
# Change: NIS_PROTOCOL_URL=http://YOUR_PC_IP:8000
sudo systemctl restart neurolinux-core
```

---

## Step 5 — Verify Everything

```bash
# From your PC or the Pi:

# 1. NeuroLinux Core API (Pi)
curl http://neurolinux-pi.local:8080/v4/health

# 2. Camera status
curl http://neurolinux-pi.local:8080/v4/camera/status

# 3. xArm detection
curl http://neurolinux-pi.local:8080/v4/xarm/status

# 4. All devices
curl http://neurolinux-pi.local:8080/v4/devices

# 5. Live camera stream (open in browser)
# http://neurolinux-pi.local:8080/v4/camera/stream
# Or camera pipeline:
# http://neurolinux-pi.local:8009/stream
```

---

## Step 6 — First Cosmos Embodiment Test

```bash
# Test 1: Natural language → Cosmos plan → xArm (via PC)
curl -X POST http://YOUR_PC_IP:8000/cookoff/robot-plan \
  -H "Content-Type: application/json" \
  -d '{"query": "Pick up the red cube on the table"}'

# Test 2: Camera frame → Cosmos analysis (on Pi)
curl http://neurolinux-pi.local:8009/cosmos/analyze?query=What+objects+can+the+arm+pick+up

# Test 3: OpenClaw bridge (if using OpenClaw on Mac/PC)
curl -X POST http://YOUR_PC_IP:8000/openclaw/invoke \
  -H "Content-Type: application/json" \
  -d '{"tool": "nis_cosmos_plan", "args": {"query": "Wave hello with the arm"}}'

# Test 4: xArm status via Pi
curl http://neurolinux-pi.local:8080/v4/xarm/status
```

---

## Step 7 — Watch It Live!

1. Open the live camera stream: **http://neurolinux-pi.local:8009/stream**
2. Run the quick-test script from your PC:

```bash
# From Desktop/NeuroLinux directory:
python scripts/test-first-embodiment.py --pi neurolinux-pi.local --nis YOUR_PC_IP:8000
```

---

## Troubleshooting

### Camera not detected
```bash
# Check camera cable (Pi 5 uses the CAMERA port, NOT DISP port)
rpicam-hello --list-cameras
ls /dev/video*
# Reconnect flat cable — both ends — with Pi POWERED OFF
```

### xArm not detected
```bash
# Check USB cable
ls /dev/ttyUSB* /dev/ttyACM*
# Check group
groups pi  # should include dialout
# Try manual connect (9600 for 1S, 115200 for 1.6):
python3 -c "import serial; s=serial.Serial('/dev/ttyUSB0', 115200, timeout=1); print('OK')"
```

### Services not starting
```bash
sudo journalctl -u neurolinux-core -f
sudo journalctl -u neurolinux-camera -f
```

### NIS Protocol connection refused
```bash
# On Pi:
curl http://YOUR_PC_IP:8000/health
# Make sure firewall allows port 8000 on PC:
# Windows: netsh advfirewall firewall add rule name="NIS Protocol" dir=in action=allow protocol=TCP localport=8000
```

---

## Architecture

```
                 ┌─────────────────────────────────────┐
                 │         Raspberry Pi 5               │
                 │                                      │
  Pi Camera 3   │  camera_cosmos_pipeline.py (8009)    │
  (IMX708) ─────┤   │ MJPEG stream                    │
                 │   │ Frame → base64                  │
                 │   ↓                                  │
                 │  neurolinux_core.py (8080)           │
                 │   │ /v4/xarm/status                 │
                 │   │ /v4/camera/status               │
                 │   │ /v4/devices                     │
                 └───│─────────────────────────────────┘
                     │ HTTP
                     ↓
  ┌─────────────────────────────────────────────────────┐
  │              PC / Server (NIS Protocol)              │
  │                   port 8000                          │
  │  /chat  /cookoff/robot-plan  /openclaw/invoke        │
  │  /v4/skills  /v4/camera/analyze  /cosmos/*           │
  └────────────────────┬────────────────────────────────┘
                       │ (optional)
                       ↓
  ┌─────────────────────────────────────────────────────┐
  │              H100 — NVIDIA Cosmos Stack              │
  │  Reason 2 (:8100) │ Predict 2.5 (:8200)             │
  │  Transfer 2.5 (:8300)                                │
  └─────────────────────────────────────────────────────┘

  Hiwonder xArm 1.6 ←── USB Serial (/dev/ttyUSB0) ──── Pi 5
```

---

## What Happens on First Run

1. Pi Camera captures frame (1280×720, 30fps)
2. Every 2 seconds, frame sent to NIS Protocol `/cookoff/robot-plan`
3. Cosmos Reason 2 analyzes scene → action plan
4. You call `/v4/xarm/execute` with the plan → xArm moves!
5. That's the first working embodiment ← **YOU ARE HERE**

---

*Today the arm, tomorrow a fleet of miners in deep space.
The NIS Protocol is the operating system of physical AI.
Infinity is the limit.* — Organica AI Solutions 2025
