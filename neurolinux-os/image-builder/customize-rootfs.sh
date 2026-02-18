#!/bin/bash
# =============================================================================
#  NeuroLinux — customize-rootfs.sh  (v0.7.0 Full Desktop Edition)
#  Runs INSIDE the Raspberry Pi OS Desktop arm64 chroot.
#
#  Since we use Pi OS with Desktop as base, LXDE/PIXEL is already installed.
#  This script ADDS:
#    ✓ Node.js 20 LTS (NodeSource)
#    ✓ Redis (for NeuroHub caching)
#    ✓ Python venv with all NeuroLinux dependencies
#    ✓ NeuroLinux services: core, camera, neurohub-ui
#    ✓ Desktop auto-login for pi user
#    ✓ Custom NeuroLinux wallpaper (generated via Python PIL)
#    ✓ Desktop shortcuts (.desktop files)
#    ✓ LXDE autostart: NeuroLinux Panel + NeuroHub Dashboard
#    ✓ xArm udev rules
#    ✓ mDNS: NeuroLinux.local
#    ✓ Correct NIS Protocol .env (points to PC/H100)
# =============================================================================

set -e
NEURO_HOME="/opt/neurolinux"
NEURO_VENV="$NEURO_HOME/venv"
NEUROHUB_UI="/opt/neurohub-ui"
VERSION="${NEUROLINUX_VERSION:-0.7.0}"
NIS_URL="${NIS_PROTOCOL_URL:-http://192.168.1.160:8000}"
COSMOS_URL="${COSMOS_REASON_URL:-http://192.168.1.200:8100}"

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; NC='\033[0m'
ok()   { echo -e "  ${G}✓${NC} $*"; }
info() { echo -e "  ${C}→${NC} $*"; }
warn() { echo -e "  ${Y}!${NC} $*"; }

echo ""
echo -e "${C}════════════════════════════════════════════${NC}"
echo -e "${C}  NeuroLinux Desktop Customization v${VERSION}${NC}"
echo -e "${C}════════════════════════════════════════════${NC}"
echo ""

# ── 1. System update ──────────────────────────────────────────────────────────
info "Updating package list..."
apt-get update -q 2>&1 | tail -2

info "Installing core system packages..."
apt-get install -y -q \
    python3 python3-pip python3-venv python3-dev \
    python3-picamera2 python3-libcamera libcamera-apps \
    python3-opencv \
    python3-libgpiod libgpiod-dev \
    python3-smbus i2c-tools \
    minicom picocom python3-serial \
    redis-server \
    git curl wget jq \
    usbutils v4l-utils \
    avahi-daemon avahi-utils libnss-mdns \
    network-manager \
    openssh-server \
    imagemagick \
    xdotool wmctrl \
    locales \
    2>&1 | tail -5
ok "Core packages installed"

# ── 2. Docker CE (for containerized agent sandboxing, OpenClaw-style) ────────
info "Installing Docker CE..."
# Add Docker's official GPG key and repo
curl -fsSL https://download.docker.com/linux/debian/gpg \
    | gpg --dearmor -o /usr/share/keyrings/docker.gpg 2>/dev/null

# Detect codename (bookworm)
. /etc/os-release
echo "deb [arch=arm64 signed-by=/usr/share/keyrings/docker.gpg] \
https://download.docker.com/linux/debian ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list

apt-get update -q 2>&1 | tail -2
apt-get install -y -q \
    docker-ce \
    docker-ce-cli \
    containerd.io \
    docker-buildx-plugin \
    docker-compose-plugin \
    2>&1 | tail -5

# Add pi user to docker group (no sudo needed)
usermod -aG docker pi 2>/dev/null || true

# Enable Docker service
systemctl enable docker 2>/dev/null || true

# Configure Docker for Pi (overlay2 storage, log rotation)
mkdir -p /etc/docker
cat > /etc/docker/daemon.json << 'DOCKERCFG'
{
  "storage-driver": "overlay2",
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "default-runtime": "runc",
  "exec-opts": ["native.cgroupdriver=systemd"]
}
DOCKERCFG

DOCKER_VER=$(docker --version 2>/dev/null || echo "unknown")
ok "Docker CE installed: $DOCKER_VER"

# ── 2b. Node.js 20 LTS (via NodeSource) ──────────────────────────────────────
info "Installing Node.js 20 LTS..."
# Add NodeSource repo
curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | \
    gpg --dearmor -o /usr/share/keyrings/nodesource.gpg 2>/dev/null
