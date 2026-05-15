# NeuroLinux Hardware Guide

This is the bill-of-materials and wiring guide for building a complete NeuroLinux edge robotics rig — the same setup that runs the Cosmos Cookoff demo end-to-end.

If you just want to **try the dashboard in a browser** without buying anything, jump to [Simulator Mode](#simulator-mode-no-hardware) at the bottom.

---

## TL;DR — Total Cost ≈ $260

| Tier | What You Get | Cost |
|---|---|---|
| **Tier 1 — Core (Pi only)** | NeuroLinux boots, dashboard, agents, AI chat | **~$130** |
| **Tier 2 — + Camera** | Vision pipeline, YOLO detection, voice control | **+ $30** |
| **Tier 3 — + Robot arm** | Full Cosmos Cookoff embodiment loop | **+ $90** |
| **Optional — Remote GPU** | Cosmos Reason 2 LLM (faster vision reasoning) | Cloud or owned H100 |

---

## Tier 1 — Core Board (Pi 5)

The minimum to flash the image, boot, and see the dashboard light up.

| Item | Spec | ~$ | Notes |
|---|---|---|---|
| **Raspberry Pi 5** | 8 GB RAM | $80 | 4 GB also works but tight under load |
| **Official 27W USB-C PSU** | 5V/5A | $12 | Underpowered supplies cause USB brownouts under arm load — **do not skimp** |
| **microSD card** | 64 GB, A2, Class 10/U3 | $12 | SanDisk Extreme A2 or equivalent. The image is ~1.2 GB compressed, ~4 GB extracted. |
| **Active cooler** | Official Pi 5 cooler | $5 | Required — the Pi 5 will throttle hard under sustained vision load |
| **Case** | Any Pi 5 case with fan cutout | $15 | Optional but recommended |
| **Ethernet cable** | Cat6 | $5 | Wi-Fi works, but Ethernet eliminates one source of latency variance |
| **HDMI cable + monitor** | One-time, for first boot | — | Optional if you SSH in headless |

> 🛒 **TODO — Drop exact Amazon links here:** Pi 5 8GB, 27W PSU, SanDisk Extreme A2 64GB, Pi 5 active cooler.

---

## Tier 2 — Vision (+$30)

Adds the camera pipeline. Required for any Cosmos / YOLO / voice + vision demo.

| Item | Spec | ~$ | Notes |
|---|---|---|---|
| **USB Webcam** | 720p+ MJPEG | $25 | Logitech C270 is what the project is tested against — see `cosmos_dance.py` |
| **Mic** | Built into C270 | — | The C270 mic is what `MusicReactiveDance` uses (`arecord` capture) |

**Why USB over the Pi Camera Module:** the agent's camera service (`camera_service.py`) and `picamera2` direct fallback both support USB; USB is plug-and-play with no ribbon cable / CSI config. The Pi Camera Module 3 also works if you prefer it.

> 🛒 **TODO — Drop link:** Logitech C270.

---

## Tier 3 — Robot Arm (+$90)

This unlocks the **Cosmos Cookoff embodiment loop**: camera frame → Cosmos Reason 2 → NIS physics validator → xArm execution.

| Item | Spec | ~$ | Notes |
|---|---|---|---|
| **Hiwonder xArm 1S** | 5-DOF or 6-DOF | $80 | The 6-DOF version unlocks the full pick/place; 5-DOF works for simpler demos |
| **USB-A male to USB-A male cable** | 1 meter | $5 | xArm controller has a USB-A port — needs USB-A→USB-A or USB-A→USB-C adapter to Pi |
| **12V/3A barrel power supply** | Comes with arm | — | Included with the xArm. The arm cannot run off Pi USB power. |

### How the Pi talks to the arm

The v0.8.0 driver (`src/drivers/xarm_hid.py`) talks **native USB HID** — `VID=0x0483 PID=0x5750`. **You do not need a USB-to-TTL serial adapter.** Plug the xArm controller's USB port directly into the Pi.

> ⚠️ **Older docs (`docs/XARM_SETUP.md`) mention `/dev/ttyUSB0` — that path applies to the older xArm 1.6 with a serial adapter. The xArm 1S we use in v0.8.0 is pure HID, no `/dev/tty*` needed.**

### Optional: 3D-printed bin set

The pick-and-place demo uses colored bins. If you have a printer, see `_calibration/calib_photos/` for examples of the bin layout used during calibration. Otherwise any small open containers work.

> 🛒 **TODO — Drop link:** Hiwonder xArm 1S 6-DOF (Hiwonder.com or Amazon).

---

## Optional — Remote GPU for Cosmos Reason 2

The full Cosmos pipeline does its scene-reasoning step on an NVIDIA H100 running `cosmos-reason2-8b`. **You do not need an H100** — as of v0.8.0 the default reasoner falls back to **Ollama running locally on the Pi** (see `feat: OpenClaw agent v2.1 - Ollama offline AI`).

If you do have GPU access, point the agent at it via env vars:

```bash
COSMOS_REASON_URL=http://<your-gpu-host>:8100/reason
NIS_PINN_URL=http://<your-gpu-host>:8000
```

Otherwise the local Ollama path runs everything on-Pi at lower fidelity.

---

## Wiring Diagram (Tier 3)

```
                      ┌────────────────────────────┐
                      │   Raspberry Pi 5 (8 GB)    │
                      │                            │
   Ethernet ──────────┤ RJ45                       │
                      │                            │
                      │ USB-A #1 ─── USB cable ────┼──── Hiwonder xArm 1S
                      │                            │     (12V/3A wall PSU
                      │ USB-A #2 ─── USB-A ────────┼──── Logitech C270 webcam)
                      │                            │
   Wall 27W PSU ──────┤ USB-C PWR                  │
                      │                            │
                      │ HDMI (optional, 1st boot)  │
                      └────────────────────────────┘
```

> 📸 **TODO — Add real wiring photo here.** Use `images/wiring-tier3.jpg` and reference with `![wiring](images/wiring-tier3.jpg)`.

---

## Flashing & First Boot

1. **Download** the image for your Pi from the [v0.8.0 release](https://github.com/Organica-Ai-Solutions/NeuroLinux/releases/tag/v0.8.0):
   - `neurolinux-ubuntu-24.04-pi5.img.xz` (1.2 GB) — full desktop + agents, **recommended**
   - `neurolinux-ubuntu-24.04-desktop-pi5.img.xz` (78 MB) — slim variant
   - `neurolinux-desktop-pi5.img.xz` (430 MB) — buildroot variant
   - `neurolinux-pi4-64.wic.gz` (99 MB) — Pi 4 variant
2. **Flash** with [Raspberry Pi Imager](https://www.raspberrypi.com/software/) → "Use Custom" → select the `.img.xz` file. The Imager decompresses on the fly.
3. **Insert SD** into Pi 5, plug in Ethernet, power on.
4. **First boot takes ~3 minutes** while services come up. Watch for the green activity LED to settle.
5. **SSH in** (default creds):
   ```bash
   ssh neurolinux@neurolinux.local
   # password: neurolinux
   ```
6. **Open the dashboard:** `http://neurolinux.local:3000` (the bundled Next.js dashboard)

See `docs/FLASH_AND_TEST_GUIDE.md` for the deeper flash-and-verify checklist.

---

## Verification Checklist

After boot, run from any machine on the LAN:

```bash
# 1. Agent up?
curl http://neurolinux.local:8085/health

# 2. Camera detected?
curl http://neurolinux.local:8085/camera/snapshot | wc -c   # should be > 10000

# 3. xArm detected? (Tier 3 only)
curl http://neurolinux.local:8085/arm/read_hw_positions

# 4. NIS Protocol up?
curl http://neurolinux.local:8000/health
```

If all four return 200s, the rig is ready for the Cookoff demo.

---

## Simulator Mode (No Hardware)

If you just want to evaluate NeuroLinux without buying anything, run it in simulator mode on any Linux/Mac/Windows machine.

### Option 1 — Native Python (smallest footprint)

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux
pip install fastapi 'uvicorn[standard]' httpx pillow pydantic
bash scripts/run-simulator.sh
# Simulator agent: http://localhost:8085
# Cosmos agent:    http://localhost:8009
```

### Option 2 — Docker (just the simulator services)

```bash
docker compose --profile simulator up simulator cosmos-sim
# Same endpoints as above. Skips postgres/redis/grafana/etc.
```

### Option 3 — Docker (full stack + simulator)

```bash
docker compose --profile simulator up
# Brings up the full neurohub backend/frontend, postgres, redis, grafana,
# plus the simulator. Heavier (~14 services).
```

The simulator mocks the camera (synthetic frames via PIL), xArm (no-op servo state with named positions), and Cosmos reasoner (falls through to local Ollama if installed, else canned simulation responses). Useful for kicking the tires on the UI, agent flows, and architecture before committing to hardware.

---

## Known-Good Reference Build

The exact rig the project is developed against:

- Raspberry Pi 5 / 8 GB
- SanDisk Extreme A2 64 GB
- Official Pi 5 27W USB-C PSU + active cooler
- Hiwonder xArm 1S 6-DOF
- Logitech C270 USB webcam
- Wired Ethernet to a home gigabit router
- Pi reachable at `192.168.1.163` (`ssh neurolinux@192.168.1.163`, pw `neurolinux`)

If your build matches this list and v0.8.0 doesn't work, file an issue — that's a regression we want to know about.
