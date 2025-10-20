# NeuroLinux Development Guide

## Getting Started

Welcome to NeuroLinux development! This guide will help you set up your development environment and contribute to the project.

## Prerequisites

### Hardware Requirements

**Development Machine**:
- CPU: 4+ cores (8+ recommended)
- RAM: 16GB minimum (32GB recommended for Yocto builds)
- Storage: 200GB+ free space (SSD recommended)
- OS: Ubuntu 20.04+ or similar Linux distribution

**Target Devices** (for testing):
- Raspberry Pi 4 (4GB+ RAM)
- NVIDIA Jetson Nano/Xavier
- Intel NUC or x86_64 machine

### Software Requirements

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Essential build tools
sudo apt install -y build-essential git curl wget

# Yocto dependencies
sudo apt install -y gawk wget git-core diffstat unzip texinfo \
    gcc-multilib chrpath socat cpio python3 python3-pip \
    python3-pexpect xz-utils debianutils iputils-ping \
    libsdl1.2-dev xterm

# Rust toolchain
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source $HOME/.cargo/env

# Go toolchain
wget https://go.dev/dl/go1.21.0.linux-amd64.tar.gz
sudo tar -C /usr/local -xzf go1.21.0.linux-amd64.tar.gz
export PATH=$PATH:/usr/local/go/bin

# Python environment
sudo apt install -y python3.10 python3.10-venv python3-pip
python3 -m pip install --upgrade pip

# Docker (optional but recommended)
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER

# Additional tools
sudo apt install -y cmake ninja-build pkg-config \
    libzmq3-dev protobuf-compiler
```

## Project Setup

### 1. Clone the Repository

```bash
cd ~/Desktop
# Assuming NeuroLinux folder already exists
cd NeuroLinux
```

### 2. Initialize Git

```bash
git init
git add .
git commit -m "Initial NeuroLinux project structure"
```

### 3. Set Up NIS Protocol Link

```bash
cd phase0-foundation
./setup_nis_integration.sh
```

## Development Workflow

### Phase 0: Foundation

```bash
cd ~/Desktop/NeuroLinux/phase0-foundation

# Analyze NIS Protocol
./analyze_codebase.sh

# Test NIS Bridge API
python3 nis_bridge_api.py

# Review integration plan
cat integration_plan.md
```

### Phase 1: Runtime

```bash
cd ~/Desktop/NeuroLinux/phase1-runtime

# Build Linux image (requires Ubuntu/Linux)
# WARNING: First build takes 2-4 hours
./build_neurolinux_image.sh

# For macOS users, use Docker:
docker run -it --rm -v $(pwd):/work crops/poky:ubuntu-20.04 bash
cd /work
./build_neurolinux_image.sh
```

### Phase 2: NeuroKernel

```bash
cd ~/Desktop/NeuroLinux/phase2-neurokernel

# Build neurokernel
cargo build --release

# Run tests
cargo test

# Run neurokernel
./target/release/neurokernel --config config/neurokernel.toml
```

### Phase 3: System

```bash
cd ~/Desktop/NeuroLinux/phase3-system

# Build neuroctl
cd neuroctl
go build -o neuroctl

# Test neuroctl
./neuroctl status

# Build kernel module (requires kernel headers)
cd ../neurocore
make
sudo insmod neurocore.ko
```

### Phase 4: Distributed

```bash
cd ~/Desktop/NeuroLinux/phase4-distributed

# Start NeuroHub locally
cd neurohub
docker-compose up -d

# Test NeuroForge SDK
cd ../neuroforge-sdk/python
pip install -e .
python examples/simple_agent.py
```

## Code Style & Standards

### Python
- Follow PEP 8
- Use type hints
- Black formatter
- isort for imports

```bash
pip install black isort mypy
black .
isort .
mypy .
```

### Rust
- Follow Rust standard style
- Use clippy for linting
- rustfmt for formatting

```bash
cargo fmt
cargo clippy -- -D warnings
```

### Go
- Follow Go standard style
- Use gofmt

```bash
go fmt ./...
go vet ./...
```

## Testing

### Unit Tests

```bash
# Rust
cargo test

