#!/bin/bash
# =============================================================================
#  NeuroLinux — build-ubuntu24.sh  (v0.8.0 Ubuntu 24.04 LTS)
#  Runs INSIDE the Docker builder container on H100.
#
#  Output: /output/neurolinux-ubuntu24-pi5-v0.8.0-YYYYMMDD.img.xz
# =============================================================================

set -euo pipefail

NEUROLINUX_VERSION="${NEUROLINUX_VERSION:-0.8.0}"
OUTPUT_DIR="/output"
BUILD_DIR="/tmp/neurolinux-build"
MOUNT_BOOT="${BUILD_DIR}/boot"
MOUNT_ROOT="${BUILD_DIR}/rootfs"

UBUNTU_URL="${UBUNTU_URL:-https://cdimage.ubuntu.com/releases/24.04/release/ubuntu-24.04.2-preinstalled-server-arm64+raspi.img.xz}"
UBUNTU_XZ="${BUILD_DIR}/ubuntu24-raspi.img.xz"
UBUNTU_IMG="${BUILD_DIR}/ubuntu24-raspi.img"
NEURO_IMG="${BUILD_DIR}/neurolinux-ubuntu24.img"
IMAGE_SIZE_MB=12288

R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'; B='\033[1;34m'; NC='\033[0m'
info()    { echo -e "${C}[BUILD]${NC} $*"; }
success() { echo -e "${G}[OK]${NC}   $*"; }
warn()    { echo -e "${Y}[WARN]${NC} $*"; }
error()   { echo -e "${R}[ERR]${NC}  $*"; exit 1; }
step()    { echo -e "\n${B}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; \
            echo -e "${B}  STEP: $*${NC}"; \
            echo -e "${B}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"; }

DATE_TAG=$(date +%Y%m%d)
FINAL_NAME="neurolinux-ubuntu24-pi5-v${NEUROLINUX_VERSION}-${DATE_TAG}"
FINAL_IMG="${OUTPUT_DIR}/${FINAL_NAME}.img"
FINAL_XZ="${FINAL_IMG}.xz"

echo -e "${B}"
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  NeuroLinux OS Builder v${NEUROLINUX_VERSION} — Ubuntu 24.04 LTS      ║"
echo "║  Pi 5 · Ubuntu 24.04 · Camera · xArm · NIS · AI        ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo "  Base:   Ubuntu 24.04 LTS Server arm64 (Raspberry Pi)"
echo "  Output: ${FINAL_NAME}.img.xz"
echo "  Size:   $(( IMAGE_SIZE_MB / 1024 )) GB"
echo "  Build:  $(date)"
echo ""

mkdir -p "$BUILD_DIR" "$MOUNT_BOOT" "$MOUNT_ROOT" "$OUTPUT_DIR"

# ── STEP 1: arm64 binfmt ──────────────────────────────────────────────────────
step "Enable arm64 binfmt (QEMU)"
mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc 2>/dev/null || true
update-binfmts --enable qemu-aarch64 2>/dev/null || true
success "arm64 binfmt ready"

# ── STEP 2: Download Ubuntu 24.04 ─────────────────────────────────────────────
step "Download Ubuntu 24.04 LTS arm64 image"
if [ -f "$UBUNTU_XZ" ]; then
    info "Using cached: $UBUNTU_XZ"
else
    info "Downloading: $UBUNTU_URL"
    wget -q --show-progress -O "$UBUNTU_XZ" "$UBUNTU_URL" || \
        curl -L --progress-bar -o "$UBUNTU_XZ" "$UBUNTU_URL"
fi
success "Image ready"

# ── STEP 3: Decompress ────────────────────────────────────────────────────────
step "Decompress image"
xz -dk "$UBUNTU_XZ" -c > "$UBUNTU_IMG"
success "Decompressed: $(du -sh "$UBUNTU_IMG" | cut -f1)"

# ── STEP 4: Expand image ──────────────────────────────────────────────────────
step "Expand image to ${IMAGE_SIZE_MB} MB"
cp "$UBUNTU_IMG" "$NEURO_IMG"
truncate -s "${IMAGE_SIZE_MB}M" "$NEURO_IMG"
parted -s "$NEURO_IMG" resizepart 2 100% || true
success "Image expanded"

# ── STEP 5: Mount partitions ──────────────────────────────────────────────────
step "Mount image partitions"
LOOP=$(losetup -f --show -P "$NEURO_IMG")
info "Loop device: $LOOP"
e2fsck -f -y "${LOOP}p2" 2>/dev/null || true
resize2fs "${LOOP}p2"
mount "${LOOP}p2" "$MOUNT_ROOT"
mount "${LOOP}p1" "$MOUNT_BOOT"
success "Mounted: boot=${LOOP}p1  rootfs=${LOOP}p2"

# ── STEP 6: QEMU static binary ────────────────────────────────────────────────
step "Install QEMU static binary"
cp /usr/bin/qemu-aarch64-static "$MOUNT_ROOT/usr/bin/qemu-aarch64-static"
success "QEMU installed"

# ── STEP 7: Copy NeuroLinux overlay ───────────────────────────────────────────
step "Copy NeuroLinux overlay"
if [ -d /build/overlay ]; then
    rsync -a --exclude='*.pyc' --exclude='__pycache__' /build/overlay/ "$MOUNT_ROOT/"
    success "Overlay: $(find /build/overlay -type f | wc -l) files"
else
    warn "No overlay at /build/overlay — skipping"
fi

# ── STEP 8: Chroot customization ──────────────────────────────────────────────
step "Customize rootfs (chroot)"
for d in dev dev/pts proc sys run; do
    mount --bind "/$d" "$MOUNT_ROOT/$d" 2>/dev/null || true
done

cp /build/customize-ubuntu24.sh "$MOUNT_ROOT/tmp/customize.sh"
chmod +x "$MOUNT_ROOT/tmp/customize.sh"

chroot "$MOUNT_ROOT" /bin/bash -c "
    export DEBIAN_FRONTEND=noninteractive
    export NEUROLINUX_VERSION='${NEUROLINUX_VERSION}'
    export NIS_PROTOCOL_URL='${NIS_PROTOCOL_URL:-http://192.168.1.160:8000}'
    export H100_REASON_URL='${H100_REASON_URL:-http://192.168.1.200:8100}'
    export H100_PREDICT_URL='${H100_PREDICT_URL:-http://192.168.1.200:8200}'
    bash /tmp/customize.sh
" 2>&1 | tee /tmp/customize-log.txt
success "Customization complete"

# ── STEP 9: Pi 5 boot config ──────────────────────────────────────────────────
step "Apply Pi 5 boot configuration"
# Ubuntu Pi images put config.txt in /boot/firmware
BOOT_CFG=""
for p in "$MOUNT_BOOT/config.txt" "$MOUNT_ROOT/boot/firmware/config.txt"; do
    [ -f "$p" ] && BOOT_CFG="$p" && break
done

if [ -n "$BOOT_CFG" ]; then
    cat >> "$BOOT_CFG" << 'BOOTEOF'

# ── NeuroLinux Pi 5 ──────────────────────────────────────────────────────────
camera_auto_detect=1
dtparam=i2c_arm=on
enable_uart=1
dtoverlay=disable-bt
gpu_mem=64
max_usb_current=1
BOOTEOF
    success "Boot config: $BOOT_CFG"
else
    warn "config.txt not found — skipping"
fi

# ── STEP 10: cloud-init user-data ─────────────────────────────────────────────
step "Inject cloud-init user-data"
# Ubuntu Pi images use /boot/firmware for cloud-init seeds
CLOUD_DIR="$MOUNT_BOOT"
[ -d "$MOUNT_ROOT/boot/firmware" ] && CLOUD_DIR="$MOUNT_ROOT/boot/firmware"

# Generate password hash for 'neurolinux'
PASS_HASH=$(python3 -c "import crypt; print(crypt.crypt('neurolinux', crypt.mksalt(crypt.METHOD_SHA512)))" 2>/dev/null || \
            openssl passwd -6 neurolinux)

cat > "${CLOUD_DIR}/user-data" << CLOUDINIT
#cloud-config
hostname: neurolinux-pi
manage_etc_hosts: true

users:
  - name: pi
    gecos: NeuroLinux User
    groups: [sudo, video, dialout, i2c, gpio, plugdev, render]
    sudo: ALL=(ALL) NOPASSWD:ALL
    shell: /bin/bash
    lock_passwd: false
    passwd: "${PASS_HASH}"
    ssh_authorized_keys: []

ssh_pwauth: true
disable_root: false

package_update: false
package_upgrade: false

runcmd:
  - [ bash, /opt/neurolinux/first-boot.sh ]

final_message: |
  NeuroLinux v${NEUROLINUX_VERSION} first boot complete.
  Dashboard: http://neurolinux-pi.local:8085
CLOUDINIT

cat > "${CLOUD_DIR}/meta-data" << 'METAEOF'
instance-id: neurolinux-pi-001
local-hostname: neurolinux-pi
METAEOF

success "cloud-init user-data written"

# ── STEP 11: xArm udev rules ──────────────────────────────────────────────────
step "Install xArm udev rules"
cat > "$MOUNT_ROOT/etc/udev/rules.d/99-xarm.rules" << 'UDEVEOF'
# Hiwonder xArm (USB HID)
SUBSYSTEM=="hidraw", ATTRS{idVendor}=="0483", ATTRS{idProduct}=="5750", MODE="0666", GROUP="dialout"
# xArm serial fallback
SUBSYSTEM=="tty", ATTRS{idVendor}=="0483", MODE="0666", GROUP="dialout", SYMLINK+="xarm"
SUBSYSTEM=="tty", ATTRS{idVendor}=="1a86", MODE="0666", GROUP="dialout", SYMLINK+="xarm"
UDEVEOF
success "udev rules installed"

# ── STEP 12: Unmount ──────────────────────────────────────────────────────────
step "Unmount and clean up"
for d in run sys proc dev/pts dev; do
    umount "$MOUNT_ROOT/$d" 2>/dev/null || true
done
umount "$MOUNT_BOOT" 2>/dev/null || true
umount "$MOUNT_ROOT" 2>/dev/null || true
losetup -d "$LOOP" 2>/dev/null || true
success "Unmounted cleanly"

# ── STEP 13: Compress ─────────────────────────────────────────────────────────
step "Compress image → ${FINAL_NAME}.img.xz"
cp "$NEURO_IMG" "$FINAL_IMG"
info "Compressing with xz (this takes ~5 min)..."
xz -T0 -9 "$FINAL_IMG"
sha256sum "$FINAL_XZ" > "${FINAL_XZ}.sha256"
IMG_SIZE=$(du -sh "$FINAL_XZ" | cut -f1)
success "Compressed: $IMG_SIZE"

# ── Done ──────────────────────────────────────────────────────────────────────
HOST_IP=$(hostname -I | awk '{print $1}' 2>/dev/null || echo "H100_IP")
echo ""
echo -e "${G}╔══════════════════════════════════════════════════════════╗"
echo    "║              BUILD COMPLETE!                             ║"
echo    "╠══════════════════════════════════════════════════════════╣"
printf  "║  Image:  %-47s║\n" "${FINAL_NAME}.img.xz"
printf  "║  Size:   %-47s║\n" "$IMG_SIZE"
echo    "╠══════════════════════════════════════════════════════════╣"
echo    "║  Copy to Windows PC:                                     ║"
printf  "║  scp awesome-gpu-name:%-35s║\n" "~/neurolinux-os/image-builder/output/${FINAL_NAME}.img.xz ~/"
echo    "╠══════════════════════════════════════════════════════════╣"
echo    "║  Flash: Raspberry Pi Imager → Use Custom → Write!       ║"
echo    "║  Login: pi / neurolinux                                  ║"
echo    "║  Dashboard: http://neurolinux-pi.local:8085              ║"
echo -e "╚══════════════════════════════════════════════════════════╝${NC}"
