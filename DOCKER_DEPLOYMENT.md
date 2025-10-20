# NeuroLinux Docker Deployment Guide

This guide explains how to deploy the NeuroLinux distributed ecosystem using Docker and Docker Compose.

## 🚀 Overview

The Docker deployment includes all major components of the NeuroLinux distributed ecosystem:

- **NeuroGrid**: Distributed communication system
- **NeuroHub**: Cloud controller with backend API and frontend dashboard
- **NeuroStore**: Package registry with security scanning
- **NIS Protocol**: AI capabilities with multi-agent orchestration
- **Infrastructure**: PostgreSQL, Redis, Prometheus, and Grafana

## 📋 Prerequisites

- Docker Engine 20.10.0+
- Docker Compose 2.0.0+
- 8GB+ RAM
- 20GB+ free disk space
- Internet connection for pulling images

## 🛠️ Quick Start

1. **Clone the repository**:
   ```bash
   git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
   cd NeuroLinux
   ```

2. **Set up environment variables**:
   ```bash
   cp .env-docker-example .env
   # Edit .env with your settings
   ```

3. **Start the services**:
   ```bash
   ./run-docker.sh start
   ```

4. **Access the services**:
   - NeuroHub Dashboard: http://localhost
   - NeuroStore Registry: http://localhost:81
   - Grafana: http://localhost:3000 (default: admin/admin)

## 🧰 Helper Script

The `run-docker.sh` script provides convenient commands for managing the deployment:

```bash
# Start all services
./run-docker.sh start

# Check status
./run-docker.sh status

# View logs
./run-docker.sh logs

# Stop all services
./run-docker.sh stop

# Restart all services
./run-docker.sh restart

# Rebuild Docker images
./run-docker.sh build

# Clean up (remove containers and volumes)
./run-docker.sh clean
```

## 🔧 Configuration

### Environment Variables

Edit the `.env` file to configure:

- Database credentials
- API security keys
- LLM provider API keys
- Node identification

### Component Configuration

- **NeuroGrid**: `/config/neurogrid.toml`
- **NeuroHub**: `/config/neurohub.toml`
- **NeuroStore**: `/config/neurostore.toml`
- **NIS Protocol**: `/phase4-distributed/nis-integration/config/integration.yaml`

## 📊 Monitoring

The deployment includes Prometheus and Grafana for monitoring:

- **Prometheus**: http://localhost:9090
- **Grafana**: http://localhost:3000

Default Grafana credentials:
- Username: admin
- Password: admin (or the value of `GRAFANA_PASSWORD` in your `.env` file)

## 🔒 Security Notes

- The default configuration is **not** production-ready from a security perspective
- For production, consider:
  - Using strong, unique passwords
  - Enabling TLS/SSL
  - Setting up proper network isolation
  - Implementing authentication for all services
  - Using Docker secrets for sensitive information

## 🧪 Testing

To run basic tests on your deployment:

```bash
# Check if all services are running
./run-docker.sh status

# Test NeuroHub API
curl http://localhost:8000/api/health

# Test NeuroStore API
curl http://localhost:8002/api/health

# Test NeuroGrid API
curl http://localhost:8001/api/status
```

## 📚 Documentation

For more detailed information, see:

- [NeuroHub Documentation](phase4-distributed/neurohub/README.md)
- [NeuroStore Documentation](phase4-distributed/neurostore/README.md)
- [NeuroGrid Documentation](phase4-distributed/neurogrid/README.md)
- [NIS Protocol Integration](phase4-distributed/nis-integration/README.md)

## 🛑 Troubleshooting

### Common Issues

1. **Services fail to start**:
   - Check logs: `./run-docker.sh logs`
   - Ensure ports are not already in use
   - Verify Docker has enough resources

2. **Database connection errors**:
   - Check PostgreSQL logs: `docker-compose logs postgres`
   - Verify database initialization completed successfully

3. **API connectivity issues**:
   - Ensure all services are running: `./run-docker.sh status`
   - Check network configuration

4. **Permission errors**:
   - Verify file permissions for mounted volumes
   - Check user/group IDs in containers

### Getting Help

If you encounter issues not covered here, please:

1. Check the logs: `./run-docker.sh logs`
2. Review component-specific documentation
3. Open an issue on GitHub with detailed information
