# NeuroHub Overview

NeuroHub is the cloud controller for the NeuroLinux distributed ecosystem. It provides device management, telemetry collection, OTA updates, and a user-friendly dashboard.

## What is NeuroHub?

NeuroHub is a cloud-based management platform that allows you to monitor and control NeuroLinux devices from a central location. It provides a comprehensive set of tools for device management, telemetry collection, OTA updates, and user management.

Key features include:
- **Device Management**: Register, monitor, and control NeuroLinux devices
- **Telemetry Collection**: Gather and visualize metrics from devices
- **OTA Updates**: Deploy software updates to devices remotely
- **User Management**: Control access to the NeuroHub dashboard
- **API Access**: Programmatically interact with NeuroHub

## Architecture

NeuroHub follows a modern web application architecture:

1. **Backend**: FastAPI (Python) with PostgreSQL and Redis
2. **Frontend**: React with Material-UI and Redux
3. **API**: RESTful API with WebSocket support
4. **Authentication**: JWT-based authentication
5. **Deployment**: Docker containers

![NeuroHub Architecture](../../images/neurohub-architecture.png)

## Components

### Backend

The NeuroHub backend is built with FastAPI and provides:

- **RESTful API**: HTTP endpoints for all functionality
- **WebSockets**: Real-time communication with devices
- **Database**: PostgreSQL for persistent storage
- **Caching**: Redis for performance optimization
- **Authentication**: JWT-based user authentication
- **Authorization**: Role-based access control

### Frontend

The NeuroHub frontend is built with React and provides:

- **Dashboard**: Overview of the NeuroLinux ecosystem
- **Device Management**: Interface for managing devices
- **Telemetry Visualization**: Charts and graphs for metrics
- **Update Management**: Interface for deploying updates
- **User Management**: Interface for managing users
- **Settings**: Configuration options

### Database Schema

NeuroHub uses a PostgreSQL database with the following main tables:

- **users**: User accounts and authentication
- **devices**: Registered NeuroLinux devices
- **telemetry**: Metrics collected from devices
- **updates**: Software updates for devices
- **deployments**: Records of update deployments

## User Interface

### Dashboard

The dashboard provides an overview of the NeuroLinux ecosystem:

- **Device Status**: Count of online/offline devices
- **Recent Activities**: Latest events in the system
- **System Health**: Status of key components
- **Quick Actions**: Common tasks

### Device Management

The device management interface allows you to:

- **Register Devices**: Add new devices to NeuroHub
- **View Device Details**: See detailed information about devices
- **Monitor Status**: Check if devices are online/offline
- **Control Devices**: Send commands to devices
- **Group Devices**: Organize devices into logical groups

### Telemetry

The telemetry interface allows you to:

- **View Metrics**: See real-time and historical metrics
- **Create Dashboards**: Customize metric visualizations
- **Set Alerts**: Get notified when metrics exceed thresholds
- **Export Data**: Download metrics for offline analysis

### Updates

The updates interface allows you to:

- **Upload Packages**: Add new software packages
- **Create Updates**: Define update configurations
- **Deploy Updates**: Send updates to devices
- **Monitor Progress**: Track update deployment status
- **Rollback Updates**: Revert to previous versions if needed

## API

NeuroHub provides a comprehensive REST API:

### Authentication

```
# Login
POST /api/auth/login
Content-Type: application/json
{ "username": "admin", "password": "password" }

# Response
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Device Management

```
# List devices
GET /api/devices/
Authorization: Bearer {token}

# Register a device
POST /api/devices/
Authorization: Bearer {token}
Content-Type: application/json
{
  "name": "edge-device-1",
  "device_type": "raspberry-pi",
  "location": "office"
}

# Get device details
GET /api/devices/{device_id}
Authorization: Bearer {token}

# Update device
PUT /api/devices/{device_id}
Authorization: Bearer {token}
Content-Type: application/json
{
  "name": "edge-device-1-updated",
  "location": "lab"
}

# Delete device
DELETE /api/devices/{device_id}
Authorization: Bearer {token}
```

### Telemetry

```
# Get telemetry for a device
GET /api/telemetry/{device_id}
Authorization: Bearer {token}

# Submit telemetry data
POST /api/telemetry/{device_id}
Authorization: Bearer {token}
Content-Type: application/json
{
  "cpu_usage": 45.2,
  "memory_usage": 60.5,
  "disk_usage": 32.1,
  "timestamp": "2025-10-20T12:34:56Z"
}
```

### Updates

```
# List available updates
GET /api/updates/
Authorization: Bearer {token}

# Create an update
POST /api/updates/
Authorization: Bearer {token}
Content-Type: application/json
{
  "name": "security-update-2025-10",
  "version": "1.2.3",
  "description": "Security patches for October 2025"
}

# Deploy an update to a device
POST /api/devices/{device_id}/deploy-update
Authorization: Bearer {token}
Content-Type: application/json
{
  "update_id": "update-123"
}
```

## Configuration

NeuroHub is configured through environment variables:

```
# Database
DATABASE_URL=postgresql://user:password@postgres:5432/neurohub

# Redis
REDIS_URL=redis://redis:6379/0

# API
API_SECRET_KEY=your_super_secret_key
API_HOST=0.0.0.0
API_PORT=8000

# Authentication
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Storage
STORAGE_PATH=/var/lib/neurohub/storage
```

## Deployment

NeuroHub is designed to be deployed using Docker:

```yaml
version: '3.8'

services:
  backend:
    image: neurolinux/neurohub-backend:latest
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://user:password@postgres:5432/neurohub
      - REDIS_URL=redis://redis:6379/0
      - API_SECRET_KEY=your_super_secret_key
    depends_on:
      - postgres
      - redis

  frontend:
    image: neurolinux/neurohub-frontend:latest
    ports:
      - "80:80"
    depends_on:
      - backend

  postgres:
    image: postgres:14-alpine
    environment:
      - POSTGRES_USER=user
      - POSTGRES_PASSWORD=password
      - POSTGRES_DB=neurohub
    volumes:
      - postgres_data:/var/lib/postgresql/data

  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data

volumes:
  postgres_data:
  redis_data:
```

## Integration with Other Components

NeuroHub integrates with other NeuroLinux components:

- **NeuroGrid**: Communicates with devices through the mesh network
- **NeuroStore**: Retrieves packages for OTA updates
- **NIS Protocol**: Provides AI capabilities for device management

## Next Steps

- [Device Management](device-management.md): Learn how to manage devices
- [Telemetry Collection](telemetry.md): Explore metrics collection
- [OTA Updates](ota-updates.md): Learn how to deploy updates
- [Dashboard Guide](dashboard.md): Navigate the NeuroHub dashboard
