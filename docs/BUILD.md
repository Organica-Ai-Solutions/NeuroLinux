# Building NeuroLinux

This document provides instructions for building and running the NeuroLinux operating system and its distributed components.

## Prerequisites

### For Yocto Build (Phase 1)
- Linux environment (native or VM)
- Docker and Docker Compose (for containerized build)
- 8GB+ RAM
- 100GB+ free disk space
- Git

### For Distributed Components (Phase 4)
- Docker and Docker Compose
- 4GB+ RAM
- 20GB+ free disk space

## Build Options

NeuroLinux can be built in two ways:
1. **Docker-based build** (recommended): Uses a Docker container to create a consistent build environment
2. **Native build**: Builds directly on your Linux system

## Building NeuroLinux Image

### Using the Build Script

The easiest way to build NeuroLinux is using the provided build script:

```bash
./build-neurolinux.sh
```

By default, this builds for Raspberry Pi 4 (64-bit) using Docker. You can customize the build with options:

```bash
./build-neurolinux.sh --machine=qemux86-64 --cpus=8 --memory=16G
```

Available options:
- `--machine=MACHINE`: Target machine (default: raspberrypi4-64)
- `--cpus=N`: Number of CPUs to use for Docker build (default: 4)
- `--memory=MEM`: Memory limit for Docker build (default: 8G)
- `--build-type=TYPE`: Build type: docker or native (default: docker)
- `--image-type=TYPE`: Image type: full or minimal (default: full)

### Manual Build

#### Docker-based Build

1. Navigate to the runtime directory:
   ```bash
   cd phase1-runtime
   ```

2. Run the Docker build script:
   ```bash
   ./build-with-docker.sh
   ```

#### Native Build

1. Set up the Yocto build environment on your Linux system
2. Navigate to the runtime directory:
   ```bash
   cd phase1-runtime
   ```

3. Run the native build script:
   ```bash
   ./build_neurolinux_image.sh
   ```

## Running Distributed Components

The NeuroLinux distributed components (Phase 4) can be run using Docker Compose.

### Using the Run Script

The easiest way to run the components is using the provided run script:

```bash
./run-neurolinux.sh start
```

This starts all components. You can also start specific components:

```bash
./run-neurolinux.sh start neurohub
```

Available actions:
- `start`: Start the containers
- `stop`: Stop the containers
- `restart`: Restart the containers
- `status`: Show container status
- `logs`: Show container logs
- `build`: Build the containers
- `clean`: Remove containers and volumes

Available services:
- `all`: All services
- `neurogrid`: NeuroGrid distributed communication
- `neurohub`: NeuroHub cloud controller
- `neurostore`: NeuroStore package registry
- `nis-bridge`: NIS Protocol integration bridge
- `infra`: Infrastructure services (PostgreSQL, Redis)
- `monitoring`: Monitoring services (Prometheus, Grafana)

### Manual Docker Compose

You can also use Docker Compose directly:

```bash
# Start all services
docker-compose up -d

# Start specific services
docker-compose up -d neurohub-backend neurohub-frontend

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

## Accessing Components

After starting the services, you can access them at:

- NeuroHub Dashboard: http://localhost:80
- NeuroStore Registry: http://localhost:81
- Grafana Monitoring: http://localhost:3000 (admin/admin)
- NeuroHub API: http://localhost:8000
- NeuroStore API: http://localhost:8002
- NeuroGrid API: http://localhost:8001

## Deploying the Image

After building, the NeuroLinux image can be found in:

```
phase1-runtime/build/tmp/deploy/images/MACHINE/
```

Where `MACHINE` is the target machine you selected (e.g., raspberrypi4-64).

For Raspberry Pi:
1. Flash the image to an SD card using a tool like Etcher or dd
2. Insert the SD card into your Raspberry Pi and power it on

For QEMU:
1. Use the provided QEMU scripts in the `phase1-runtime/scripts` directory to run the image in a virtual machine
