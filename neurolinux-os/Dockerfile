# NeuroLinux OS Builder
# Builds NeuroLinux OS image for Raspberry Pi 5 using Buildroot
#
# Usage:
#   docker build -t neurolinux-builder .
#   docker run -v $(pwd)/output:/output neurolinux-builder

FROM ubuntu:22.04

LABEL maintainer="Organica AI Solutions"
LABEL description="NeuroLinux OS Builder for Raspberry Pi 5"

# Avoid interactive prompts
ENV DEBIAN_FRONTEND=noninteractive

# Install Buildroot dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libncurses5-dev \
    git \
    wget \
    curl \
    unzip \
    bc \
    cpio \
    rsync \
    python3 \
    python3-pip \
    file \
    locales \
    libssl-dev \
    dosfstools \
    mtools \
    parted \
    genimage \
    && rm -rf /var/lib/apt/lists/*

# Set locale
RUN locale-gen en_US.UTF-8
ENV LANG=en_US.UTF-8
ENV LC_ALL=en_US.UTF-8

# Create build user (Buildroot doesn't like running as root)
RUN useradd -m -s /bin/bash builder
RUN mkdir -p /build /output && chown -R builder:builder /build /output

# Switch to builder user
USER builder
WORKDIR /build

# Copy build files
COPY --chown=builder:builder . /build/neurolinux-os

# Set Buildroot version
ENV BUILDROOT_VERSION=2024.02.1

# Download Buildroot
RUN wget -q "https://buildroot.org/downloads/buildroot-${BUILDROOT_VERSION}.tar.gz" \
    && tar xzf "buildroot-${BUILDROOT_VERSION}.tar.gz" \
    && rm "buildroot-${BUILDROOT_VERSION}.tar.gz"

# Configure Buildroot with NeuroLinux external tree
WORKDIR /build/buildroot-${BUILDROOT_VERSION}
RUN make BR2_EXTERNAL=/build/neurolinux-os/buildroot neurolinux_pi5_defconfig

# Build (this takes 1-3 hours)
# Comment out for faster image builds, run manually
# RUN make -j$(nproc)

# Output directory
VOLUME /output

# Default command: build and copy output
CMD ["sh", "-c", "make -j$(nproc) && cp output/images/*.img /output/ 2>/dev/null || cp output/images/rootfs.ext4 /output/"]
