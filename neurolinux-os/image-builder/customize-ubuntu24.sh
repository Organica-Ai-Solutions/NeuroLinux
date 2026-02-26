#!/bin/bash
# =============================================================================
#  NeuroLinux — customize-ubuntu24.sh  (v0.8.0 Ubuntu 24.04 LTS)
#  Runs INSIDE the Ubuntu 24.04 arm64 chroot on H100.
#
#  Installs:
#    ✓ Python 3.12 venv + all NeuroLinux Python deps
#    ✓ picamera2 + libcamera (apt — system package, not pip)
#    ✓ Redis server
#    ✓ Node.js 20 LTS + NeuroHub UI
#    ✓ Ollama (offline LLM)
#    ✓ Docker CE (ubuntu repo)
#    ✓ NeuroLinux systemd services
#    ✓ xArm udev + groups
#    ✓ avahi-daemon (neurolinux-pi.local mDNS)
#    ✓ SSH server
#    ✓ NIS Protocol .env config
# =============================================================================

set -e

NEURO_HOME="/opt/neurolinux"
NEURO_VENV="$NEURO_HOME/venv"
NEUROHUB_UI="/opt/neurohub-ui"
VERSION="${NEUROLINUX_VERSION:-0.8.0}"
NIS_URL="${NIS_PROTOCOL_URL:-http://192.168.1.160:8000}"
H100_REASON="${H100_REASON_URL:-http://192.168.1.200:8100}"
H100_PREDICT="${H100_PREDICT_URL:-http://192.168.1.200:8200}"

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; NC='\033[0m'
ok()   { echo -e "  ${G}✓${NC} $*"; }
info() { echo -e "  ${C}→${NC} $*"; }
warn() { echo -e "  ${Y}!${NC} $*"; }

echo ""
echo -e "${C}════════════════════════════════════════════════════${NC}"
echo -e "${C}  NeuroLinux Ubuntu 24.04 Customization v${VERSION}${NC}"
echo -e "${C}════════════════════════════════════════════════════${NC}"
echo ""

# ── 1. System update ──────────────────────────────────────────────────────────
info "Updating package list..."
apt-get update -q 2>&1 | tail -2

info "Installing core packages..."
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
    locales \
    ca-certificates gnupg lsb-release \
    2>&1 | tail -5
ok "Core packages installed"

# ── 2. Locale ─────────────────────────────────────────────────────────────────
info "Setting locale..."
locale-gen en_US.UTF-8 2>/dev/null || true
update-locale LANG=en_US.UTF-8 2>/dev/null || true
ok "Locale: en_US.UTF-8"

# ── 3. Node.js 20 LTS ─────────────────────────────────────────────────────────
info "Installing Node.js 20 LTS..."
curl -fsSL https://deb.nodesource.com/setup_20.x | bash - 2>&1 | tail -3
apt-get install -y -q nodejs 2>&1 | tail -2
NODE_VER=$(node --version 2>/dev/null || echo "not installed")
ok "Node.js: $NODE_VER"

# ── 4. Docker CE (Ubuntu repo) ────────────────────────────────────────────────
info "Installing Docker CE (Ubuntu 24.04 repo)..."
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    | gpg --dearmor -o /etc/apt/keyrings/docker.gpg 2>/dev/null
chmod a+r /etc/apt/keyrings/docker.gpg

. /etc/os-release
echo "deb [arch=arm64 signed-by=/etc/apt/keyrings/docker.gpg] \
https://download.docker.com/linux/ubuntu ${VERSION_CODENAME} stable" \
    > /etc/apt/sources.list.d/docker.list

apt-get update -q 2>&1 | tail -2
apt-get install -y -q \
    docker-ce docker-ce-cli containerd.io \
    docker-buildx-plugin docker-compose-plugin \
    2>&1 | tail -3
systemctl enable docker 2>/dev/null || true
ok "Docker CE installed"

# ── 5. Python venv ────────────────────────────────────────────────────────────
info "Creating Python venv at $NEURO_VENV..."
mkdir -p "$NEURO_HOME"
python3 -m venv "$NEURO_VENV" --system-site-packages
"$NEURO_VENV/bin/pip" install --upgrade pip -q

info "Installing Python requirements..."
if [ -f "$NEURO_HOME/requirements.txt" ]; then
    "$NEURO_VENV/bin/pip" install -r "$NEURO_HOME/requirements.txt" -q 2>&1 | tail -5
    ok "Python requirements installed"
else
    warn "requirements.txt not found — installing core packages only"
    "$NEURO_VENV/bin/pip" install -q \
        fastapi uvicorn[standard] httpx \
        numpy pillow pyyaml \
        pyserial aiofiles \
        pydantic python-dotenv \
        redis>=4.5.0 \
        2>&1 | tail -3