# Python
pytest

# Go
go test ./...
```

### Integration Tests

```bash
# Phase-specific integration tests
cd phase2-neurokernel
cargo test --test integration_tests
```

### End-to-End Tests

```bash
# Full system tests
cd ~/Desktop/NeuroLinux/tests
./run_e2e_tests.sh
```

## Debugging

### Rust Debugging

```bash
# With GDB
rust-gdb target/debug/neurokernel

# With LLDB
rust-lldb target/debug/neurokernel

# With logging
RUST_LOG=debug cargo run
```

### Kernel Module Debugging

```bash
# View kernel logs
sudo dmesg | tail -f

# Enable debug output
echo 8 > /proc/sys/kernel/printk
```

## Contributing

### Branch Naming

- `feature/description` - New features
- `bugfix/description` - Bug fixes
- `docs/description` - Documentation
- `refactor/description` - Code refactoring

### Commit Messages

Follow conventional commits:

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Code style changes
- `refactor`: Code refactoring
- `test`: Tests
- `chore`: Build/tooling changes

Example:
```
feat(neurokernel): add resource scheduler

Implemented priority-based scheduling with resource limits.
Supports CPU and memory quotas per agent.

Closes #123
```

### Pull Request Process

1. Create feature branch
2. Make changes
3. Write tests
4. Update documentation
5. Run linters and tests
6. Submit PR with description
7. Address review comments
8. Merge after approval

## Documentation

### Inline Documentation

- Python: Docstrings (Google style)
- Rust: Doc comments (`///`)
- Go: Godoc comments

### External Documentation

```bash
# Generate Rust docs
cargo doc --open

# Generate Python docs
cd docs
make html

# Generate Go docs
godoc -http=:6060
```

## Performance Profiling

### Rust

```bash
# CPU profiling
cargo install flamegraph
cargo flamegraph --bin neurokernel

# Memory profiling
cargo install cargo-instruments
cargo instruments --bin neurokernel
```

### Python

```bash
# CPU profiling
python -m cProfile -o profile.stats nis_bridge_api.py
python -m pstats profile.stats

# Memory profiling
pip install memory_profiler
python -m memory_profiler script.py
```

## Continuous Integration

### GitHub Actions (example)

```yaml
# .github/workflows/ci.yml
name: CI

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Install Rust
        uses: actions-rs/toolchain@v1
        with:
          toolchain: stable
      - name: Run tests
        run: cargo test --all
      - name: Run clippy
        run: cargo clippy -- -D warnings
```

## Troubleshooting

### Yocto Build Issues

**Problem**: Out of disk space
```bash
# Clean build artifacts
bitbake -c cleanall neurolinux-image
```

**Problem**: Build fails with missing dependency
```bash
# Update recipes
bitbake -c cleansstate <recipe-name>
bitbake <recipe-name>
```

### Rust Compilation Issues

**Problem**: Linker errors
```bash
# Install missing libraries
sudo apt install libzmq3-dev
```

**Problem**: Version conflicts
```bash
# Update dependencies
cargo update
```

### Runtime Issues

**Problem**: Service won't start
```bash
# Check systemd status
systemctl status neurokernel.service

# View logs
journalctl -u neurokernel.service -f
```

## Resources

- [Yocto Project Documentation](https://docs.yoctoproject.org/)
- [Rust Book](https://doc.rust-lang.org/book/)
- [Go Documentation](https://go.dev/doc/)
- [Linux Kernel Development](https://www.kernel.org/doc/)

## Community

- GitHub Discussions: Coming soon
- Discord Server: Coming soon
- Mailing List: Coming soon

## License

NeuroLinux is licensed under the MIT License. See [LICENSE](../LICENSE) for details.