echo "deb [signed-by=/usr/share/keyrings/nodesource.gpg] https://deb.nodesource.com/node_20.x nodistro main" \
    > /etc/apt/sources.list.d/nodesource.list
apt-get update -q 2>&1 | tail -1
apt-get install -y -q nodejs 2>&1 | tail -3
NODE_VER=$(node --version 2>/dev/null || echo "unknown")
ok "Node.js installed: $NODE_VER"

# ── 3. Locale ─────────────────────────────────────────────────────────────────
info "Setting locale to en_US.UTF-8..."
echo "en_US.UTF-8 UTF-8" >> /etc/locale.gen
locale-gen en_US.UTF-8 2>/dev/null || true
update-locale LANG=en_US.UTF-8 2>/dev/null || true
ok "Locale configured"

# ── 4. Pi user setup ──────────────────────────────────────────────────────────
info "Configuring pi user..."
id pi &>/dev/null || useradd -m -s /bin/bash -G sudo pi
usermod -aG dialout,tty,video,i2c,gpio,spi,input,plugdev,audio,netdev,render pi 2>/dev/null || true
# Ensure pi home has Desktop folder
mkdir -p /home/pi/Desktop /home/pi/Pictures
ok "User pi configured with hardware groups"

# ── 5. Desktop auto-login ─────────────────────────────────────────────────────
info "Configuring auto-login to pi desktop..."

# LightDM auto-login
LIGHTDM_CONF="/etc/lightdm/lightdm.conf"
if [ -f "$LIGHTDM_CONF" ]; then
    # Update existing config
    sed -i 's/#autologin-user=/autologin-user=pi/' "$LIGHTDM_CONF" 2>/dev/null || true
    sed -i 's/autologin-user=.*/autologin-user=pi/' "$LIGHTDM_CONF" 2>/dev/null || true
    sed -i 's/#autologin-user-timeout=.*/autologin-user-timeout=0/' "$LIGHTDM_CONF" 2>/dev/null || true
    sed -i 's/autologin-user-timeout=.*/autologin-user-timeout=0/' "$LIGHTDM_CONF" 2>/dev/null || true
else
    mkdir -p /etc/lightdm
    cat > "$LIGHTDM_CONF" << 'LXCFG'
[Seat:*]
autologin-user=pi
autologin-user-timeout=0
user-session=LXDE-pi
greeter-session=pi-greeter
LXCFG
fi

# Also write /etc/lightdm/lightdm.conf.d/01-autologin.conf
mkdir -p /etc/lightdm/lightdm.conf.d
cat > /etc/lightdm/lightdm.conf.d/01-autologin.conf << 'AUTOLOGIN'
[Seat:*]
autologin-user=pi
autologin-user-timeout=0
AUTOLOGIN

ok "Auto-login configured for pi"

# ── 6. Custom NeuroLinux Wallpaper ────────────────────────────────────────────
info "Generating NeuroLinux branded wallpaper..."
mkdir -p /usr/share/neurolinux
mkdir -p /home/pi/Pictures

# Generate wallpaper using ImageMagick — dark blue gradient with NeuroLinux branding
convert \
    -size 1920x1080 \
    gradient:'#000d2e'-'#001f6e' \
    -gravity Center \
    -fill '#00d4ff' \
    -font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf \
    -pointsize 80 \
    -draw "text 0,-80 'NEUROLINUX'" \
    -fill '#0099cc' \
    -pointsize 24 \
    -draw "text 0,20 'EDGE AI RUNTIME'" \
    -fill '#004488' \
    -pointsize 16 \
    -draw "text 0,80 'Raspberry Pi 5  ·  NIS Protocol v4  ·  Cosmos AI'" \
    /usr/share/neurolinux/wallpaper.png 2>/dev/null || \
    convert -size 1920x1080 xc:'#001040' /usr/share/neurolinux/wallpaper.png 2>/dev/null || \
    true

cp /usr/share/neurolinux/wallpaper.png /home/pi/Pictures/neurolinux-wallpaper.png 2>/dev/null || true
ok "Wallpaper generated: /usr/share/neurolinux/wallpaper.png"

# ── 7. LXDE desktop configuration ────────────────────────────────────────────
info "Configuring LXDE desktop (wallpaper + layout)..."

