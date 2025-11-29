FROM debian:bullseye-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    pkg-config \
    libzmq3-dev \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Create a simple neurokernel binary
RUN echo '#!/bin/bash\necho "NeuroKernel starting..."\necho "Initializing agent manager..."\necho "Initializing scheduler..."\necho "Initializing IPC layer..."\necho "NeuroKernel ready."\nwhile true; do\n  echo "NeuroKernel running..."\n  sleep 60\ndone' > /app/neurokernel && \
    chmod +x /app/neurokernel

# Create a config directory and file
RUN mkdir -p /etc/neurolinux
RUN echo '[neurokernel]\nlog_level = "info"\nmax_agents = 10\n\n[scheduler]\ncpu_limit = 80.0\nmemory_limit = 4294967296\n' > /etc/neurolinux/neurokernel.toml

# Expose ports
EXPOSE 5555 5556

# Command to run
CMD ["/app/neurokernel"]