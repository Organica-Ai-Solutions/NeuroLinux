#!/bin/bash
# NeuroLinux First Boot Setup
# Runs once on first boot - sets up WiFi, installs deps, detects hardware
# Copyright 2025 Organica AI Solutions

set -e
DONE_FLAG="/etc/neurolinux/.first-boot-done"
LOG="/var/log/neurolinux/first-boot.log"
CONFIG="/etc/neurolinux/config.env"

[ -f "$DONE_FLAG" ] && { echo "First boot already done."; exit 0; }

mkdir -p /etc/neurolinux /var/log/neurolinux /opt/neurolinux/drivers
exec > >(tee -a "$LOG") 2>&1

echo "============================================"
echo "  NeuroLinux v0.6.0 — First Boot Setup"
echo "  $(date)"
echo "============================================"

# ── 1. Hostname ──────────────────────────────────────────────────────────────
hostnamectl set-hostname neurolinux-pi 2>/dev/null || hostname neurolinux-pi
echo "127.0.1.1  neurolinux-pi neurolinux" >> /etc/hosts
echo "Hostname: neurolinux-pi"

# ── 2. System update & core packages ──────────────────────────────────────────
echo "→ Updating package list..."
apt-get update -q

echo "→ Installing core packages..."
apt-get install -y -q \
    python3-pip python3-venv python3-dev \
    libcamera-apps python3-picamera2 \
    python3-opencv \
    libgpiod-dev python3-libgpiod \
    minicom screen \
    i2c-tools \
    git curl wget jq \
    v4l-utils \
    2>/dev/null || true

# ── 3. Enable Pi hardware interfaces ──────────────────────────────────────────
echo "→ Enabling camera, I2C, UART, USB serial..."
# Enable camera (Pi 5 uses libcamera by default)
raspi-config nonint do_camera 0 2>/dev/null || true
# Enable I2C
raspi-config nonint do_i2c 0 2>/dev/null || true
# Enable serial UART (for xArm)
raspi-config nonint do_serial_hw 0 2>/dev/null || true
# Disable serial console (keep hardware UART free)
raspi-config nonint do_serial_cons 1 2>/dev/null || true

# ── 4. User & permissions ────────────────────────────────────────────────────
NEURO_USER="${NEURO_USER:-pi}"
if id "$NEURO_USER" &>/dev/null; then
    # xArm serial access
    usermod -aG dialout,tty,video,i2c "$NEURO_USER"
    echo "User $NEURO_USER added to dialout, video, i2c groups"
fi

# ── 5. Python environment ────────────────────────────────────────────────────
echo "→ Creating Python venv at /opt/neurolinux/venv..."
python3 -m venv /opt/neurolinux/venv --system-site-packages
/opt/neurolinux/venv/bin/pip install --upgrade pip -q

echo "→ Installing Python requirements..."
/opt/neurolinux/venv/bin/pip install -r /opt/neurolinux/requirements.txt -q 2>&1 | tail -5

# ── 6. Camera detection ──────────────────────────────────────────────────────
echo "→ Detecting camera..."
CAMERA_MODEL="none"
if rpicam-hello --list-cameras 2>/dev/null | grep -q "imx708"; then
    CAMERA_MODEL="Pi Camera 3 (IMX708)"
elif rpicam-hello --list-cameras 2>/dev/null | grep -q "imx219"; then
    CAMERA_MODEL="Pi Camera 2 (IMX219)"
elif [ -e /dev/video0 ]; then
    CAMERA_MODEL="USB Camera (/dev/video0)"
fi
echo "Camera: $CAMERA_MODEL"

# ── 7. xArm USB detection ───────────────────────────────────────────────────
echo "→ Detecting xArm on USB serial..."
XARM_PORT=""
for p in /dev/ttyUSB0 /dev/ttyUSB1 /dev/ttyACM0 /dev/ttyACM1; do
    if [ -e "$p" ]; then
        XARM_PORT="$p"
        break
    fi
done
if [ -n "$XARM_PORT" ]; then
    echo "xArm detected at: $XARM_PORT"
else
    echo "xArm: not detected (connect USB cable and reboot if needed)"
fi

# ── 8. WiFi check ────────────────────────────────────────────────────────────
echo "→ Checking WiFi..."
if nmcli -t -f active,ssid dev wifi 2>/dev/null | grep -q "^yes:"; then
    WIFI_SSID=$(nmcli -t -f active,ssid dev wifi | grep "^yes:" | cut -d: -f2)
    echo "WiFi: connected to $WIFI_SSID"
else
    echo "WiFi: not connected"
    # Check if credentials are in config
    if [ -f "/boot/firmware/neurolinux-wifi.txt" ]; then
        source /boot/firmware/neurolinux-wifi.txt
        if [ -n "$WIFI_SSID" ] && [ -n "$WIFI_PSK" ]; then
            echo "→ Connecting to WiFi from config: $WIFI_SSID"
            nmcli dev wifi connect "$WIFI_SSID" password "$WIFI_PSK" 2>/dev/null || \
            wpa_passphrase "$WIFI_SSID" "$WIFI_PSK" > /etc/wpa_supplicant/wpa_supplicant.conf && \
            wpa_cli -i wlan0 reconfigure 2>/dev/null || true
        fi
    fi
fi

# ── 9. NIS Protocol setup ────────────────────────────────────────────────────
echo "→ Setting up NIS Protocol client..."
# Create .env for NeuroLinux Core
cat > /opt/neurolinux/.env << ENVEOF
# NeuroLinux Core Configuration
# Edit this file to point to your NIS Protocol server
NIS_PROTOCOL_URL=http://localhost:8000
NIS_PROTOCOL_WS_URL=ws://localhost:8000
COSMOS_REASON_URL=${COSMOS_REASON_URL:-http://localhost:8100}
COSMOS_PREDICT_URL=${COSMOS_PREDICT_URL:-http://localhost:8200}
COSMOS_TRANSFER_URL=${COSMOS_TRANSFER_URL:-http://localhost:8300}
XARM_PORT=${XARM_PORT:-/dev/ttyUSB0}
XARM_MODEL=${XARM_MODEL:-1.6}
CAMERA_ENABLED=true
NEUROLINUX_VERSION=0.6.0
ENVEOF
echo "Created /opt/neurolinux/.env"

# ── 10. Write hardware config ────────────────────────────────────────────────
cat > "$CONFIG" << CFGEOF
CAMERA_MODEL="$CAMERA_MODEL"
XARM_PORT="$XARM_PORT"
NEUROLINUX_HOSTNAME="neurolinux-pi"
FIRST_BOOT_DATE="$(date -Iseconds)"
NEUROLINUX_VERSION="0.6.0"
CFGEOF
echo "Config written to $CONFIG"

# ── 11. Enable & start services ──────────────────────────────────────────────
echo "→ Enabling services..."
systemctl enable neurolinux-core 2>/dev/null || true
systemctl enable camera 2>/dev/null || true
# Start core now
systemctl start neurolinux-core 2>/dev/null || true

# ── 12. Done ─────────────────────────────────────────────────────────────────
touch "$DONE_FLAG"

echo ""
echo "============================================"
echo "  NeuroLinux First Boot Complete!"
echo "============================================"
echo "  Camera:  $CAMERA_MODEL"
echo "  xArm:    ${XARM_PORT:-not detected}"
echo "  API:     http://neurolinux-pi.local:8080"
echo "  Status:  curl http://neurolinux-pi.local:8080/v4/health"
echo "============================================"
exit 0