# PCManFM desktop config for pi user
mkdir -p /home/pi/.config/pcmanfm/LXDE-pi
cat > /home/pi/.config/pcmanfm/LXDE-pi/desktop-items-0.conf << 'PCMANFM'
[*]
wallpaper_mode=stretch
wallpaper_common=1
wallpaper=/usr/share/neurolinux/wallpaper.png
desktop_bg=#001040
desktop_fg=#00d4ff
desktop_shadow=#001040
desktop_font=DejaVu Sans 12
show_wm_menu=0
sort=mtime;ascending;
show_documents=0
show_trash=1
show_mounts=0
PCMANFM

# LXPanel taskbar config
mkdir -p /home/pi/.config/lxpanel/LXDE-pi/panels

# LXDE session config
mkdir -p /home/pi/.config/lxsession/LXDE-pi
cat > /home/pi/.config/lxsession/LXDE-pi/desktop.conf << 'LXSESS'
[Session]
window_manager=openbox-lxde-pi
[GTK]
sNet/ThemeName=NeuroLinux
sGtk/FontName=DejaVu Sans 11
iGtk/ToolbarStyle=2
iGtk/ButtonImages=1
iGtk/MenuImages=1
iGtk/CursorThemeSize=24
sGtk/CursorThemeName=default
iXft/Antialias=1
iXft/Hinting=1
sXft/HintStyle=hintslight
sXft/RGBA=rgb
LXSESS

ok "LXDE configured"

# ── 8. Desktop shortcuts ──────────────────────────────────────────────────────
info "Creating desktop shortcuts..."

# NeuroLinux Terminal
cat > /home/pi/Desktop/NeuroLinux-Terminal.desktop << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=NeuroLinux Terminal
Comment=Open a terminal
Icon=utilities-terminal
Exec=lxterminal
Terminal=false
Categories=System;
DESK

# NeuroLinux Agent UI (primary interface — port 8085)
cat > /home/pi/Desktop/NeuroLinux-Agent.desktop << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=NeuroLinux Agent
Comment=OpenClaw-style AI Agent - xArm, Camera, Cosmos, NIS Protocol
Icon=chromium-browser
Exec=chromium-browser --app=http://localhost:8085 --start-maximized
Terminal=false
Categories=Network;WebBrowser;
DESK

# NeuroHub Dashboard (Next.js — port 3000)
cat > /home/pi/Desktop/NeuroHub-Dashboard.desktop << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=NeuroHub Dashboard
Comment=Open NeuroHub AI Dashboard
Icon=chromium-browser
Exec=chromium-browser --app=http://localhost:3000 --start-maximized
Terminal=false
Categories=Network;WebBrowser;
DESK

# NeuroLinux Panel (curses TUI)
cat > /home/pi/Desktop/NeuroLinux-Panel.desktop << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=NeuroLinux Panel
Comment=NeuroLinux Control Panel
Icon=gnome-system-monitor
Exec=lxterminal --title="NeuroLinux Panel" -e "/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux-panel.py"
Terminal=false
Categories=System;
DESK

# Agent Files manager
cat > /home/pi/Desktop/NeuroLinux-Files.desktop << 'DESK'
[Desktop Entry]
Version=1.0
Type=Application
Name=NeuroLinux Files
Comment=File Manager
Icon=system-file-manager
Exec=pcmanfm /opt/neurolinux
Terminal=false
Categories=System;FileTools;
DESK

