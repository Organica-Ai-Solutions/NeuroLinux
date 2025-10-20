SUMMARY = "NeuroLinux - Cognitive Computing Runtime Image"
DESCRIPTION = "Minimal Linux image with NIS Protocol for edge robotics and AI"
LICENSE = "MIT"

require recipes-core/images/core-image-minimal.bb

# Image features
IMAGE_FEATURES += "\
    ssh-server-openssh \
    package-management \
    splash \
    ${@bb.utils.contains('MACHINE_FEATURES', 'wifi', 'wifi', '', d)} \
"

# Core packages
IMAGE_INSTALL:append = "\
    nis-protocol \
    kernel-modules \
    systemd \
    systemd-analyze \
    packagegroup-core-boot \
"

# Development tools (optional, comment out for production)
IMAGE_INSTALL:append = "\
    htop \
    vim \
    tmux \
    git \
    python3-pip \
"

# Networking
IMAGE_INSTALL:append = "\
    openssh \
    iproute2 \
    iputils \
    dhcpcd \
"

# Python and dependencies
IMAGE_INSTALL:append = "\
    python3 \
    python3-modules \
    python3-pip \
    python3-setuptools \
"

# Image configuration
IMAGE_ROOTFS_SIZE ?= "512000"
IMAGE_ROOTFS_EXTRA_SPACE:append = "${@bb.utils.contains('DISTRO_FEATURES', 'systemd', ' + 4096', '', d)}"

# Output formats
IMAGE_FSTYPES = "ext4 tar.gz wic wic.bmap"

# Bootloader
IMAGE_BOOT_FILES:append = "\
    ${@bb.utils.contains('MACHINE_FEATURES', 'wifi', 'brcmfmac43455-sdio.bin', '', d)} \
"

# systemd configuration
BAD_RECOMMENDATIONS:append = " busybox-syslog"

# Optimize image
IMAGE_INSTALL:remove = "\
    busybox-hwclock \
    busybox-udhcpc \
"

# Custom configuration
ROOTFS_POSTPROCESS_COMMAND += "neurolinux_custom_config; "

neurolinux_custom_config() {
    # Create NeuroLinux directories
    install -d ${IMAGE_ROOTFS}/var/log/neurolinux
    install -d ${IMAGE_ROOTFS}/var/cache/neurolinux
    install -d ${IMAGE_ROOTFS}/opt/neurolinux
    
    # Set hostname
    echo "neurolinux" > ${IMAGE_ROOTFS}/etc/hostname
    
    # Add welcome message
    cat >> ${IMAGE_ROOTFS}/etc/motd <<'MOTD'

   _   __                      __    _                 
  / | / /__  __  ___________  / /   (_)___  __  ___  __
 /  |/ / _ \/ / / / ___/ __ \/ /   / / __ \/ / / / |/_/
/ /|  /  __/ /_/ / /  / /_/ / /___/ / / / / /_/ />  <  
/_/ |_/\___/\__,_/_/   \____/_____/_/_/ /_/\__,_/_/|_|  
                                                        
NeuroLinux v0.1.0 - Cognitive Computing OS
Built on: $(date)

Documentation: https://neurolinux.org/docs
Support: https://neurolinux.org/support

MOTD
    
    # Enable systemd services
    ln -sf /lib/systemd/system/nis_protocol.service \
        ${IMAGE_ROOTFS}/etc/systemd/system/multi-user.target.wants/nis_protocol.service || true
}

# SDK configuration
TOOLCHAIN_TARGET_TASK:append = " nis-protocol-dev"
