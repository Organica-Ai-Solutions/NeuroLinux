# =============================================================================
#  NeuroLinux Image Builder — Multi-Stage Dockerfile
#  Stage 1: Build NeuroHub UI (Next.js) on x86_64 — FAST, no QEMU
#  Stage 2: Build the Pi OS .img.xz (QEMU arm64 chroot)
#
#  Output: /output/neurolinux-pi5-vX.Y.Z-YYYYMMDD.img.xz
#  Flash:  Raspberry Pi Imager → Use Custom → select .img.xz
# =============================================================================

# ── Stage 1: Build NeuroHub UI ────────────────────────────────────────────────
# Runs on x86_64 (H100) — produces a standalone Next.js server bundle
FROM node:20-alpine AS ui-builder

WORKDIR /app

# Install dependencies first (layer cache)
COPY neurohub-ui/package*.json ./
RUN npm ci --prefer-offline 2>&1 | tail -5

# Copy source and build
COPY neurohub-ui/ .

RUN npm run build

# ── Stage 2: Pi OS Image Builder ──────────────────────────────────────────────
FROM ubuntu:22.04 AS image-builder

LABEL maintainer="Organica AI Solutions"
LABEL description="NeuroLinux Pi5 Full Desktop Image Builder (QEMU arm64 chroot)"

ENV DEBIAN_FRONTEND=noninteractive
ENV NEUROLINUX_VERSION=0.7.0

# Host tools needed for image manipulation
RUN apt-get update -q && apt-get install -y -q \
    wget curl xz-utils \
    fdisk parted kpartx e2fsprogs dosfstools \
    qemu-user-static binfmt-support \
    rsync zip pv bc \
    coreutils gnupg \
    python3 python3-pip \
    openssl \
    && rm -rf /var/lib/apt/lists/*

# Enable binfmt for arm64
RUN update-binfmts --enable qemu-aarch64 2>/dev/null || true

# ── Copy build scripts ────────────────────────────────────────────────────────
WORKDIR /build
COPY build-image.sh      /build/build-image.sh
COPY customize-rootfs.sh /build/customize-rootfs.sh

# ── Copy the full NeuroLinux overlay ─────────────────────────────────────────
COPY overlay/ /build/overlay/

# ── Copy pre-built NeuroHub UI from Stage 1 ──────────────────────────────────
# Copy the standalone Next.js output into the overlay (installed to /opt/neurohub-ui/)
RUN mkdir -p /build/overlay/opt/neurohub-ui/
COPY --from=ui-builder /app/.next/standalone/   /build/overlay/opt/neurohub-ui/
COPY --from=ui-builder /app/.next/static/       /build/overlay/opt/neurohub-ui/.next/static/
COPY --from=ui-builder /app/public/             /build/overlay/opt/neurohub-ui/public/

# ── Fix permissions ───────────────────────────────────────────────────────────
RUN chmod +x /build/build-image.sh /build/customize-rootfs.sh && \
    find /build/overlay/usr/bin/ -type f -exec chmod +x {} \; 2>/dev/null || true && \
    find /build/overlay/usr/local/bin/ -type f -exec chmod +x {} \; 2>/dev/null || true

# Output directory
RUN mkdir -p /output /tmp/neurolinux-build

# Report what we've got
RUN echo "=== NeuroHub UI bundle ===" && \
    du -sh /build/overlay/opt/neurohub-ui/ && \
    echo "=== Overlay Python files ===" && \
    find /build/overlay/opt/neurolinux -name '*.py' 2>/dev/null | wc -l && \
    echo "=== Ready to build Pi image ==="

ENTRYPOINT ["/build/build-image.sh"]