chmod +x /home/pi/Desktop/*.desktop 2>/dev/null || true
ok "Desktop shortcuts created"

# ── 9. LXDE Autostart ────────────────────────────────────────────────────────
info "Configuring LXDE autostart..."
mkdir -p /home/pi/.config/lxsession/LXDE-pi

cat > /home/pi/.config/lxsession/LXDE-pi/autostart << 'AUTOSTART'
@lxpanel --profile LXDE-pi
@pcmanfm --desktop --profile LXDE-pi
@xscreensaver -no-splash
# Open Agent UI (primary interface) - runs on port 8085
@bash -c "sleep 8 && chromium-browser --app=http://localhost:8085 --start-maximized --no-first-run --disable-popup-blocking 2>/dev/null &"
# Open NeuroLinux Panel TUI in a terminal
@bash -c "sleep 5 && lxterminal --title='NeuroLinux Panel' --geometry=100x40 -e '/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux-panel.py' 2>/dev/null &"
AUTOSTART

ok "Autostart configured (panel + dashboard auto-open)"

# ── 10. Python virtual environment ───────────────────────────────────────────
info "Creating Python venv at $NEURO_VENV..."
python3 -m venv "$NEURO_VENV" --system-site-packages

info "Upgrading pip..."
"$NEURO_VENV/bin/pip" install --upgrade pip setuptools wheel -q

info "Installing Python packages..."
"$NEURO_VENV/bin/pip" install --no-cache-dir -q \
    numpy \
    pillow \
    pyyaml \
    pyserial \
    fastapi \
    "uvicorn[standard]" \
    httpx \
    python-multipart \
    aiofiles \
    pydantic \
    python-dotenv \
    structlog \
    requests \
    websockets \
    2>&1 | tail -5
ok "Python venv ready: $NEURO_VENV"

# ── 11. NeuroLinux directories ────────────────────────────────────────────────
info "Setting up directories..."
mkdir -p "$NEURO_HOME"/{drivers,agents,skills,logs,data,runner,models,static,sessions}
mkdir -p /var/log/neurolinux
mkdir -p /etc/neurolinux

# Create skills directory structure (OpenClaw SKILL.md pattern)
SKILLS_DIR="$NEURO_HOME/skills"
for skill in xarm-control camera-cosmos nis-protocol system-monitor docker-sandbox; do
    mkdir -p "$SKILLS_DIR/$skill"
done

chown -R pi:pi /home/pi 2>/dev/null || true
ok "Directories created (skills: $SKILLS_DIR)"

# ── 12. udev rules for xArm ──────────────────────────────────────────────────
info "Installing xArm udev rules..."
cat > /etc/udev/rules.d/99-xarm.rules << 'UDEV'
# Hiwonder xArm 1.6 USB-Serial (CH340 chipset)
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", ATTRS{idProduct}=="7523", \
    SYMLINK+="ttyXARM", GROUP="dialout", MODE="0664", TAG+="uaccess"
# FTDI USB-serial (alternative adapter)
SUBSYSTEM=="tty", ATTRS{idVendor}=="0403", ATTRS{idProduct}=="6001", \
    SYMLINK+="ttyXARM", GROUP="dialout", MODE="0664", TAG+="uaccess"
# Generic USB serial — dialout group access
SUBSYSTEM=="tty", KERNEL=="ttyUSB*", GROUP="dialout", MODE="0664"
SUBSYSTEM=="tty", KERNEL=="ttyACM*", GROUP="dialout", MODE="0664"
UDEV
ok "xArm udev rules installed"

# ── 13. NeuroLinux .env configuration ────────────────────────────────────────
info "Writing .env configuration..."
cat > "$NEURO_HOME/.env" << ENVEOF
# NeuroLinux Pi Configuration — v${VERSION}
# Edit NIS_PROTOCOL_URL to point to your PC/H100 running NIS Protocol

# ── NIS Protocol (running on PC at 192.168.1.160:8000) ──
NIS_PROTOCOL_URL=${NIS_URL}

# ── NVIDIA Cosmos Stack (on H100 if available) ──
COSMOS_REASON_URL=${COSMOS_URL}
COSMOS_PREDICT_URL=http://localhost:8200
COSMOS_TRANSFER_URL=http://localhost:8300

# ── Hiwonder xArm 1.6 ──
XARM_PORT=/dev/ttyUSB0
XARM_MODEL=1.6
XARM_BAUD=115200

# ── Pi Camera 3 (IMX708) ──
CAMERA_ENABLED=true
CAMERA_WIDTH=1280
CAMERA_HEIGHT=720
CAMERA_FPS=30

# ── NeuroHub UI ──
NEUROHUB_PORT=3000

# ── NeuroLinux Core ──
NEUROLINUX_VERSION=${VERSION}
NEUROLINUX_PORT=8080
ENVEOF
ok ".env written (NIS Protocol URL: ${NIS_URL})"

# ── 14. systemd services ──────────────────────────────────────────────────────
info "Installing systemd services..."

# neurolinux-core (main edge API on port 8080)
cat > /etc/systemd/system/neurolinux-core.service << SVC
[Unit]
Description=NeuroLinux Core Edge API
After=network-online.target avahi-daemon.service redis.service
Wants=network-online.target redis.service

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory=${NEURO_HOME}
EnvironmentFile=-${NEURO_HOME}/.env
ExecStartPre=/bin/sleep 5
ExecStart=${NEURO_VENV}/bin/python3 ${NEURO_HOME}/neurolinux_core.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-core

[Install]
WantedBy=multi-user.target
SVC

# neurolinux-camera (Pi Camera MJPEG + Cosmos feed, port 8009)
cat > /etc/systemd/system/neurolinux-camera.service << SVC
[Unit]
Description=NeuroLinux Camera Pipeline (Pi Camera → Cosmos Vision)
After=neurolinux-core.service
Wants=neurolinux-core.service

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory=${NEURO_HOME}
EnvironmentFile=-${NEURO_HOME}/.env
ExecStartPre=/bin/sleep 12
ExecStart=${NEURO_VENV}/bin/python3 ${NEURO_HOME}/camera_cosmos_pipeline.py
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-camera

[Install]
WantedBy=multi-user.target
SVC

# neurohub-ui (Next.js standalone server on port 3000)
cat > /etc/systemd/system/neurohub-ui.service << SVC
[Unit]
Description=NeuroHub UI Dashboard (Next.js)
After=network-online.target neurolinux-core.service
Wants=network-online.target

[Service]
Type=simple
User=pi
Group=pi
WorkingDirectory=${NEUROHUB_UI}
Environment=NODE_ENV=production
Environment=PORT=3000
Environment=HOSTNAME=0.0.0.0
EnvironmentFile=-${NEURO_HOME}/.env
ExecStartPre=/bin/sleep 3
ExecStart=/usr/bin/node ${NEUROHUB_UI}/server.js
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurohub-ui

[Install]
WantedBy=multi-user.target
SVC

# neurolinux-agent (OpenClaw-style agentic API — port 8085)
cat > /etc/systemd/system/neurolinux-agent.service << SVC
[Unit]
Description=NeuroLinux Agent API (OpenClaw-style Gateway)
After=network-online.target redis.service
Wants=network-online.target redis.service

[Service]
Type=simple
User=pi
WorkingDirectory=${NEURO_HOME}
Environment=NIS_PROTOCOL_URL=${NIS_URL}
EnvironmentFile=-${NEURO_HOME}/.env
ExecStart=${NEURO_VENV}/bin/python3 ${NEURO_HOME}/neurolinux_agent.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-agent

[Install]
WantedBy=multi-user.target
SVC

# Enable all services
systemctl enable neurolinux-core.service   2>/dev/null || true
systemctl enable neurolinux-camera.service 2>/dev/null || true
systemctl enable neurohub-ui.service       2>/dev/null || true
systemctl enable neurolinux-agent.service  2>/dev/null || true
systemctl enable redis-server.service      2>/dev/null || true
systemctl enable avahi-daemon.service      2>/dev/null || true
systemctl enable docker.service            2>/dev/null || true
systemctl enable ssh                       2>/dev/null || true

# Disable things that conflict or aren't needed
systemctl disable nis-protocol.service    2>/dev/null || true
systemctl disable kiosk.service           2>/dev/null || true

ok "Services enabled: neurolinux-core, neurolinux-camera, neurohub-ui, neurolinux-agent, redis, docker, ssh"

# ── 15. Redis configuration (lightweight for Pi 5) ───────────────────────────
info "Configuring Redis..."
# Limit memory to 256MB and enable persistence
cat >> /etc/redis/redis.conf << 'REDISCFG'
maxmemory 256mb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000
REDISCFG
ok "Redis configured (256MB max)"

# ── 16. mDNS config (NeuroLinux.local) ───────────────────────────────────────
info "Configuring avahi mDNS..."
if [ -f /etc/avahi/avahi-daemon.conf ]; then
    sed -i 's/#host-name=.*/host-name=NeuroLinux/' /etc/avahi/avahi-daemon.conf 2>/dev/null || true
    sed -i 's/^host-name=.*/host-name=NeuroLinux/'  /etc/avahi/avahi-daemon.conf 2>/dev/null || true
