# NeuroHub - Cloud Controller for NeuroLinux

NeuroHub is the cloud controller component of the NeuroLinux distributed system. It provides a centralized management interface for monitoring and controlling NeuroLinux devices across a distributed network.

## Features

- **Device Management**: Register, monitor, and manage NeuroLinux devices
- **Telemetry**: Real-time metrics and performance monitoring
- **Updates**: Deploy software updates to devices
- **Configuration**: Centralized configuration management
- **API**: RESTful API for integration with other systems

## Architecture

NeuroHub consists of two main components:

1. **Backend**: FastAPI application providing the REST API and business logic
2. **Frontend**: React-based dashboard for user interaction

## Prerequisites

- Docker and Docker Compose
- Git

## Quick Start

### Using Docker Compose

1. Clone the repository:
   ```
   git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
   cd NeuroLinux/phase4-distributed/neurohub
   ```

2. Start the services:
   ```
   docker-compose up -d
   ```

3. Access the dashboard:
   - Frontend: http://localhost:8000
   - API Documentation: http://localhost:8000/docs
   - PgAdmin: http://localhost:5050 (admin@example.com / admin)
   - Grafana: http://localhost:3000 (admin / admin)

### Development Setup

#### Backend

1. Create a virtual environment:
   ```
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

3. Run the development server:
   ```
   uvicorn main:app --reload
   ```

#### Frontend

1. Install dependencies:
   ```
   cd frontend
   npm install
   ```

2. Start the development server:
   ```
   npm start
   ```

## API Documentation

When the backend is running, you can access the API documentation at:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Environment Variables

The following environment variables can be configured:

- `DATABASE_URL`: PostgreSQL connection string
- `REDIS_HOST`: Redis host
- `REDIS_PORT`: Redis port
- `REDIS_DB`: Redis database
- `LOG_LEVEL`: Logging level (debug, info, warning, error)
- `CORS_ORIGINS`: CORS allowed origins
- `JWT_SECRET`: Secret key for JWT tokens
- `JWT_ALGORITHM`: Algorithm for JWT tokens
- `JWT_EXPIRATION`: JWT token expiration time in seconds

## Monitoring

NeuroHub includes a monitoring stack with Prometheus and Grafana:

- Prometheus: http://localhost:9090
- Grafana: http://localhost:3000

## License

This project is licensed under the MIT License - see the LICENSE file for details.
