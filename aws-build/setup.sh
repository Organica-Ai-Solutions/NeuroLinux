#!/bin/bash
# NeuroLinux AWS Build Environment Setup
# Run this on a fresh Ubuntu 22.04 EC2 instance

set -e

echo "=== NeuroLinux AWS Build Setup ==="
echo "Instance: $(curl -s http://169.254.169.254/latest/meta-data/instance-type 2>/dev/null || echo 'local')"

# Update system
echo "[1/6] Updating system..."
sudo apt-get update
sudo apt-get upgrade -y

# Install Yocto dependencies
echo "[2/6] Installing Yocto dependencies..."
sudo apt-get install -y \
    gawk wget git diffstat unzip texinfo gcc build-essential \
    chrpath socat cpio python3 python3-pip python3-pexpect \
    xz-utils debianutils iputils-ping python3-git python3-jinja2 \
    libegl1-mesa libsdl1.2-dev pylint xterm python3-subunit \
    mesa-common-dev zstd liblz4-tool file locales libacl1

# Set locale
echo "[3/6] Setting locale..."
sudo locale-gen en_US.UTF-8
export LANG=en_US.UTF-8
export LC_ALL=en_US.UTF-8

# Install repo tool
echo "[4/6] Installing repo tool..."
mkdir -p ~/bin
curl https://storage.googleapis.com/git-repo-downloads/repo > ~/bin/repo
chmod a+x ~/bin/repo
export PATH=~/bin:$PATH
echo 'export PATH=~/bin:$PATH' >> ~/.bashrc

# Configure git
echo "[5/6] Configuring git..."
git config --global user.email "build@neurolinux.org"
git config --global user.name "NeuroLinux Builder"
git config --global color.ui false

# Create build directory
echo "[6/6] Creating build directory..."
mkdir -p ~/neurolinux-build
cd ~/neurolinux-build

# Clone Poky (Yocto base)
if [ ! -d "poky" ]; then
    echo "Cloning Poky (Kirkstone)..."
    git clone -b kirkstone git://git.yoctoproject.org/poky.git
fi

# Clone meta-raspberrypi
if [ ! -d "meta-raspberrypi" ]; then
    echo "Cloning meta-raspberrypi..."
    git clone -b kirkstone git://git.yoctoproject.org/meta-raspberrypi.git
fi

# Clone meta-openembedded
if [ ! -d "meta-openembedded" ]; then
    echo "Cloning meta-openembedded..."
    git clone -b kirkstone git://git.openembedded.org/meta-openembedded
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "Next steps:"
echo "  1. Clone NeuroLinux: git clone <your-repo> neurolinux"
echo "  2. Link meta-neurolinux: ln -s neurolinux/phase1-runtime/meta-neurolinux ."
echo "  3. Source environment: source poky/oe-init-build-env build"
echo "  4. Add layers to conf/bblayers.conf"
echo "  5. Build: bitbake neurolinux-image"
echo ""
echo "Estimated build time: 2-3 hours on c5.4xlarge"