fi

# ── 6. NeuroHub UI (Node.js standalone) ───────────────────────────────────────
info "Setting up NeuroHub UI..."
if [ -d "$NEUROHUB_UI" ]; then
    ok "NeuroHub UI already in overlay: $NEUROHUB_UI"
else
    warn "NeuroHub UI not found at $NEUROHUB_UI — will be served from agent static dir"
fi

# ── 7. Ollama (offline LLM) ───────────────────────────────────────────────────
info "Installing Ollama..."
curl -fsSL https://ollama.ai/install.sh | sh 2>&1 | tail -3 || \
    warn "Ollama install failed — will install on first boot"
ok "Ollama ready (model pulled on first boot)"

# ── 8. systemd services ───────────────────────────────────────────────────────
info "Enabling systemd services..."
SERVICES=(
    redis-server
    avahi-daemon
    ssh
    docker
    neurolinux-camera
    neurolinux-agent
)
for svc in "${SERVICES[@]}"; do
    systemctl enable "$svc" 2>/dev/null && ok "  enabled: $svc" || warn "  not found: $svc"
done

# Disable cloud-init after first run (speeds up subsequent boots)
touch /etc/cloud/cloud-init.disabled 2>/dev/null || true

# ── 9. pi user setup ──────────────────────────────────────────────────────────
info "Setting up pi user..."
id pi &>/dev/null || useradd -m -s /bin/bash -G sudo pi
echo "pi:neurolinux" | chpasswd
usermod -aG video,dialout,i2c,gpio,plugdev,render,docker pi 2>/dev/null || true
# Passwordless sudo
echo "pi ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/pi
chmod 440 /etc/sudoers.d/pi
ok "User pi configured (password: neurolinux)"

# ── 10. SSH server ────────────────────────────────────────────────────────────
info "Configuring SSH..."
sed -i 's/#PasswordAuthentication yes/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/PasswordAuthentication no/PasswordAuthentication yes/' /etc/ssh/sshd_config
ok "SSH: password auth enabled"

# ── 11. mDNS hostname ─────────────────────────────────────────────────────────
info "Setting hostname to neurolinux-pi..."
echo "neurolinux-pi" > /etc/hostname
echo "127.0.1.1  neurolinux-pi neurolinux" >> /etc/hosts
ok "Hostname: neurolinux-pi (neurolinux-pi.local via avahi)"

# ── 12. NIS Protocol .env ─────────────────────────────────────────────────────
info "Writing NIS Protocol .env..."
cat > "$NEURO_HOME/.env" << ENVEOF
# NeuroLinux v${VERSION} Configuration
NIS_PROTOCOL_URL=${NIS_URL}
NIS_PROTOCOL_WS_URL=${NIS_URL/http/ws}
H100_REASON_URL=${H100_REASON}
H100_PREDICT_URL=${H100_PREDICT}
COSMOS_REASON_URL=${H100_REASON}
COSMOS_PREDICT_URL=${H100_PREDICT}
XARM_PORT=/dev/xarm
CAMERA_ENABLED=true
NEUROLINUX_VERSION=${VERSION}
ENVEOF
ok ".env written: NIS=$NIS_URL  H100=$H100_REASON"

# ── 13. Directory permissions ─────────────────────────────────────────────────
info "Setting permissions..."
mkdir -p "$NEURO_HOME/static" "$NEURO_HOME/skills" "$NEURO_HOME/data" \
         /var/log/neurolinux /etc/neurolinux
chown -R pi:pi "$NEURO_HOME" /var/log/neurolinux /etc/neurolinux 2>/dev/null || true
chmod +x "$NEURO_HOME/first-boot.sh" 2>/dev/null || true
ok "Permissions set"

# ── 14. first-boot service ────────────────────────────────────────────────────
info "Enabling first-boot service..."
systemctl enable first-boot 2>/dev/null || warn "first-boot.service not found"

# ── 15. Cleanup ───────────────────────────────────────────────────────────────
info "Cleaning up..."
apt-get clean -q
rm -rf /var/lib/apt/lists/* /tmp/*.deb /tmp/customize.sh
ok "Cleanup done"

echo ""
echo -e "${G}════════════════════════════════════════════════════${NC}"
echo -e "${G}  Ubuntu 24.04 customization complete!${NC}"
echo -e "${G}  Version: ${VERSION}${NC}"
echo -e "${G}  NIS URL: ${NIS_URL}${NC}"
echo -e "${G}  H100:    ${H100_REASON}${NC}"
echo -e "${G}════════════════════════════════════════════════════${NC}"
echo ""
