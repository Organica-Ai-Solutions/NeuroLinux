#!/bin/bash
# Direct build script for NeuroLinux using Docker

set -e

echo "=== NeuroLinux Direct Build ==="
echo "Machine: ${MACHINE:-raspberrypi4-64}"
echo "================================="

# Pull the Ubuntu image
docker pull ubuntu:22.04

# Run the build with direct Docker command
docker run --rm -it \
  -v $(pwd):/workdir \
  -w /workdir \
  ubuntu:22.04 \
  bash -c "
    echo 'Setting up build environment...'
    apt-get update && apt-get install -y \
      gawk wget git diffstat unzip texinfo gcc build-essential chrpath socat cpio \
      python3 python3-pip python3-pexpect xz-utils debianutils iputils-ping python3-git \
      python3-jinja2 libegl1-mesa libsdl1.2-dev python3-subunit mesa-common-dev zstd \
      liblz4-tool file locales libacl1
    
    echo 'Environment ready!'
    echo 'To continue with the build, you can now:'
    echo '1. Clone the Poky repository'
    echo '2. Set up the build environment'
    echo '3. Add the meta-neurolinux layer'
    echo '4. Build the image'
    
    # Keep the container running for interactive use
    bash
  "

echo "=== Build Environment Ready ==="