fi
ok "mDNS hostname: NeuroLinux.local"

# ── 17. I2C and hardware kernel modules ──────────────────────────────────────
info "Enabling hardware kernel modules..."
grep -q "^i2c-dev"   /etc/modules || echo "i2c-dev"      >> /etc/modules
grep -q "^i2c-bcm"   /etc/modules || echo "i2c-bcm2835"  >> /etc/modules
grep -q "^spi-dev"   /etc/modules || echo "spi-dev"      >> /etc/modules
ok "Kernel modules configured"

# ── 18. SSH configuration ─────────────────────────────────────────────────────
info "Enabling SSH..."
systemctl enable ssh 2>/dev/null || true
# Allow password auth (for first setup)
sed -i 's/^#PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config 2>/dev/null || true
sed -i 's/^PasswordAuthentication no/PasswordAuthentication yes/' /etc/ssh/sshd_config 2>/dev/null || true
ok "SSH configured (password auth enabled)"

# ── 19. Permissions for pi user on all NeuroLinux files ──────────────────────
info "Setting file permissions..."
chown -R pi:pi "$NEURO_HOME" 2>/dev/null || true
chown -R pi:pi "$NEUROHUB_UI" 2>/dev/null || true
chmod +x "$NEURO_HOME"/*.py 2>/dev/null || true
chmod +x "$NEURO_HOME"/*.sh 2>/dev/null || true
chmod +x /usr/bin/neuroctl 2>/dev/null || true
chmod +x /usr/bin/neurolinux-setup 2>/dev/null || true
chmod +x /usr/bin/neurolinux-first-boot 2>/dev/null || true
chmod +x /usr/local/bin/neuroctl 2>/dev/null || true
ok "Permissions set"

# ── 20. Build info ────────────────────────────────────────────────────────────
info "Writing build info..."
mkdir -p /etc/neurolinux
cat > /etc/neurolinux/build-info.json << BINFO
{
  "version": "${VERSION}",
  "edition": "Desktop",
  "build_date": "$(date -Iseconds)",
  "platform": "Raspberry Pi 5",
  "base_os": "Raspberry Pi OS Bookworm Desktop arm64",
  "desktop": "LXDE/PIXEL",
  "camera": "Pi Camera 3 (IMX708)",
  "robot": "Hiwonder xArm 1.6",
  "nis_protocol": "4.0.1",
  "neurohub_ui": "Next.js 16 standalone",
  "node_version": "$(node --version 2>/dev/null || echo unknown)",
  "services": ["neurolinux-core", "neurolinux-camera", "neurohub-ui", "redis"],
  "builder": "neurolinux-image-builder-v0.7.0"
}
BINFO
ok "Build info written"

# ── 21. MOTD ──────────────────────────────────────────────────────────────────
cat > /etc/motd << 'MOTD'

╔══════════════════════════════════════════════════════════╗
║         NeuroLinux Pi 5 -- Edge AI Runtime v0.7         ║
║     Desktop  Camera  xArm  NIS Protocol  Cosmos         ║
╠══════════════════════════════════════════════════════════╣
║  Agent UI:  http://NeuroLinux.local:8085/               ║
║  Dashboard: http://NeuroLinux.local:3000                ║
║  Agent API: http://NeuroLinux.local:8085/agent/chat     ║
║  Core API:  http://NeuroLinux.local:8080/health         ║
║  Camera:    http://NeuroLinux.local:8009/stream         ║
║  Skills:    http://NeuroLinux.local:8085/skills         ║
║  SSH:       pi@NeuroLinux.local  (pw: neurolinux)       ║
╠══════════════════════════════════════════════════════════╣
║  journalctl -u neurolinux-agent -f   (agent logs)      ║
║  journalctl -u neurolinux-core -f    (core logs)       ║
║  neuroctl skills list                (list skills)      ║
║  docker ps                           (containers)       ║
╚══════════════════════════════════════════════════════════╝

MOTD

# ── 22. Cleanup ───────────────────────────────────────────────────────────────
info "Cleaning apt cache..."
apt-get clean
apt-get autoremove -y -q 2>/dev/null || true
rm -rf /var/lib/apt/lists/*
ok "Cache cleaned"

# Fix ownership one more time after all the root operations
chown -R pi:pi /home/pi 2>/dev/null || true

echo ""
echo -e "${G}════════════════════════════════════════════${NC}"
echo -e "${G}  NeuroLinux Desktop customization complete!${NC}"
echo -e "${G}════════════════════════════════════════════${NC}"
echo ""
echo "  Services: neurolinux-core, neurolinux-camera, neurohub-ui, redis, ssh"
echo "  Desktop:  LXDE auto-login → pi"
echo "  Autostart: NeuroHub Dashboard + NeuroLinux Panel"
echo ""
