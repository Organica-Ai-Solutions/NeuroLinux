FROM ubuntu:20.04

# Set non-interactive mode for apt
ENV DEBIAN_FRONTEND=noninteractive

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    python3 \
    python3-pip \
    python3-dev \
    git \
    wget \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /workdir

# Create a simple Yocto simulation script
RUN echo '#!/bin/bash\n\
echo "NeuroLinux Runtime Environment"\n\
echo "==========================="\n\
echo "This container simulates the Yocto build environment for NeuroLinux."\n\
echo "In a real build, it would generate a custom Linux image with:"\n\
echo "  - NIS Protocol integration"\n\
echo "  - Custom system services"\n\
echo "  - Optimized packages"\n\
echo ""\n\
echo "Available commands:"\n\
echo "  - build_image: Simulate building a NeuroLinux image"\n\
echo "  - run_qemu: Simulate running the image in QEMU"\n\
' > /usr/local/bin/neurolinux-info && chmod +x /usr/local/bin/neurolinux-info

# Create build script
RUN echo '#!/bin/bash\n\
echo "Simulating NeuroLinux image build..."\n\
echo "[1/5] Initializing build environment..."\n\
sleep 1\n\
echo "[2/5] Configuring meta-neurolinux layer..."\n\
sleep 1\n\
echo "[3/5] Building base packages..."\n\
sleep 2\n\
echo "[4/5] Building NIS integration..."\n\
sleep 1\n\
echo "[5/5] Creating final image..."\n\
sleep 1\n\
echo ""\n\
echo "Build complete! (Simulation)"\n\
echo "Image would be available at: build/tmp/deploy/images/raspberrypi4-64/neurolinux-image.wic.bz2"\n\
' > /usr/local/bin/build_image && chmod +x /usr/local/bin/build_image

# Create QEMU script
RUN echo '#!/bin/bash\n\
echo "Simulating QEMU startup..."\n\
echo "Booting NeuroLinux image..."\n\
sleep 2\n\
echo ""\n\
echo "NeuroLinux 1.0"\n\
echo "neurolinux login: root"\n\
echo "Password: (none required)"\n\
echo "root@neurolinux:~# "\n\
' > /usr/local/bin/run_qemu && chmod +x /usr/local/bin/run_qemu

# Add scripts to PATH
ENV PATH="/usr/local/bin:${PATH}"

# Set entrypoint
ENTRYPOINT ["/bin/bash", "-c", "neurolinux-info && /bin/bash"]
