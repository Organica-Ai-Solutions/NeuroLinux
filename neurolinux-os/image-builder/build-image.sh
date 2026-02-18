#!/bin/bash
# =============================================================================
#  NeuroLinux Image Builder — build-image.sh  (v0.7.0 Full Desktop)
#  Runs INSIDE the Docker builder container.
#
#  What it does:
#    1. Downloads Raspberry Pi OS Bookworm DESKTOP arm64 (full LXDE/PIXEL)
#    2. Expands the image to 14 GB to fit the full stack
#    3. Mounts both partitions (boot + rootfs)
#    4. Installs QEMU into the rootfs for arm64 chroot
#    5. Copies NeuroLinux overlay (Python services, systemd, CLI tools,
#       pre-built NeuroHub UI, neurolinux-panel.py, wallpapers)
#    6. Runs customize-rootfs.sh INSIDE the Pi environment
#    7. Applies Pi 5 boot config (camera, uart, I2C, gpu_mem=256 for display)
#    8. Unmounts cleanly and compresses to .img.xz
#    9. Writes SHA256 checksum
#
#  Output: /output/neurolinux-pi5-v0.7.0-YYYYMMDD.img.xz
# =============================================================================

set -euo pipefail

# ── Config ────────────────────────────────────────────────────────────────────
NEUROLINUX_VERSION="${NEUROLINUX_VERSION:-0.7.0}"
OUTPUT_DIR="/output"
BUILD_DIR="/tmp/neurolinux-build"
MOUNT_BOOT="${BUILD_DIR}/boot"
MOUNT_ROOT="${BUILD_DIR}/rootfs"

# Raspberry Pi OS Bookworm DESKTOP 64-bit (arm64) — FULL DESKTOP, not Lite
# Includes LXDE/PIXEL desktop, Chromium browser, file manager, etc.
# Check latest at: https://downloads.raspberrypi.com/raspios_arm64/images/
PI_OS_URL="${PI_OS_URL:-https://downloads.raspberrypi.com/raspios_arm64/images/raspios_arm64-2024-11-19/2024-11-19-raspios-bookworm-arm64.img.xz}"
PI_OS_SHA="${PI_OS_SHA:-}"   # optional — set to enforce checksum
PI_OS_XZ="${BUILD_DIR}/raspios-desktop.img.xz"
PI_OS_IMG="${BUILD_DIR}/raspios-desktop.img"
NEURO_IMG="${BUILD_DIR}/neurolinux.img"

# Final output image size — Desktop starts at ~4 GB; 14 GB gives plenty of room
# for Node.js, NeuroHub UI, Python packages, models, logs.
IMAGE_SIZE_MB=14336   # 14 GB

# Colors
R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; B='\033[1;34m'; NC='\033[0m'
info()    { echo -e "${C}[BUILD]${NC} $*"; }
success() { echo -e "${G}[OK]${NC}   $*"; }
warn()    { echo -e "${Y}[WARN]${NC} $*"; }
error()   { echo -e "${R}[ERR]${NC}  $*"; exit 1; }
step()    { echo -e "\n${B}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; \
            echo -e "${B}  STEP: $*${NC}"; \
            echo -e "${B}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; }

DATE_TAG=$(date +%Y%m%d)
FINAL_NAME="neurolinux-pi5-v${NEUROLINUX_VERSION}-${DATE_TAG}"
FINAL_IMG="${OUTPUT_DIR}/${FINAL_NAME}.img"
FINAL_XZ="${FINAL_IMG}.xz"

# ── Banner ────────────────────────────────────────────────────────────────────
echo -e "${B}"
echo "╔══════════════════════════════════════════════════════════╗"
echo "║     NeuroLinux OS Image Builder v${NEUROLINUX_VERSION} (Desktop)      ║"
echo "║  Pi 5 · Desktop · Camera · xArm · NIS Protocol · AI    ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo "  Base:   Pi OS Bookworm Desktop arm64 (LXDE/PIXEL)"
echo "  Output: ${FINAL_NAME}.img.xz"
echo "  Size:   ${IMAGE_SIZE_MB} MB (${IMAGE_SIZE_MB/1024} GB)"
echo "  Build:  $(date)"
echo ""

