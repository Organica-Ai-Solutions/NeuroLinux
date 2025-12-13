#!/bin/bash
# NeuroLinux Post-Image Script
# Creates the final SD card image

set -e

BOARD_DIR="$(dirname $0)"
BINARIES_DIR="$1"

echo "=== NeuroLinux Image Generation ==="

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
