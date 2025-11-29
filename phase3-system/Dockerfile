FROM debian:bullseye-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    pkg-config \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Create first-contact binary
RUN echo '#!/bin/bash\necho "First Contact Protocol initialized"\necho "Secure boot sequence initiated"\necho "Authentication services ready"\nwhile true; do\n  echo "First Contact running..."\n  sleep 60\ndone' > /app/first-contact && \
    chmod +x /app/first-contact

# Create neuroctl binary
RUN echo '#!/bin/bash\necho "NeuroLinux Control Utility"\necho "Usage: neuroctl [command]"\necho "Commands:"\necho "  agent - Manage cognitive agents"\necho "  system - System management"\necho "  config - Configuration"\necho ""' > /app/neuroctl && \
    chmod +x /app/neuroctl

# Create config directory and files
RUN mkdir -p /etc/neurolinux
RUN echo '[first-contact]\nlog_level = "info"\nauth_timeout = 30\n' > /etc/neurolinux/first-contact.toml
RUN echo '[neurokernel]\nlog_level = "info"\nmax_agents = 10\n' > /etc/neurolinux/neurokernel.toml
RUN echo '[neuronet]\nprotocol = "v1"\nport = 4001\n' > /etc/neurolinux/neuronet.toml

# Create systemd service directory
RUN mkdir -p /etc/systemd/system
RUN echo '[Unit]\nDescription=First Contact Protocol\nAfter=network.target\n\n[Service]\nExecStart=/app/first-contact\nRestart=on-failure\n\n[Install]\nWantedBy=multi-user.target' > /etc/systemd/system/first-contact.service
RUN echo '[Unit]\nDescription=Neuro Agent %i\nAfter=neurokernel.service\n\n[Service]\nExecStart=/bin/bash -c "echo Agent %i started"\nRestart=on-failure\n\n[Install]\nWantedBy=multi-user.target' > /etc/systemd/system/neuro-agent@.service
RUN echo '[Unit]\nDescription=NeuroKernel Service\nAfter=network.target\n\n[Service]\nExecStart=/app/neurokernel\nRestart=on-failure\n\n[Install]\nWantedBy=multi-user.target' > /etc/systemd/system/neurokernel.service
RUN echo '[Unit]\nDescription=NeuroNet Service\nAfter=network.target\n\n[Service]\nExecStart=/bin/bash -c "echo NeuroNet started"\nRestart=on-failure\n\n[Install]\nWantedBy=multi-user.target' > /etc/systemd/system/neuronet.service

# Add binaries to PATH
ENV PATH="/app:${PATH}"

# Command to run
CMD ["/app/first-contact"]