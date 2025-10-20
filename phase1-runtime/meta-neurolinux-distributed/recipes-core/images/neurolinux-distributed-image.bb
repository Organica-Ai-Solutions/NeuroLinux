SUMMARY = "NeuroLinux Distributed Image"
DESCRIPTION = "Custom Linux distribution for NeuroLinux with distributed system components"

inherit core-image

IMAGE_FEATURES += " \
    debug-tweaks \
    tools-debug \
    tools-profile \
    package-management \
    ssh-server-openssh \
"

# Include NeuroLinux base components
require recipes-core/images/neurolinux-image.bb

# Add Phase 4 distributed components
IMAGE_INSTALL:append = " \
    neurogrid \
    neurohub \
    neuroforge-sdk \
    neurostore \
"

# Development tools
IMAGE_INSTALL:append = " \
    git \
    python3 \
    python3-pip \
    python3-venv \
    cargo \
    rust \
    openssl \
    openssl-dev \
"

# Networking tools
IMAGE_INSTALL:append = " \
    curl \
    wget \
    iproute2 \
    iptables \
    net-tools \
    openssh-sftp-server \
"

# Database and caching
IMAGE_INSTALL:append = " \
    postgresql \
    redis \
"

# Monitoring and debugging
IMAGE_INSTALL:append = " \
    htop \
    iotop \
    strace \
    ltrace \
    tcpdump \
    lsof \
"

# Set image size
IMAGE_ROOTFS_SIZE ?= "8192"
IMAGE_ROOTFS_EXTRA_SPACE:append = "${@bb.utils.contains("DISTRO_FEATURES", "systemd", " + 4096", "", d)}"
