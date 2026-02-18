#!/bin/bash
# =============================================================================
#  NeuroLinux Pi Setup Script
#  First working embodiment: Pi 5 + Pi Camera + Hiwonder xArm 1.6
#  Copyright 2025 Organica AI Solutions
# =============================================================================
#
#  USAGE (run on Pi after flashing Raspberry Pi OS Bookworm 64-bit):
#    curl -sSL https://raw.githubusercontent.com/organicaai/neurolinux/main/scripts/setup-neurolinux-pi.sh | bash
#
#  OR copy this file to the Pi and run:
#    chmod +x setup-neurolinux-pi.sh && ./setup-neurolinux-pi.sh
#
# =============================================================================

set -e

# ── Config ───────────────────────────────────────────────────────────────────
NEURO_HOME="/opt/neurolinux"
NEURO_VENV="$NEURO_HOME/venv"
NEURO_LOG="/var/log/neurolinux"
NIS_URL="${NIS_PROTOCOL_URL:-http://localhost:8000}"   # Override to point to PC
XARM_MODEL="${XARM_MODEL:-1.6}"
XARM_BAUD="${XARM_BAUD:-115200}"                       # 115200 for 1.6, 9600 for 1S

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; CYAN='\033[0;36m'; NC='\033[0m'
info()    { echo -e "${CYAN}[INFO]${NC} $*"; }
success() { echo -e "${GREEN}[OK]${NC} $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; }

banner() {
    echo -e "${CYAN}"
    echo "╔══════════════════════════════════════════════════════╗"
    echo "║        NeuroLinux — First Embodiment Setup           ║"
    echo "║    Pi 5 + Pi Camera + Hiwonder xArm 1.6 + NIS AI   ║"
    echo "╚══════════════════════════════════════════════════════╝"
    echo -e "${NC}"
}

banner

# ── Root check ───────────────────────────────────────────────────────────────
if [ "$EUID" -ne 0 ]; then
    error "Run as root: sudo bash setup-neurolinux-pi.sh"
    exit 1
fi

# ── 1. System packages ───────────────────────────────────────────────────────
info "Updating package list..."
apt-get update -q

info "Installing system packages..."
DEBIAN_FRONTEND=noninteractive apt-get install -y -q \
    python3-pip python3-venv python3-dev \
    libcamera-apps python3-picamera2 python3-libcamera \
    python3-opencv \
    libgpiod-dev python3-libgpiod \
    minicom picocom \
    i2c-tools \
    git curl wget jq \
    v4l-utils \
    avahi-daemon \
    usbutils \
    hostapd dnsmasq \
    network-manager \
    2>/dev/null
success "System packages installed"

# ── 2. Enable hardware interfaces ────────────────────────────────────────────
info "Enabling Pi hardware interfaces..."

# Camera — Pi 5 uses libcamera/v4l2 natively, no config needed
# Enable I2C
if ! grep -q "^dtparam=i2c_arm=on" /boot/firmware/config.txt 2>/dev/null; then
    echo "dtparam=i2c_arm=on" >> /boot/firmware/config.txt
fi
# Enable UART (for xArm if using GPIO UART instead of USB)
if ! grep -q "^enable_uart=1" /boot/firmware/config.txt 2>/dev/null; then
    echo "enable_uart=1" >> /boot/firmware/config.txt
fi
# USB serial permissions (for xArm)
if ! grep -q "dialout" /etc/group 2>/dev/null; then
    groupadd dialout 2>/dev/null || true
fi
success "Hardware interfaces configured"

# ── 3. User permissions ──────────────────────────────────────────────────────
NEURO_USER="${SUDO_USER:-pi}"
if id "$NEURO_USER" &>/dev/null; then
    usermod -aG dialout,tty,video,i2c,gpio "$NEURO_USER" 2>/dev/null || true
    info "User '$NEURO_USER' added to hardware groups"
fi

# udev rule for xArm (Hiwonder USB-serial adapter)
cat > /etc/udev/rules.d/99-xarm.rules << 'UDEV'
# Hiwonder xArm USB-to-serial adapter
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", SYMLINK+="ttyXARM", GROUP="dialout", MODE="0664"
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", SYMLINK+="ttyXARM", GROUP="dialout", MODE="0664"
# Generic USB-serial fallback
SUBSYSTEM=="tty", KERNEL=="ttyUSB*", GROUP="dialout", MODE="0664"
UDEV
udevadm control --reload-rules 2>/dev/null || true
success "udev rules for xArm created"

# ── 4. NeuroLinux directory structure ────────────────────────────────────────
info "Setting up /opt/neurolinux..."
mkdir -p "$NEURO_HOME"/{drivers,agents,skills,logs,data}
mkdir -p "$NEURO_LOG"

# ── 5. Clone / copy NeuroLinux files ─────────────────────────────────────────
info "Installing NeuroLinux core files..."

# Check if we're running from the repo
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"
OVERLAY="$REPO_ROOT/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"

if [ -d "$OVERLAY" ]; then
    info "Copying from local overlay: $OVERLAY"
    cp -r "$OVERLAY"/. "$NEURO_HOME/"
    success "Overlay files copied"
else
    warn "Overlay not found at $OVERLAY — downloading from GitHub..."
    # Fallback: download key files
    BASE_URL="https://raw.githubusercontent.com/organicaai/neurolinux/main/neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"
    for f in neurolinux_core.py requirements.txt; do
        curl -sSL "$BASE_URL/$f" -o "$NEURO_HOME/$f" 2>/dev/null || warn "Could not download $f"
    done
fi

# ── 6. Python virtual environment ────────────────────────────────────────────
info "Creating Python venv with system packages (includes picamera2)..."
python3 -m venv "$NEURO_VENV" --system-site-packages
"$NEURO_VENV/bin/pip" install --upgrade pip -q

info "Installing Python requirements..."
"$NEURO_VENV/bin/pip" install \
    numpy pillow pyyaml \
    pyserial \
    fastapi "uvicorn[standard]" httpx python-multipart \
    aiofiles pydantic python-dotenv \
    structlog \
    opencv-python-headless \
    -q 2>&1 | tail -3
success "Python environment ready"

# ── 7. Camera detection ──────────────────────────────────────────────────────
info "Detecting camera..."
CAMERA_MODEL="none"
CAMERA_DEVICE=""

if command -v rpicam-hello &>/dev/null; then
    CAM_OUT=$(rpicam-hello --list-cameras 2>&1 || true)
    if echo "$CAM_OUT" | grep -qi "imx708"; then
        CAMERA_MODEL="Pi Camera 3 Module (IMX708)"
        CAMERA_DEVICE="libcamera"
    elif echo "$CAM_OUT" | grep -qi "imx219"; then
        CAMERA_MODEL="Pi Camera 2 (IMX219)"
        CAMERA_DEVICE="libcamera"
    fi
fi

if [ "$CAMERA_MODEL" = "none" ] && [ -e /dev/video0 ]; then
    CAMERA_MODEL="USB Camera (/dev/video0)"
    CAMERA_DEVICE="/dev/video0"
fi

if [ "$CAMERA_MODEL" != "none" ]; then
    success "Camera: $CAMERA_MODEL"
else
    warn "No camera detected — connect Pi Camera and rerun, or use USB camera"
fi

# ── 8. xArm USB detection ───────────────────────────────────────────────────
info "Detecting Hiwonder xArm on USB serial..."
XARM_PORT=""

# Check for xArm-specific symlink first
[ -e /dev/ttyXARM ] && XARM_PORT="/dev/ttyXARM"

# Fall back to ttyUSB scan
if [ -z "$XARM_PORT" ]; then
    for p in /dev/ttyUSB0 /dev/ttyUSB1 /dev/ttyUSB2 /dev/ttyACM0; do
        if [ -e "$p" ]; then
            XARM_PORT="$p"
            break
        fi
    done
fi

if [ -n "$XARM_PORT" ]; then
    success "xArm detected: $XARM_PORT (model: xArm $XARM_MODEL, baud: $XARM_BAUD)"
else
    warn "xArm not detected. Connect USB cable and re-run, or set XARM_PORT manually."
    XARM_PORT="/dev/ttyUSB0"
fi

# ── 9. Write .env configuration ──────────────────────────────────────────────
info "Writing NeuroLinux configuration..."
cat > "$NEURO_HOME/.env" << ENVEOF
# NeuroLinux Pi Configuration
# Generated by setup-neurolinux-pi.sh on $(date)

# ── NIS Protocol (runs on PC/H100 or locally) ──
NIS_PROTOCOL_URL=${NIS_URL}
NIS_PROTOCOL_WS_URL=${NIS_URL/http/ws}

# ── NVIDIA Cosmos Stack (on H100) ──
COSMOS_REASON_URL=${COSMOS_REASON_URL:-http://localhost:8100}
COSMOS_PREDICT_URL=${COSMOS_PREDICT_URL:-http://localhost:8200}
COSMOS_TRANSFER_URL=${COSMOS_TRANSFER_URL:-http://localhost:8300}

# ── xArm ──
XARM_PORT=${XARM_PORT}
XARM_MODEL=${XARM_MODEL}
XARM_BAUD=${XARM_BAUD}

# ── Camera ──
CAMERA_MODEL=${CAMERA_MODEL}
CAMERA_DEVICE=${CAMERA_DEVICE}
CAMERA_ENABLED=true
CAMERA_WIDTH=1280
CAMERA_HEIGHT=720
CAMERA_FPS=30

# ── Skills (OpenClaw bridge) ──
NIS_SKILLS_DIR=${NEURO_HOME}/skills

# ── System ──
NEUROLINUX_VERSION=0.6.0
ENVEOF
success "Configuration written to $NEURO_HOME/.env"

# ── 10. WiFi config helper ───────────────────────────────────────────────────
if [ -f "/boot/firmware/neurolinux-wifi.txt" ]; then
    info "Found WiFi config in /boot/firmware/neurolinux-wifi.txt"
    source /boot/firmware/neurolinux-wifi.txt
    if [ -n "$WIFI_SSID" ] && [ -n "$WIFI_PSK" ]; then
        info "Connecting to WiFi: $WIFI_SSID"
        nmcli dev wifi connect "$WIFI_SSID" password "$WIFI_PSK" 2>/dev/null && \
            success "Connected to WiFi: $WIFI_SSID" || \
            warn "WiFi connection failed — connect manually"
    fi
fi

# ── 11. systemd service for neurolinux-core ──────────────────────────────────
info "Installing systemd services..."

cat > /etc/systemd/system/neurolinux-core.service << SVC
[Unit]
Description=NeuroLinux Core API Service
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=${NEURO_HOME}
EnvironmentFile=${NEURO_HOME}/.env
ExecStart=${NEURO_VENV}/bin/python3 ${NEURO_HOME}/neurolinux_core.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-core

[Install]
WantedBy=multi-user.target
SVC

cat > /etc/systemd/system/neurolinux-camera.service << SVC
[Unit]
Description=NeuroLinux Camera Pipeline (Pi Camera → Cosmos Vision)
After=neurolinux-core.service
Requires=neurolinux-core.service

[Service]
Type=simple
User=root
WorkingDirectory=${NEURO_HOME}
EnvironmentFile=${NEURO_HOME}/.env
ExecStart=${NEURO_VENV}/bin/python3 ${NEURO_HOME}/camera_cosmos_pipeline.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-camera

[Install]
WantedBy=multi-user.target
SVC

systemctl daemon-reload
systemctl enable neurolinux-core neurolinux-camera
success "Services installed and enabled"

# ── 12. avahi mDNS (neurolinux-pi.local) ─────────────────────────────────────
sed -i 's/#host-name=.*/host-name=neurolinux-pi/' /etc/avahi/avahi-daemon.conf 2>/dev/null || true
systemctl enable avahi-daemon 2>/dev/null || true
success "mDNS: device will be available at neurolinux-pi.local"

# ── 13. Start services ────────────────────────────────────────────────────────
info "Starting NeuroLinux Core..."
systemctl start neurolinux-core || warn "Core start failed — check: journalctl -u neurolinux-core"

# ── 14. Quick hardware test ──────────────────────────────────────────────────
echo ""
info "Running hardware check..."
sleep 2

CORE_OK=false
if curl -sf http://localhost:8080/v4/health >/dev/null 2>&1; then
    CORE_OK=true
    success "NeuroLinux Core API: ONLINE (http://neurolinux-pi.local:8080)"
else
    warn "Core API not responding yet — may take 10s on first start"
fi

echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════════╗"
echo    "║         NeuroLinux Setup Complete!                   ║"
echo    "╠══════════════════════════════════════════════════════╣"
printf  "║  Camera:  %-42s║\n" "$CAMERA_MODEL"
printf  "║  xArm:    %-42s║\n" "${XARM_PORT} (model ${XARM_MODEL})"
printf  "║  API:     %-42s║\n" "http://neurolinux-pi.local:8080"
echo    "╠══════════════════════════════════════════════════════╣"
echo    "║  Next steps:                                         ║"
echo    "║  1. curl http://neurolinux-pi.local:8080/v4/health  ║"
echo    "║  2. curl http://neurolinux-pi.local:8080/v4/devices ║"
echo    "║  3. curl http://neurolinux-pi.local:8080/v4/xarm/status ║"
echo -e "╚══════════════════════════════════════════════════════╝${NC}"
echo ""
warn "REBOOT recommended to apply all hardware settings:"
echo "  sudo reboot"
