# NeuroLinux Ubuntu 24.04 — Flash & First Boot Guide

## What you get
- Ubuntu 24.04 LTS for Raspberry Pi 5
- NeuroLinux Agent pre-installed (port 8085)
- xArm HID + serial drivers baked in
- Cosmos Cookoff pipeline ready
- Auto-setup on first boot (pip install, services, hardware detect)

---

## Step 1 — Build the image (run on Linux / WSL2 / H100)

```bash
cd /path/to/NeuroLinux
sudo bash build_ubuntu_image.sh
# Output: neurolinux-ubuntu-24.04-pi5.img.xz (~1.5GB)
```

---

## Step 2 — Flash to SD card

### Option A: Raspberry Pi Imager (easiest, Windows/Mac/Linux)
1. Download [Raspberry Pi Imager](https://www.raspberrypi.com/software/)
2. Choose OS → **Use custom image** → select `neurolinux-ubuntu-24.04-pi5.img.xz`
3. Choose Storage → your SD card (32GB+)
4. Click **Write**

### Option B: dd (Linux/WSL2)
```bash
xzcat neurolinux-ubuntu-24.04-pi5.img.xz | sudo dd of=/dev/sdX bs=4M status=progress
sync
```

---

## Step 3 — WiFi setup (BEFORE removing SD card)

After flashing, the SD card has a `bootfs` partition visible in Windows Explorer.

Create a file called `neurolinux-wifi.txt` in the `bootfs` partition root:

```
WIFI_SSID=YourNetworkName
WIFI_PSK=YourPassword
```

The first-boot script reads this and connects automatically.

---

## Step 4 — First boot

1. Insert SD card into Pi 5
2. Connect xArm USB cable + power on xArm
3. Power on Pi
4. Wait ~3-5 minutes for first-boot setup (pip install runs)
5. Watch progress: connect monitor or SSH after ~60s

```bash
# SSH in (once Pi gets IP)
ssh pi@neurolinux-pi.local
# Password: neurolinux

# Watch first-boot log
journalctl -u neurolinux-firstboot -f

# Check agent
curl http://neurolinux-pi.local:8085/health
```

---

## Step 5 — Start NIS + tunnel on your PC (REQUIRED for Cosmos)

**Terminal 1** — keep running:
```powershell
powershell -ExecutionPolicy Bypass -File C:\Users\DiegoTorres\Desktop\NIS_Protocol\start_tunnel.ps1
```

**Terminal 2** — NIS should already be running (PID on port 8000):
```powershell
netstat -ano | findstr ":8000"
# If not running:
cd C:\Users\DiegoTorres\Desktop\NIS_Protocol
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

---

## Step 6 — Test everything

```powershell
cd C:\Users\DiegoTorres\Desktop\NIS_Protocol

# Full arm test (home, ready, wave, pick, cosmos→arm)
python test_arm_now.py

# Or with explicit IP if .local doesn't resolve
python test_arm_now.py --ip 192.168.1.X
```

---

## Architecture

```
Pi (Ubuntu 24.04, :8085)
  ↓ NIS_PROTOCOL_URL=http://192.168.1.160:8000
Your PC (NIS Protocol :8000)
  ↓ SSH tunnel (start_tunnel.ps1)
H100 Cosmos (:8100 Reason2 / :8200 Predict2.5 / :8300 Transfer2.5)
```

---

## Credentials

| Service | User | Password |
|---------|------|----------|
| Pi SSH | `pi` | `neurolinux` |
| Pi sudo | `pi` | `neurolinux` (NOPASSWD) |
| Dashboard | — | http://neurolinux-pi.local:8085 |

---

## Troubleshooting

**Agent not starting:**
```bash
journalctl -u neurolinux-agent -n 50
# Check venv exists:
ls /opt/neurolinux/venv/bin/python3
```

**xArm not detected:**
```bash
ls /dev/hidraw* /dev/ttyUSB* /dev/ttyACM*
# Re-run deploy if needed:
python deploy_pi.py --ip <pi-ip> --skip-pip
```

**NIS unreachable from Pi:**
```bash
# On Pi:
curl http://192.168.1.160:8000/health
# If fails: check PC firewall allows port 8000
# Windows: netsh advfirewall firewall add rule name="NIS" dir=in action=allow protocol=TCP localport=8000
```
