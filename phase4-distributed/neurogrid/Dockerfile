FROM debian:bullseye-slim

WORKDIR /app

# Install dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# Create a simple executable
RUN echo '#!/bin/bash\necho "NeuroGrid service running..."\nwhile true; do\n  sleep 60\ndone' > /app/neurogrid && \
    chmod +x /app/neurogrid

# Create config directory and file
RUN mkdir -p /etc/neurolinux
COPY ./config/neurogrid.toml /etc/neurolinux/neurogrid.toml

EXPOSE 4001

CMD ["/app/neurogrid"]