mkdir -p "$BUILD_DIR" "$MOUNT_BOOT" "$MOUNT_ROOT" "$OUTPUT_DIR"

# ── STEP 1: Enable arm64 binfmt ───────────────────────────────────────────────
step "Enable arm64 binfmt (QEMU)"
if [ -d /proc/sys/fs/binfmt_misc ]; then
    mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc 2>/dev/null || true
fi
update-binfmts --enable qemu-aarch64 2>/dev/null || true
success "arm64 binfmt ready"

# ── STEP 2: Download Pi OS Desktop ────────────────────────────────────────────
step "Download Raspberry Pi OS Bookworm Desktop arm64"

if [ -f "$PI_OS_XZ" ]; then
    info "Cached image found: $PI_OS_XZ ($(du -sh $PI_OS_XZ | cut -f1))"
else
    info "Downloading Pi OS Desktop (~1.2 GB)..."
    info "URL: $PI_OS_URL"
    wget -q --show-progress -O "$PI_OS_XZ" "$PI_OS_URL" || \
    curl -L --progress-bar -o "$PI_OS_XZ" "$PI_OS_URL"
fi

if [ -n "$PI_OS_SHA" ]; then
    info "Verifying SHA256..."
    echo "${PI_OS_SHA}  ${PI_OS_XZ}" | sha256sum -c - || error "Checksum mismatch!"
fi

success "Downloaded: $(du -sh $PI_OS_XZ | cut -f1)"

# ── STEP 3: Extract image ─────────────────────────────────────────────────────
step "Extract .img.xz"
info "Extracting desktop image (may take 3-5 minutes)..."
XZ_TMP="${BUILD_DIR}/extract-tmp.img.xz"
cp "$PI_OS_XZ" "$XZ_TMP"
xz -d "$XZ_TMP" -T0
mv "${XZ_TMP%.xz}" "$PI_OS_IMG"
success "Extracted: $(du -sh $PI_OS_IMG | cut -f1)"

# ── STEP 4: Expand image ──────────────────────────────────────────────────────
step "Expand image to ${IMAGE_SIZE_MB} MB"
cp "$PI_OS_IMG" "$NEURO_IMG"
CURRENT_MB=$(( $(stat -c%s "$NEURO_IMG") / 1024 / 1024 ))
info "Current size: ${CURRENT_MB} MB  →  expanding to ${IMAGE_SIZE_MB} MB"
dd if=/dev/zero bs=1M count=$(( IMAGE_SIZE_MB - CURRENT_MB )) >> "$NEURO_IMG" 2>/dev/null
success "Image expanded to ${IMAGE_SIZE_MB} MB"

# ── STEP 5: Set up loop device + kpartx ──────────────────────────────────────
step "Set up loop device and partitions"

info "Expanding root partition table..."
ROOT_START=$(fdisk -l "$NEURO_IMG" | awk '/^[^ ]+2/{print $2; exit}')
info "Root partition starts at sector: $ROOT_START"
printf "d\n2\nn\np\n2\n${ROOT_START}\n\nN\nw\n" | fdisk "$NEURO_IMG" 2>/dev/null || true

LOOP=$(losetup --find --show "$NEURO_IMG")
info "Loop device: $LOOP"

kpartx -av "$LOOP" 2>/dev/null || true
sleep 3

LOOP_BASE=$(basename "$LOOP")
BOOT_PART="/dev/mapper/${LOOP_BASE}p1"
ROOT_PART="/dev/mapper/${LOOP_BASE}p2"

if [ ! -b "$ROOT_PART" ]; then
    warn "kpartx didn't create mapper devices — trying partscan fallback..."
    kpartx -dv "$LOOP" 2>/dev/null || true
    losetup -d "$LOOP" 2>/dev/null || true
    LOOP=$(losetup --find --show --partscan "$NEURO_IMG")
    sleep 2
    BOOT_PART="${LOOP}p1"
    ROOT_PART="${LOOP}p2"
