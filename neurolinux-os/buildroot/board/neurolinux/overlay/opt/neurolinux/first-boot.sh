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
    libcamera-apps python3-picamera2 python3-libcamera \
    python3-opencv \
    libgpiod-dev python3-libgpiod \
    minicom screen \
    i2c-tools \
    git curl wget jq \
    v4l-utils \
    redis-server \
    avahi-daemon \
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
NEURO_USER="${NEURO_USER:-neuro}"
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
# NIS Protocol runs on the dev PC (192.168.1.160:8000)
NIS_PROTOCOL_URL=http://192.168.1.160:8000
NIS_PROTOCOL_WS_URL=ws://192.168.1.160:8000
H100_REASON_URL=http://172.16.1.83:8100
H100_PREDICT_URL=http://172.16.1.83:8200
H100_TRANSFER_URL=http://172.16.1.83:8300
XARM_PORT=${XARM_PORT:-/dev/ttyUSB0}
XARM_MODEL=${XARM_MODEL:-1.6}
CAMERA_ENABLED=true
NEUROLINUX_PORT=8085
PYTHONUNBUFFERED=1
PYTHONPATH=/opt/neurolinux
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

# ── 11. Install nodejs + build NeuroHub UI ──────────────────────────────────
echo "→ Installing nodejs + npm..."
curl -fsSL https://deb.nodesource.com/setup_20.x | bash - 2>/dev/null || true
apt-get install -y -q nodejs 2>/dev/null || true
NODE_VER=$(node --version 2>/dev/null || echo "missing")
echo "Node.js: $NODE_VER"

if [ -d "/opt/neurolinux/neurohub-ui" ] && command -v node &>/dev/null; then
    echo "→ Building NeuroHub UI (Next.js)..."
    cd /opt/neurolinux/neurohub-ui
    npm install 2>&1 | tail -3 || true
    npm run build 2>&1 | tail -5 || true
    # Copy static assets for standalone
    if [ -d ".next/standalone" ]; then
        cp -r .next/static .next/standalone/.next/static 2>/dev/null || true
        cp -r public .next/standalone/public 2>/dev/null || true
        echo "NeuroHub UI: built (standalone)"
    else
        echo "NeuroHub UI: built (next start mode)"
    fi
    cd /opt/neurolinux
fi

# ── 12. Enable & start services ──────────────────────────────────────────────
echo "→ Enabling services..."
for svc in redis-server avahi-daemon camera neurolinux-agent neurolinux-core neurohub-ui kiosk; do
    systemctl enable ${svc}.service 2>/dev/null || true
done
# Start core services now
for svc in redis-server avahi-daemon neurolinux-agent neurolinux-core neurohub-ui; do
    systemctl start ${svc}.service 2>/dev/null || true
done

# ── 13. Done ─────────────────────────────────────────────────────────────────
touch "$DONE_FLAG"

echo ""
echo "============================================"
echo "  NeuroLinux First Boot Complete!"
echo "============================================"
echo "  Camera:  $CAMERA_MODEL"
echo "  xArm:    ${XARM_PORT:-not detected}"
echo "  Agent:   http://neurolinux-pi.local:8085/health"
echo "  Core:    http://neurolinux-pi.local:8080/health"
echo "  UI:      http://neurolinux-pi.local:3000"
echo "============================================"
exit 0
