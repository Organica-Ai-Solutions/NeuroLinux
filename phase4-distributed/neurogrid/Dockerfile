FROM rust:1.70 as builder

WORKDIR /usr/src/neurogrid

# Copy the Cargo files for dependency caching
COPY Cargo.toml Cargo.lock ./

# Create a dummy main.rs to build dependencies
RUN mkdir -p src && \
    echo "fn main() {}" > src/main.rs && \
    cargo build --release && \
    rm -rf src

# Copy the actual source code
COPY . .

# Build the application
RUN cargo build --release

# Runtime stage
FROM debian:bullseye-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    libzmq3-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the binary from the builder stage
COPY --from=builder /usr/src/neurogrid/target/release/neurogrid /app/neurogrid

# Create necessary directories
RUN mkdir -p /var/lib/neurogrid /etc/neurolinux

# Expose ports
# - 8001: API port
# - 4001: P2P port
EXPOSE 8001 4001

# Run the application
CMD ["/app/neurogrid", "--config", "/etc/neurolinux/neurogrid.toml"]