fi

info "Boot: $BOOT_PART  Root: $ROOT_PART"
e2fsck -f -y "$ROOT_PART" 2>/dev/null || true
resize2fs "$ROOT_PART"
success "Partitions ready — boot=${BOOT_PART}, root=${ROOT_PART}"

# ── STEP 6: Mount partitions ──────────────────────────────────────────────────
step "Mount partitions"
mount "$ROOT_PART" "$MOUNT_ROOT"
mount "$BOOT_PART" "$MOUNT_BOOT"
mount --bind /dev      "$MOUNT_ROOT/dev"
mount --bind /dev/pts  "$MOUNT_ROOT/dev/pts"
mount --bind /proc     "$MOUNT_ROOT/proc"
mount --bind /sys      "$MOUNT_ROOT/sys"
# DNS inside chroot (needed for apt-get)
cp /etc/resolv.conf "$MOUNT_ROOT/etc/resolv.conf" 2>/dev/null || true
success "Mounted: boot and rootfs"

# ── STEP 7: Install QEMU into rootfs ─────────────────────────────────────────
step "Install QEMU arm64 static into rootfs"
cp /usr/bin/qemu-aarch64-static "$MOUNT_ROOT/usr/bin/"
success "QEMU installed in chroot"

# ── STEP 8: Copy overlay files ───────────────────────────────────────────────
step "Copy NeuroLinux overlay files into rootfs"

# Python services + drivers
mkdir -p "${MOUNT_ROOT}/opt/neurolinux/drivers"
mkdir -p "${MOUNT_ROOT}/opt/neurolinux/agents"
rsync -a /build/overlay/opt/neurolinux/ "${MOUNT_ROOT}/opt/neurolinux/"
PY_COUNT=$(find /build/overlay/opt/neurolinux -name '*.py' 2>/dev/null | wc -l)
success "Copied ${PY_COUNT} Python files to /opt/neurolinux"

# NeuroHub UI (pre-built Next.js standalone)
if [ -d /build/overlay/opt/neurohub-ui ]; then
    mkdir -p "${MOUNT_ROOT}/opt/neurohub-ui"
    rsync -a /build/overlay/opt/neurohub-ui/ "${MOUNT_ROOT}/opt/neurohub-ui/"
    UI_SIZE=$(du -sh /build/overlay/opt/neurohub-ui/ | cut -f1)
    success "Copied NeuroHub UI (${UI_SIZE})"
fi

