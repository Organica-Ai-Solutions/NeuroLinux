#!/bin/bash
# ═══════════════════════════════════════════════════════════════════
#  NeuroLinux Ubuntu 24.04 DESKTOP Image Builder
#  Raspberry Pi 5 — Full Desktop + NeuroHub UI + All Services
#
#  Baked in (zero apt/pip on first boot):
#    - Ubuntu 24.04 Desktop (GNOME, Wayland, Chromium kiosk)
#    - ALL 42 Python overlay files pre-installed
#    - Python venv with fastapi/uvicorn/httpx/etc pre-installed
#    - NeuroHub UI (Next.js, pre-built, port 3000)
#    - neurolinux_agent.py (port 8085) + neurolinux_core.py (port 8080)
#    - All systemd services enabled
#    - GNOME auto-login as user 'neuro' (pass: neurolinux)
#    - Chromium kiosk → http://localhost:3000 on boot
#
#  Produces: neurolinux-ubuntu-24.04-desktop-pi5.img.xz
#  Flash:    Raspberry Pi Imager → "Use custom image"
#  Run on:   H100 or any Linux x86_64 with sudo + qemu-user-static
# ═══════════════════════════════════════════════════════════════════
set -euo pipefail

UBUNTU_URL="https://cdimage.ubuntu.com/releases/24.04/release/ubuntu-24.04.4-preinstalled-desktop-arm64+raspi.img.xz"
BASE_IMG="ubuntu-24.04.4-preinstalled-desktop-arm64+raspi.img"
OUT_IMG="neurolinux-ubuntu-24.04-desktop-pi5.img"
OUT_XZ="${OUT_IMG}.xz"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OVERLAY_DIR="$SCRIPT_DIR/neurolinux-os/buildroot/board/neurolinux/overlay"
UI_SRC="$SCRIPT_DIR/phase4-distributed/neurohub-ui"
NIS_URL="http://172.16.1.83:8000"
H100_IP="172.16.1.83"
NEUROLINUX_VERSION="1.0.0"
NEUROLINUX_CODENAME="Cortex"
R="/mnt/neurolinux-root"
LOOP=""

G='\033[0;32m'; Y='\033[1;33m'; RR='\033[0;31m'; B='\033[0;34m'; N='\033[0m'
ok()   { echo -e "${G}  ✅ $*${N}"; }
info() { echo -e "${B}  → $*${N}"; }
warn() { echo -e "${Y}  ⚠  $*${N}"; }
fail() { echo -e "${RR}  ❌ $*${N}"; exit 1; }
step() { echo -e "\n${B}══════════════════════════════════════════${N}"; \
         echo -e "${B}  [$1] $2${N}"; \
         echo -e "${B}══════════════════════════════════════════${N}"; }

