
\#!/bin/bash
# Quick build script for NeuroLinux using pre-built Docker image

set -e

echo "=== NeuroLinux Quick Build ==="
echo "Machine: ${MACHINE:-raspberrypi4-64}"
echo "Using pre-built CROPS Docker image"
echo "=================================="

# Pull the image first to ensure we have the latest version
docker pull crops/poky:ubuntu-22.04

# Run the build
docker-compose run --rm yocto-builder bash -c "
    # Initialize build environment
    source /opt/poky/kirkstone/environment-setup-x86_64-pokysdk-linux
    source /opt/poky/kirkstone/oe-init-build-env /workdir/build

    # Add our layers
    bitbake-layers add-layer /workdir/meta-neurolinux
    
    # Configure build
    echo 'MACHINE = \"${MACHINE:-raspberrypi4-64}\"' >> conf/local.conf
    
    # Build minimal image to test
    echo 'Building minimal test image...'
    bitbake core-image-minimal
"

echo "=== Build Complete ==="
echo "Check build/tmp/deploy/images/${MACHINE:-raspberrypi4-64}/ for output files"
