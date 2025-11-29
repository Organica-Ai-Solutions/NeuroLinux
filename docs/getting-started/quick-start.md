# NeuroLinux Quick Start Guide

This guide will help you get started with NeuroLinux quickly using Docker. For more detailed installation options, see the [Installation Guide](../installation/manual-installation.md).

## Prerequisites

Before you begin, make sure you have:

- **Docker Engine** (20.10.0 or later)
- **Docker Compose** (2.0.0 or later)
- **Git** (to clone the repository)
- **8GB+ RAM** (recommended)
- **20GB+ free disk space**

## Step 1: Clone the Repository

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux
```

## Step 2: Set Up Environment Variables

```bash
cp .env-docker-example .env
```

Open the `.env` file in your favorite text editor and configure the settings:

```bash
# Example: Setting up API keys
OPENAI_API_KEY=your_openai_key_here
API_SECRET_KEY=your_custom_secret_key_here
```

## Step 3: Start the Services

```bash
./run-docker.sh start
```

This will start all NeuroLinux components:
- NeuroGrid (distributed communication)
- NeuroHub (cloud controller)
- NeuroStore (package registry)
- NIS Protocol integration
- Infrastructure services (PostgreSQL, Redis, etc.)
- Monitoring (Prometheus, Grafana)

## Step 4: Access the Web Interfaces

Once all services are running, you can access:

- **NeuroHub Dashboard**: http://localhost
- **NeuroStore Registry**: http://localhost:81
- **Grafana Monitoring**: http://localhost:3000

Default login credentials:
- **NeuroHub/NeuroStore**: admin / admin
- **Grafana**: admin / admin

## Step 5: Explore the System

### Check System Status

```bash
./run-docker.sh status
```

### View Logs

```bash
./run-docker.sh logs
```

### Test the APIs

```bash
# Test NeuroHub API
curl http://localhost:8000/api/health

# Test NeuroStore API
curl http://localhost:8002/api/health

# Test NeuroGrid API
curl http://localhost:8001/api/status
```

## Step 6: Register a Device

1. Open the NeuroHub Dashboard at http://localhost
2. Log in with the default credentials
3. Navigate to "Devices" → "Add Device"
4. Fill in the device details:
   - Name: TestDevice
   - Type: Generic
   - Location: Local
5. Click "Add Device"

## Step 7: Upload a Package

1. Open the NeuroStore Registry at http://localhost:81
2. Log in with the default credentials
3. Navigate to "Publish"
4. Fill in the package details:
   - Name: test-package
   - Version: 1.0.0
   - Description: Test package
   - Author: Your Name
5. Upload a ZIP or TAR.GZ file containing your package
6. Click "Publish"

## Step 8: Deploy a Package to a Device

1. Return to the NeuroHub Dashboard
2. Navigate to "Devices" → "TestDevice"
3. Click on the "Updates" tab
4. Select "test-package" from the available packages
5. Click "Deploy"

## Step 9: Monitor the System

1. Open Grafana at http://localhost:3000
2. Log in with the default credentials
3. Navigate to "Dashboards" → "NeuroLinux Overview"
4. Explore the metrics and visualizations

## Step 10: Stop the Services

When you're done, stop the services:

```bash
./run-docker.sh stop
```

## Next Steps

- [NeuroKernel Guide](../user-guides/system/neurokernel-overview.md): Learn about the core system
- [NeuroGrid Guide](../user-guides/neurogrid/overview.md): Explore distributed communication
- [NeuroHub Guide](../user-guides/neurohub/overview.md): Discover cloud controller features
- [NeuroStore Guide](../user-guides/neurostore/overview.md): Learn about package management
- [NIS Protocol Guide](../user-guides/nis-integration/overview.md): Explore AI capabilities

## Troubleshooting

If you encounter issues:

1. Check the logs: `./run-docker.sh logs`
2. Ensure all ports are available
3. Verify Docker has enough resources
4. See the [Troubleshooting Guide](../troubleshooting/common-issues.md) for common issues
