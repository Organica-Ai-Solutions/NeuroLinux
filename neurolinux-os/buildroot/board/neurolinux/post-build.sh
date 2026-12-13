#!/bin/bash
# NeuroLinux Post-Build Script
# Runs after rootfs is built, before image creation

set -e

BOARD_DIR="$(dirname $0)"
TARGET_DIR="$1"

echo "=== NeuroLinux Post-Build ==="

# Create neuro user
if ! grep -q "^neuro:" "${TARGET_DIR}/etc/passwd"; then
    echo "neuro:x:1000:1000:NeuroLinux User:/home/neuro:/bin/bash" >> "${TARGET_DIR}/etc/passwd"
    echo "neuro:x:1000:" >> "${TARGET_DIR}/etc/group"
    echo "neuro:\$6\$rounds=656000\$randomsalt\$hashedpassword:18000:0:99999:7:::" >> "${TARGET_DIR}/etc/shadow"
    mkdir -p "${TARGET_DIR}/home/neuro"
    chown 1000:1000 "${TARGET_DIR}/home/neuro"
fi

# Add neuro to required groups
for group in dialout video audio gpio i2c spi; do
    if grep -q "^${group}:" "${TARGET_DIR}/etc/group"; then
        sed -i "s/^${group}:.*$/&,neuro/" "${TARGET_DIR}/etc/group"
    fi
done

# Create NeuroLinux directories
mkdir -p "${TARGET_DIR}/opt/neurolinux"
mkdir -p "${TARGET_DIR}/var/lib/neurolinux"
mkdir -p "${TARGET_DIR}/var/log/neurolinux"

# Enable services
mkdir -p "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants"
ln -sf /etc/systemd/system/neurokernel.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true
ln -sf /etc/systemd/system/nis-protocol.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true
ln -sf /etc/systemd/system/neurohub-ui.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true
ln -sf /etc/systemd/system/first-boot.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true

mkdir -p "${TARGET_DIR}/etc/systemd/system/graphical.target.wants"
ln -sf /etc/systemd/system/kiosk.service "${TARGET_DIR}/etc/systemd/system/graphical.target.wants/" 2>/dev/null || true

# Set default target to graphical
ln -sf /lib/systemd/system/graphical.target "${TARGET_DIR}/etc/systemd/system/default.target"

# Enable systemd-networkd
mkdir -p "${TARGET_DIR}/etc/systemd/system/network-online.target.wants"
ln -sf /lib/systemd/system/systemd-networkd.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true
ln -sf /lib/systemd/system/systemd-resolved.service "${TARGET_DIR}/etc/systemd/system/multi-user.target.wants/" 2>/dev/null || true

# Set proper permissions on scripts
chmod +x "${TARGET_DIR}/usr/bin/neuroctl" 2>/dev/null || true
chmod +x "${TARGET_DIR}/usr/bin/neuroctl-can" 2>/dev/null || true
chmod +x "${TARGET_DIR}/usr/bin/neurolinux-setup" 2>/dev/null || true
chmod +x "${TARGET_DIR}/usr/bin/neurolinux-first-boot" 2>/dev/null || true
chmod +x "${TARGET_DIR}/usr/bin/neurolinux-kiosk" 2>/dev/null || true
chmod +x "${TARGET_DIR}/usr/local/bin/neurolinux-verify-ai-hat" 2>/dev/null || true

# Create build info
echo "NeuroLinux OS v1.0.0" > "${TARGET_DIR}/etc/neurolinux/build-info"
echo "Build Date: $(date -Iseconds)" >> "${TARGET_DIR}/etc/neurolinux/build-info"
echo "Platform: Raspberry Pi 5" >> "${TARGET_DIR}/etc/neurolinux/build-info"

# Set ownership of neurolinux directories
chown -R 1000:1000 "${TARGET_DIR}/opt/neurolinux" 2>/dev/null || true
chown -R 1000:1000 "${TARGET_DIR}/var/lib/neurolinux" 2>/dev/null || true
chown -R 1000:1000 "${TARGET_DIR}/etc/neurolinux" 2>/dev/null || true

# Configure boot config for Pi 5
mkdir -p "${TARGET_DIR}/boot"
cat > "${TARGET_DIR}/boot/config.txt" << 'EOF'
# NeuroLinux Boot Configuration for Raspberry Pi 5

# Display
dtoverlay=vc4-kms-v3d
max_framebuffers=2
hdmi_force_hotplug=1

# Memory
gpu_mem=256
arm_64bit=1

# Hardware interfaces
dtparam=i2c_arm=on
dtparam=spi=on
dtparam=audio=on

# Camera
camera_auto_detect=1

# UART for debugging (disable Bluetooth on UART)
enable_uart=1
dtoverlay=disable-bt

# PCIe / AI HAT+ (Hailo NPU) — force Gen 3 for full 26 TOPS bandwidth on Pi 5.
# Pi 5 PCIe defaults to Gen 2 for stability; Gen 3 is required to hit the
# AI HAT+ 26 TOPS ceiling. Safe with the official on-board Hailo-8 / 8L HATs.
dtparam=pciex1_gen=3

# Performance
arm_boost=1
over_voltage=2
arm_freq=2400

# Boot
kernel=Image
EOF

cat > "${TARGET_DIR}/boot/cmdline.txt" << 'EOF'
console=serial0,115200 console=tty1 root=/dev/mmcblk0p2 rootfstype=ext4 rootwait quiet splash loglevel=3 logo.nologo vt.global_cursor_default=0
EOF

echo "=== NeuroLinux Post-Build Complete ==="