cleanup() {
    info "Cleanup..."
    umount "$R/dev/pts"       2>/dev/null || true
    umount "$R/dev"           2>/dev/null || true
    umount "$R/sys"           2>/dev/null || true
    umount "$R/proc"          2>/dev/null || true
    umount "$R/boot/firmware" 2>/dev/null || true
    umount "$R/boot"          2>/dev/null || true
    umount "$R"               2>/dev/null || true
    [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null || true
}
trap cleanup EXIT

[[ $EUID -ne 0 ]] && fail "Run as root: sudo bash build_ubuntu_image.sh"

# ── Step 0: Host dependencies ─────────────────────────────────────
step "0" "Host build dependencies"
apt-get install -y -q kpartx xz-utils wget parted e2fsprogs \
    qemu-user-static binfmt-support rsync 2>/dev/null || true
update-binfmts --enable qemu-aarch64 2>/dev/null || true
for cmd in wget xz losetup parted chroot rsync; do
    command -v "$cmd" &>/dev/null && ok "$cmd" || fail "Missing: $cmd — install it first"
done

# ── Step 1: Download Ubuntu 24.04 Desktop ────────────────────────
step "1" "Ubuntu 24.04 Desktop base (~3.5GB download)"
if [ -f "$BASE_IMG" ]; then
    ok "Already extracted: $BASE_IMG ($(du -h "$BASE_IMG" | cut -f1))"
elif [ -f "${BASE_IMG}.xz" ]; then
    info "Extracting..."
    xz -dk "${BASE_IMG}.xz"
    ok "Extracted: $(du -h "$BASE_IMG" | cut -f1)"
else
    info "Downloading Ubuntu 24.04 Desktop for Pi 5..."
    wget -c --progress=bar:force "$UBUNTU_URL" -O "${BASE_IMG}.xz"
    info "Extracting..."
    xz -dk "${BASE_IMG}.xz"
    ok "Done: $(du -h "$BASE_IMG" | cut -f1)"
fi

# ── Step 2: Expand image (+8GB) ───────────────────────────────────
step "2" "Expanding image (+8GB for packages + UI)"
cp "$BASE_IMG" "$OUT_IMG"
truncate -s +8G "$OUT_IMG"
LOOP=$(losetup --find --show --partscan "$OUT_IMG")
ok "Loop: $LOOP"
# Find the ext4 root partition number
PART_NUM=$(parted -s "$LOOP" print | awk '/ext4/{print $1}' | tail -1)
info "Expanding partition $PART_NUM..."
parted -s "$LOOP" resizepart "$PART_NUM" 100%
e2fsck -f "${LOOP}p${PART_NUM}" -y 2>/dev/null || true
resize2fs "${LOOP}p${PART_NUM}"
ok "Partition $PART_NUM expanded"

# ── Step 3: Mount ─────────────────────────────────────────────────
step "3" "Mounting image"
mkdir -p "$R"
mount "${LOOP}p${PART_NUM}" "$R"
# Mount boot partition
if [ -e "${LOOP}p1" ]; then
    mkdir -p "$R/boot/firmware"
    mount "${LOOP}p1" "$R/boot/firmware" 2>/dev/null || true
fi
# Bind mounts for chroot
mount --bind /proc    "$R/proc"
mount --bind /sys     "$R/sys"
mount --bind /dev     "$R/dev"
mount --bind /dev/pts "$R/dev/pts"
# QEMU for ARM64 chroot on x86_64 host
cp /usr/bin/qemu-aarch64-static "$R/usr/bin/" 2>/dev/null || true
# FIX: Copy host resolv.conf so apt works inside chroot
cp /etc/resolv.conf "$R/etc/resolv.conf" 2>/dev/null || true
ok "Mounted $R"

# ── Step 4: Install system packages in chroot ─────────────────────
step "4" "Installing system packages in chroot (~5 min)"
chroot "$R" /bin/bash << 'CHROOT_PKG'
export DEBIAN_FRONTEND=noninteractive
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Update apt (DNS now works via copied resolv.conf)
apt-get update -q 2>&1 | grep -E "^(Err|W:)" || true
# Install python3-venv (critical — was missing before)
apt-get install -y -q \
    python3-pip python3-venv python3-dev \
    python3-opencv \
    nodejs npm \
    openssh-server \
    avahi-daemon avahi-utils \
    redis-server \
    i2c-tools v4l-utils \
    git curl wget jq \
    can-utils usbutils \
    2>&1 | grep -E "^(Err|Setting up)" || true
# Enable SSH
systemctl enable ssh 2>/dev/null || systemctl enable openssh-server 2>/dev/null || true
# Allow SSH password auth
sed -i 's/^#*PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config
sed -i 's/^#*PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config
echo 'PasswordAuthentication yes' >> /etc/ssh/sshd_config
# Verify critical packages
python3 -m venv --help >/dev/null 2>&1 && echo "✅ python3-venv OK" || apt-get install -y python3.12-venv -q
node --version && echo "✅ nodejs: $(node --version)" || echo "⚠ nodejs missing"
firefox --version 2>/dev/null && echo "✅ firefox OK" || echo "⚠ firefox missing (snap — OK on desktop)"
CHROOT_PKG
ok "System packages installed"

# ── Step 5: Copy ALL NeuroLinux overlay files ─────────────────────
step "5" "Copying NeuroLinux overlay (42 Python files + services)"
OPT_SRC="$OVERLAY_DIR/opt/neurolinux"
ETC_SRC="$OVERLAY_DIR/etc/systemd/system"

# Create all required directories
mkdir -p "$R/opt/neurolinux/static"   "$R/opt/neurolinux/drivers" \
         "$R/opt/neurolinux/skills"   "$R/opt/neurolinux/sessions" \
         "$R/opt/neurolinux/data"     "$R/opt/neurolinux/agents" \
         "$R/opt/neurolinux/hardware" "$R/opt/neurolinux/runner" \
         "$R/etc/neurolinux"          "$R/var/log/neurolinux"

# Copy entire overlay (all .py files, static/, drivers/, etc.)
rsync -a --exclude='*.pyc' --exclude='__pycache__' \
    "$OPT_SRC/" "$R/opt/neurolinux/" 2>/dev/null || \
    cp -r "$OPT_SRC/"* "$R/opt/neurolinux/"

PY_COUNT=$(ls "$R/opt/neurolinux/"*.py 2>/dev/null | wc -l)
ok "Copied $PY_COUNT Python files"

# Copy ALL systemd services
for svc in "$ETC_SRC"/*.service; do
    [ -f "$svc" ] && cp "$svc" "$R/etc/systemd/system/"
done
SVC_COUNT=$(ls "$R/etc/systemd/system/"*.service 2>/dev/null | wc -l)
ok "Copied $SVC_COUNT systemd services"

# ── Step 6: Install Python venv in chroot ─────────────────────────
step "6" "Installing Python venv packages (~5 min)"
chroot "$R" /bin/bash << 'CHROOT_PIP'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Create venv with system site packages (gets opencv, libcamera etc)
python3 -m venv /opt/neurolinux/venv --system-site-packages
/opt/neurolinux/venv/bin/pip install --upgrade pip -q
/opt/neurolinux/venv/bin/pip install -q \
    "fastapi>=0.100" "uvicorn[standard]" httpx \
    python-multipart aiofiles \
    "pydantic>=2.0" python-dotenv \
    pyserial numpy pillow \
    structlog redis toml pyyaml \
    websockets
VER=$(/opt/neurolinux/venv/bin/python3 -c "import fastapi; print(fastapi.__version__)" 2>/dev/null || echo "unknown")
echo "✅ venv ready — fastapi $VER"
CHROOT_PIP
ok "Python venv ready"

# ── Step 7: Build NeuroHub UI (Next.js) ───────────────────────────
step "7" "Building NeuroHub UI (Next.js → standalone)"
if [ -d "$UI_SRC" ] && [ -f "$UI_SRC/package.json" ]; then
    mkdir -p "$R/opt/neurolinux/neurohub-ui"
    rsync -a --exclude=node_modules --exclude=.next --exclude=.git \
        "$UI_SRC/" "$R/opt/neurolinux/neurohub-ui/"

    # Patch next.config.ts to add standalone output (required for server.js)
    NEXT_CFG="$R/opt/neurolinux/neurohub-ui/next.config.ts"
    if ! grep -q "standalone" "$NEXT_CFG" 2>/dev/null; then
        # Inject output: 'standalone' into next config
        sed -i "s/const nextConfig/const nextConfig: import('next').NextConfig = { output: 'standalone' };\nconst _unused/" "$NEXT_CFG" 2>/dev/null || \
        cat > "$NEXT_CFG" << 'NEXTEOF'
import type { NextConfig } from "next";
const nextConfig: NextConfig = {
  output: "standalone",
};
export default nextConfig;
NEXTEOF
        ok "next.config.ts patched for standalone output"
    fi

    chroot "$R" /bin/bash << 'CHROOT_UI'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
cd /opt/neurolinux/neurohub-ui
echo "→ npm install..."
npm install 2>&1 | tail -3
echo "→ npm run build..."
npm run build 2>&1 | tail -8
# Copy static assets to standalone
if [ -d ".next/standalone" ]; then
    cp -r .next/static .next/standalone/.next/static 2>/dev/null || true
    cp -r public .next/standalone/public 2>/dev/null || true
    echo "✅ Next.js standalone build done"
else
    echo "⚠ standalone dir not found — will use next start fallback"
fi
CHROOT_UI
    ok "NeuroHub UI built"
else
    warn "neurohub-ui source not found at $UI_SRC — skipping (agent UI at :8085 still works)"
fi

# ── Step 8: Write .env ────────────────────────────────────────────
step "8" "Writing /opt/neurolinux/.env"
cat > "$R/opt/neurolinux/.env" << ENVEOF
# NeuroLinux OS v${NEUROLINUX_VERSION} — Edge AI & Robotics OS
# Auto-generated by build_ubuntu_image.sh — do not edit manually
NIS_PROTOCOL_URL=${NIS_URL}
H100_IP=${H100_IP}
H100_REASON_URL=http://${H100_IP}:8100
H100_PREDICT_URL=http://${H100_IP}:8200
H100_TRANSFER_URL=http://${H100_IP}:8300
NEUROLINUX_VERSION=${NEUROLINUX_VERSION}
NEUROLINUX_PORT=8085
PYTHONUNBUFFERED=1
PYTHONPATH=/opt/neurolinux
ENVEOF
ok "NIS_PROTOCOL_URL=${NIS_URL}"

# ── Step 9: Write/fix systemd service files ───────────────────────
step "9" "Writing systemd service files"

# Fix all existing services: replace User=pi → User=neuro
sed -i 's/^User=pi$/User=neuro/g; s/^Group=pi$/Group=neuro/g' \
    "$R/etc/systemd/system/"*.service 2>/dev/null || true

# neurolinux-agent (port 8085) — main agent
cat > "$R/etc/systemd/system/neurolinux-agent.service" << 'EOF'
[Unit]
Description=NeuroLinux Agent Gateway v2
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-agent

[Install]
WantedBy=multi-user.target
EOF

# neurolinux-core (port 8080)
cat > "$R/etc/systemd/system/neurolinux-core.service" << 'EOF'
[Unit]
Description=NeuroLinux Core Service
After=network.target redis.service

[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux
EnvironmentFile=-/opt/neurolinux/.env
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_core.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# neurohub-ui (port 3000) — Next.js
cat > "$R/etc/systemd/system/neurohub-ui.service" << 'EOF'
[Unit]
Description=NeuroHub Web UI (Next.js)
After=network.target neurolinux-agent.service

[Service]
Type=simple
User=neuro
WorkingDirectory=/opt/neurolinux/neurohub-ui
Environment=NODE_ENV=production
Environment=PORT=3000
ExecStart=/bin/bash -c 'if [ -f .next/standalone/server.js ]; then node .next/standalone/server.js; else npx next start -p 3000; fi'
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# kiosk — Firefox fullscreen → NeuroHub UI
cat > "$R/etc/systemd/system/kiosk.service" << 'EOF'
[Unit]
Description=NeuroLinux Kiosk (Firefox → NeuroHub)
After=graphical.target neurohub-ui.service
Wants=neurohub-ui.service graphical-session.target

[Service]
Type=simple
User=neuro
Environment=DISPLAY=:0
Environment=WAYLAND_DISPLAY=wayland-0
Environment=XDG_RUNTIME_DIR=/run/user/1000
ExecStartPre=/bin/bash -c 'for i in $(seq 1 30); do curl -sf http://localhost:3000 >/dev/null 2>&1 && exit 0; sleep 2; done; exit 0'
ExecStart=/usr/bin/firefox --kiosk http://localhost:3000
Restart=on-failure
RestartSec=10

[Install]
WantedBy=graphical.target
EOF

ok "Service files written"

# ── Step 9b: NeuroLinux OS Identity ──────────────────────────────
step "9b" "Branding OS as NeuroLinux"

# Override /etc/os-release
cat > "$R/etc/os-release" << OSEOF
NAME="NeuroLinux"
VERSION="${NEUROLINUX_VERSION} (${NEUROLINUX_CODENAME})"
ID=neurolinux
ID_LIKE=ubuntu
PRETTY_NAME="NeuroLinux ${NEUROLINUX_VERSION} ${NEUROLINUX_CODENAME}"
VERSION_ID="${NEUROLINUX_VERSION}"
HOME_URL="https://github.com/Organica-Ai-Solutions/NIS_Protocol"
SUPPORT_URL="https://github.com/Organica-Ai-Solutions/NIS_Protocol"
BUG_REPORT_URL="https://github.com/Organica-Ai-Solutions/NIS_Protocol/issues"
UBUNTU_CODENAME=noble
OSEOF

# MOTD — shown on SSH login
mkdir -p "$R/etc/update-motd.d"
# Disable default Ubuntu motd scripts
chmod -x "$R/etc/update-motd.d/"* 2>/dev/null || true
cat > "$R/etc/update-motd.d/00-neurolinux" << 'MOTDEOF'
#!/bin/bash
echo ""
echo "  ███╗   ██╗███████╗██╗   ██╗██████╗  ██████╗ "
echo "  ████╗  ██║██╔════╝██║   ██║██╔══██╗██╔═══██╗"
echo "  ██╔██╗ ██║█████╗  ██║   ██║██████╔╝██║   ██║"
echo "  ██║╚██╗██║██╔══╝  ██║   ██║██╔══██╗██║   ██║"
echo "  ██║ ╚████║███████╗╚██████╔╝██║  ██║╚██████╔╝"
echo "  ╚═╝  ╚═══╝╚══════╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ "
echo ""
echo "  NeuroLinux Edge AI & Robotics OS v$(cat /opt/neurolinux/.env | grep NEUROLINUX_VERSION | cut -d= -f2)"
echo "  NIS Protocol v4.0 — Powered by Organica AI Solutions"
echo ""
echo "  Services:  systemctl status neurolinux-agent neurohub-ui neurolinux-core"
echo "  Agent API: http://localhost:8085/health"
echo "  NeuroHub:  http://localhost:3000"
echo "  H100:      $(cat /opt/neurolinux/.env | grep NIS_PROTOCOL_URL | cut -d= -f2)"
echo ""
MOTDEOF
chmod +x "$R/etc/update-motd.d/00-neurolinux"

# /etc/hostname
echo "neurolinux-pi" > "$R/etc/hostname"

# /etc/hosts
cat > "$R/etc/hosts" << 'HOSTSEOF'
127.0.0.1   localhost
127.0.1.1   neurolinux-pi
::1         localhost ip6-localhost ip6-loopback
ff02::1     ip6-allnodes
ff02::2     ip6-allrouters
HOSTSEOF

ok "OS branded as NeuroLinux ${NEUROLINUX_VERSION}"

# ── Step 10: Create user 'neuro', GNOME auto-login, enable services
step "10" "User setup + GNOME auto-login + enabling services"

# Create user neuro inside chroot
chroot "$R" /bin/bash << 'CHROOT_USER'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
# Create user if not exists
id neuro &>/dev/null || useradd -m -s /bin/bash \
    -G adm,dialout,cdrom,sudo,audio,video,plugdev,games,users,input,netdev \
    neuro 2>/dev/null || true
# Set password using openssl hash (avoids PAM issues in chroot)
HASH=$(openssl passwd -6 "neurolinux")
usermod -p "$HASH" neuro 2>/dev/null || echo "neuro:neurolinux" | chpasswd || true
# Passwordless sudo
echo "neuro ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/neuro
chmod 440 /etc/sudoers.d/neuro
echo "✅ user neuro ready"
CHROOT_USER

# GNOME auto-login
mkdir -p "$R/etc/gdm3"
cat > "$R/etc/gdm3/custom.conf" << 'EOF'
[daemon]
AutomaticLoginEnable=true
AutomaticLogin=neuro

[security]

[xdmcp]

[chooser]

[debug]
EOF
ok "GNOME auto-login: neuro"

# Enable services inside chroot
chroot "$R" /bin/bash << 'CHROOT_SVC'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
for svc in neurolinux-agent neurolinux-core neurohub-ui camera avahi-daemon redis-server; do
    systemctl enable ${svc}.service 2>/dev/null && echo "  enabled: $svc" || echo "  skip: $svc"
done
# kiosk runs under graphical.target
systemctl enable kiosk.service 2>/dev/null && echo "  enabled: kiosk" || true
echo "✅ services enabled"
CHROOT_SVC
ok "Services enabled"

# ── Step 11: Permissions ──────────────────────────────────────────
step "11" "Setting permissions"
chroot "$R" /bin/bash << 'CHROOT_PERM'
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
chown -R neuro:neuro /opt/neurolinux 2>/dev/null || true
chmod -R 755 /opt/neurolinux
chmod +x /opt/neurolinux/*.py 2>/dev/null || true
chmod +x /opt/neurolinux/first-boot.sh 2>/dev/null || true
echo "✅ permissions set"
CHROOT_PERM
ok "Permissions set"

# ── Step 12: cloud-init user-data ─────────────────────────────────
step "12" "cloud-init user-data (minimal — user already created)"
BOOT_FW="$R/boot/firmware"
[ -d "$BOOT_FW" ] || BOOT_FW="$R/boot"

cat > "$BOOT_FW/user-data" << 'USEREOF'
#cloud-config
hostname: neurolinux-pi
manage_etc_hosts: true
ssh_pwauth: true
package_update: false
package_upgrade: false
USEREOF

cat > "$BOOT_FW/meta-data" << 'METAEOF'
instance-id: neurolinux-pi-001
local-hostname: neurolinux-pi
METAEOF
ok "cloud-init written"

# ── Step 13: Cleanup resolv.conf (restore original) ───────────────
step "13" "Restoring resolv.conf"
# Restore original symlink (Ubuntu uses systemd-resolved)
rm -f "$R/etc/resolv.conf"
ln -sf /run/systemd/resolve/stub-resolv.conf "$R/etc/resolv.conf" 2>/dev/null || true
ok "resolv.conf restored"

# ── Step 14: Unmount ──────────────────────────────────────────────
step "14" "Unmounting"
sync
umount "$R/dev/pts"       2>/dev/null || true
umount "$R/dev"           2>/dev/null || true
umount "$R/sys"           2>/dev/null || true
umount "$R/proc"          2>/dev/null || true
umount "$R/boot/firmware" 2>/dev/null || true
umount "$R/boot"          2>/dev/null || true
umount "$R"               2>/dev/null || true
losetup -d "$LOOP"        2>/dev/null || true
LOOP=""
ok "Unmounted cleanly"

# ── Step 15: Compress ─────────────────────────────────────────────
step "15" "Compressing image (~5 min)"
info "xz compressing $OUT_IMG → $OUT_XZ ..."
xz -T0 -3 --keep "$OUT_IMG"
[ "${OUT_IMG}.xz" != "$OUT_XZ" ] && mv "${OUT_IMG}.xz" "$OUT_XZ" 2>/dev/null || true
RAW=$(du -h "$OUT_IMG" | cut -f1)
XZ=$(du -h "$OUT_XZ"   | cut -f1)
ok "Done: $OUT_XZ  ($XZ compressed, $RAW raw)"

echo ""
echo -e "${G}══════════════════════════════════════════════════════${N}"
echo -e "${G}  ✅ NeuroLinux Ubuntu 24.04 Desktop Image Ready!${N}"
echo -e "${G}══════════════════════════════════════════════════════${N}"
echo ""
echo "  Image: $SCRIPT_DIR/$OUT_XZ"
echo ""
echo "  Flash: Raspberry Pi Imager → 'Use custom image'"
echo "         OR: xzcat $OUT_XZ | sudo dd of=/dev/sdX bs=4M status=progress"
echo ""
echo "  On first boot:"
echo "    → GNOME desktop auto-opens as user 'neuro'"
echo "    → Chromium kiosk opens http://localhost:3000 (NeuroHub UI)"
echo "    → SSH: ssh neuro@neurolinux-pi.local  (pass: neurolinux)"
echo "    → Agent API: http://neurolinux-pi.local:8085/health"
echo "    → Core API:  http://neurolinux-pi.local:8080/health"
echo "    → NeuroHub:  http://neurolinux-pi.local:3000"
echo ""
echo "  Add WiFi before flashing (edit bootfs/network-config):"
echo "    Or use: nmcli dev wifi connect SSID password PASS"
echo ""