# CLI tools
if [ -d /build/overlay/usr/bin ]; then
    cp -r /build/overlay/usr/bin/* "${MOUNT_ROOT}/usr/bin/" 2>/dev/null || true
fi
if [ -d /build/overlay/usr/local/bin ]; then
    cp -r /build/overlay/usr/local/bin/* "${MOUNT_ROOT}/usr/local/bin/" 2>/dev/null || true
fi

# systemd services (we override them in customize-rootfs.sh so just copy for reference)
mkdir -p "${MOUNT_ROOT}/etc/systemd/system"
cp /build/overlay/etc/systemd/system/*.service "${MOUNT_ROOT}/etc/systemd/system/" 2>/dev/null || true

# Plymouth boot theme
if [ -d /build/overlay/usr/share/plymouth ]; then
    mkdir -p "${MOUNT_ROOT}/usr/share/plymouth"
    rsync -a /build/overlay/usr/share/plymouth/ "${MOUNT_ROOT}/usr/share/plymouth/"
fi

# NeuroLinux config directory
mkdir -p "${MOUNT_ROOT}/etc/neurolinux"
if [ -d /build/overlay/etc/neurolinux ]; then
    cp -r /build/overlay/etc/neurolinux/. "${MOUNT_ROOT}/etc/neurolinux/"
fi

success "Overlay files installed"

# ── STEP 9: Pi 5 boot config ─────────────────────────────────────────────────
step "Write Pi 5 boot configuration"

cat > "${MOUNT_BOOT}/config.txt" << 'BOOTCFG'
# NeuroLinux Pi 5 Boot Configuration — Full Desktop Edition
# ==========================================================

# ── Camera ──────────────────────────────────────────────────
camera_auto_detect=1
dtoverlay=imx708          # Pi Camera 3 (IMX708) — primary

# ── Display (required for LXDE desktop) ────────────────────
dtoverlay=vc4-kms-v3d
max_framebuffers=2
hdmi_force_hotplug=1
# HDMI output — change to your preferred resolution if needed
hdmi_group=1
hdmi_mode=16              # 1080p 60Hz (or set 31 for 1080p 50Hz)

# ── Hardware interfaces ─────────────────────────────────────
dtparam=i2c_arm=on        # I2C sensors
dtparam=spi=on            # SPI
dtparam=audio=on
enable_uart=1             # UART (xArm serial GPIO option)
dtoverlay=disable-bt      # Free UART0 for xArm

# ── Memory — allocate more GPU RAM for desktop ──────────────
gpu_mem=256               # 256 MB for LXDE + camera rendering

# ── Pi 5 performance ────────────────────────────────────────
arm_boost=1

# ── Kernel ──────────────────────────────────────────────────
arm_64bit=1
kernel=kernel8.img
BOOTCFG

# Fix cmdline PARTUUID
cat > "${MOUNT_BOOT}/cmdline.txt" << 'CMDLINE'
console=serial0,115200 console=tty1 root=PARTUUID=PLACEHOLDER rootfstype=ext4 fsck.repair=yes rootwait splash quiet
CMDLINE

ROOT_PARTUUID=$(blkid -s PARTUUID -o value "$ROOT_PART" 2>/dev/null || echo "")
if [ -n "$ROOT_PARTUUID" ]; then
    sed -i "s/PARTUUID=PLACEHOLDER/PARTUUID=${ROOT_PARTUUID}/" "${MOUNT_BOOT}/cmdline.txt"
fi
success "Pi 5 boot config written"

# ── STEP 10: WiFi pre-config helper ──────────────────────────────────────────
step "Create WiFi setup helper on boot partition"
cat > "${MOUNT_BOOT}/neurolinux-wifi.txt.example" << 'WIFICFG'
# NeuroLinux WiFi Pre-Configuration
# Rename this file to neurolinux-wifi.txt and fill in your WiFi credentials.
# NeuroLinux will read this on first boot and connect automatically.
WIFI_SSID="YourNetworkName"
WIFI_PSK="YourPassword"
WIFICFG
success "WiFi helper created"

# ── STEP 11: Enable SSH by default ───────────────────────────────────────────
step "Enable SSH"
touch "${MOUNT_BOOT}/ssh"
HASHED_PW=$(echo 'neurolinux' | openssl passwd -6 -stdin 2>/dev/null || echo '$6$neuro$hashedpw')
echo "pi:${HASHED_PW}" > "${MOUNT_BOOT}/userconf.txt"
success "SSH enabled  (user: pi  /  password: neurolinux)"

# ── STEP 12: Run customization inside chroot ──────────────────────────────────
step "Run customization inside Pi OS Desktop chroot (arm64 / QEMU)"
info "Installing: Node.js 20, Redis, Python packages, services, desktop config..."
info "This takes 15-30 minutes on H100 due to QEMU arm64 emulation..."

cp /build/customize-rootfs.sh "${MOUNT_ROOT}/tmp/customize-rootfs.sh"
chmod +x "${MOUNT_ROOT}/tmp/customize-rootfs.sh"

chroot "$MOUNT_ROOT" /usr/bin/qemu-aarch64-static /bin/bash -c "
    export DEBIAN_FRONTEND=noninteractive
    export NEUROLINUX_VERSION=${NEUROLINUX_VERSION}
    export NIS_PROTOCOL_URL=${NIS_PROTOCOL_URL:-http://YOUR_PC_IP:8000}
    export COSMOS_REASON_URL=${COSMOS_REASON_URL:-http://YOUR_H100_IP:8100}
    bash /tmp/customize-rootfs.sh 2>&1
" || warn "Some customization steps had non-fatal warnings (see log above)"

rm -f "${MOUNT_ROOT}/tmp/customize-rootfs.sh"
success "Chroot customization complete"

# ── STEP 13: Set hostname ─────────────────────────────────────────────────────
step "Set hostname"
echo "NeuroLinux" > "${MOUNT_ROOT}/etc/hostname"
cat > "${MOUNT_ROOT}/etc/hosts" << 'HOSTS'
127.0.0.1   localhost
127.0.1.1   NeuroLinux neurolinux-pi
::1         localhost ip6-localhost ip6-loopback
ff02::1     ip6-allnodes
ff02::2     ip6-allrouters
HOSTS
success "Hostname: NeuroLinux"

# ── STEP 14: Cleanup and unmount ──────────────────────────────────────────────
step "Cleanup and unmount"
rm -f "${MOUNT_ROOT}/usr/bin/qemu-aarch64-static"
umount "${MOUNT_ROOT}/sys"     2>/dev/null || true
umount "${MOUNT_ROOT}/proc"    2>/dev/null || true
umount "${MOUNT_ROOT}/dev/pts" 2>/dev/null || true
umount "${MOUNT_ROOT}/dev"     2>/dev/null || true
umount "$MOUNT_BOOT"           2>/dev/null || true
umount "$MOUNT_ROOT"           2>/dev/null || true
kpartx -dv "$LOOP"             2>/dev/null || true
losetup -d "$LOOP"             2>/dev/null || true
success "Unmounted cleanly"

# ── STEP 15: Compress to .img.xz ─────────────────────────────────────────────
step "Compress image to .img.xz"
info "Copying image to output directory..."
cp "$NEURO_IMG" "$FINAL_IMG"

info "Compressing with xz -6 -T0 (multi-threaded)..."
info "H100: this takes ~5 minutes for a 14 GB image..."
xz -6 -T0 "$FINAL_IMG" -v

info "Generating SHA256 checksum..."
sha256sum "$FINAL_XZ" > "${FINAL_XZ}.sha256"
cat "${FINAL_XZ}.sha256"

success "Done: $(du -sh $FINAL_XZ | cut -f1)"

# ── STEP 16: Final report ─────────────────────────────────────────────────────
echo ""
echo -e "${G}╔══════════════════════════════════════════════════════════╗"
echo    "║        NeuroLinux Desktop Image BUILD SUCCESS!           ║"
echo    "╠══════════════════════════════════════════════════════════╣"
printf  "║  Image:   %-46s║\n" "${FINAL_NAME}.img.xz"
printf  "║  Size:    %-46s║\n" "$(du -sh $FINAL_XZ | cut -f1)"
printf  "║  Built:   %-46s║\n" "$(date)"
echo    "╠══════════════════════════════════════════════════════════╣"
echo    "║  HOW TO FLASH:                                           ║"
echo    "║  1. scp output/*.img.xz yourpc:~/Desktop/               ║"
echo    "║  2. Open Raspberry Pi Imager on Windows PC               ║"
echo    "║  3. Choose OS → Use Custom → select .img.xz              ║"
echo    "║  4. Choose your SD card (32 GB+ recommended)             ║"
echo    "║  5. Write!  (no extra settings needed)                   ║"
echo    "╠══════════════════════════════════════════════════════════╣"
echo    "║  FIRST BOOT (plug in Pi, HDMI, keyboard):                ║"
echo    "║  → Auto-logs into NeuroLinux Desktop                     ║"
echo    "║  → NeuroHub Dashboard opens automatically at :3000       ║"
echo    "║  → SSH: pi@NeuroLinux.local  (password: neurolinux)     ║"
echo    "║  → API: http://NeuroLinux.local:8080/v4/health          ║"
echo    "║  → Cam: http://NeuroLinux.local:8009/stream             ║"
echo -e "╚══════════════════════════════════════════════════════════╝${NC}"

ls -lh "$OUTPUT_DIR"
