#!/bin/bash
# NeuroLinux Post-Image Script
# Creates the final SD card image

set -e

BOARD_DIR="$(dirname $0)"
BINARIES_DIR="$1"

echo "=== NeuroLinux Image Generation ==="

# Overlay our custom Pi 5 boot config (config.txt / cmdline.txt) written by
# post-build.sh into the rpi-firmware staging dir that genimage.cfg pulls from.
# Without this step, rpi-firmware's stock config wins and our PCIe / Hailo /
# UART / kiosk tweaks never reach the boot partition.
if [ -f "${TARGET_DIR}/boot/config.txt" ]; then
    cp "${TARGET_DIR}/boot/config.txt"  "${BINARIES_DIR}/rpi-firmware/config.txt"
fi
if [ -f "${TARGET_DIR}/boot/cmdline.txt" ]; then
    cp "${TARGET_DIR}/boot/cmdline.txt" "${BINARIES_DIR}/rpi-firmware/cmdline.txt"
fi

# Generate SD card image using genimage
GENIMAGE_CFG="${BOARD_DIR}/genimage.cfg"
GENIMAGE_TMP="${BUILD_DIR}/genimage.tmp"

rm -rf "${GENIMAGE_TMP}"

genimage \
    --rootpath "${TARGET_DIR}" \
    --tmppath "${GENIMAGE_TMP}" \
    --inputpath "${BINARIES_DIR}" \
    --outputpath "${BINARIES_DIR}" \
    --config "${GENIMAGE_CFG}"

# Rename output
mv "${BINARIES_DIR}/sdcard.img" "${BINARIES_DIR}/neurolinux-pi5-$(date +%Y%m%d).img"

echo "=== NeuroLinux Image Complete ==="
echo "Output: ${BINARIES_DIR}/neurolinux-pi5-$(date +%Y%m%d).img"
