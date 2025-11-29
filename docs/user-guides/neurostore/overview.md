# NeuroStore Overview

NeuroStore is the package registry for the NeuroLinux distributed ecosystem. It provides package storage, version management, security scanning, and dependency resolution.

## What is NeuroStore?

NeuroStore is a comprehensive package registry designed specifically for NeuroLinux. It allows developers to publish, discover, and download packages for NeuroLinux devices. It also provides security scanning to ensure packages are safe to use.

Key features include:
- **Package Repository**: Store and retrieve NeuroLinux packages
- **Version Management**: Track multiple versions of packages
- **Security Scanning**: Detect vulnerabilities and malware
- **Dependency Resolution**: Handle package dependencies
- **Search and Discovery**: Find relevant packages

## Architecture

NeuroStore follows a modern web application architecture:

1. **Backend**: FastAPI (Python) with PostgreSQL and Redis
2. **Frontend**: React with Material-UI and Redux
3. **API**: RESTful API for package management
4. **Security Scanner**: Advanced vulnerability detection
5. **Storage**: Efficient package storage and retrieval

![NeuroStore Architecture](../../images/neurostore-architecture.png)

## Components

### Backend

The NeuroStore backend is built with FastAPI and provides:

- **Package API**: Endpoints for package management
- **User API**: User authentication and authorization
- **Security API**: Package scanning and vulnerability reporting
- **Search API**: Package discovery and filtering
- **Database**: PostgreSQL for metadata storage
- **Storage**: File system or object storage for packages

### Frontend

The NeuroStore frontend is built with React and provides:

- **Package Browser**: Interface for discovering packages
- **Package Detail**: Detailed information about packages
- **Publishing Interface**: Tools for uploading packages
- **Security Dashboard**: View security scan results
- **User Profile**: Manage user settings and packages

### Security Scanner

The security scanner analyzes packages for:

- **Malware**: Detection of malicious code
- **Vulnerabilities**: Known security issues in dependencies
- **License Compliance**: Checking license compatibility
- **Code Quality**: Identifying potential issues
- **Resource Usage**: Analyzing resource requirements

## User Interface

### Package Browser

The package browser allows you to:

- **Search Packages**: Find packages by name, description, or tags
- **Filter Results**: Narrow down by category, author, or version
- **Sort Packages**: Order by relevance, popularity, or date
- **View Details**: See package information and documentation

### Package Detail

The package detail page shows:

- **Basic Information**: Name, version, description
- **Metadata**: Author, license, tags, dependencies
- **Documentation**: README and usage instructions
- **Security Scan Results**: Vulnerabilities and issues
- **Version History**: Previous versions and changes
- **Download Statistics**: Popularity metrics

### Publishing Interface

The publishing interface allows you to:

- **Upload Packages**: Submit new packages to the registry
- **Update Metadata**: Edit package information
- **Manage Versions**: Add new versions or deprecate old ones
- **View Security Scans**: Check for vulnerabilities
- **Track Downloads**: Monitor package usage

## Package Format

NeuroStore uses a standardized package format:

```
package-name-1.0.0.tar.gz
├── manifest.json       # Package metadata
├── README.md           # Documentation
├── LICENSE             # License information
├── src/                # Source code
├── lib/                # Libraries
├── bin/                # Binaries
└── config/             # Configuration files
```

The `manifest.json` file contains metadata:

```json
{
  "name": "example-package",
  "version": "1.0.0",
  "description": "An example package for NeuroLinux",
  "author": "NeuroLinux Team",
  "license": "MIT",
  "tags": ["example", "documentation"],
  "dependencies": {
    "core-lib": "^2.0.0",
    "util-package": "~1.5.0"
  },
  "main": "src/main.py",
  "bin": {
    "example-cli": "bin/cli.py"
  }
}
```

## API

NeuroStore provides a comprehensive REST API:

### Authentication

```
# Login
POST /api/token
Content-Type: application/x-www-form-urlencoded
username=user&password=pass

# Response
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

### Package Management

```
# List packages
GET /api/packages/
Authorization: Bearer {token}

# Get package details
GET /api/packages/{package_id}
Authorization: Bearer {token}

# Create a package
POST /api/packages/
Authorization: Bearer {token}
Content-Type: multipart/form-data
file=@package-file.tar.gz
metadata={"name": "example", "version": "1.0.0", ...}

# Update package metadata
PUT /api/packages/{package_id}
Authorization: Bearer {token}
Content-Type: application/json
{
  "description": "Updated description",
  "tags": ["updated", "example"]
}

# Delete a package
DELETE /api/packages/{package_id}
Authorization: Bearer {token}
```

### Security Scanning

```
# Scan a package
POST /api/security/scan
Authorization: Bearer {token}
Content-Type: multipart/form-data
file=@package-file.tar.gz
package_id=package-123

# Get scan results
GET /api/security/results/{package_id}
Authorization: Bearer {token}
```

### Search

```
# Search packages
GET /api/packages/search?q=example
Authorization: Bearer {token}

# Advanced search
GET /api/packages/search/advanced?category=tools&author=neurolinux&tag=ai
Authorization: Bearer {token}
```

## Configuration

NeuroStore is configured through environment variables:

```
# Database
DATABASE_URL=postgresql://user:password@postgres:5432/neurostore

# Redis
REDIS_URL=redis://redis:6379/0

# API
API_SECRET_KEY=your_super_secret_key
API_HOST=0.0.0.0
API_PORT=8000

# Storage
STORAGE_PATH=/var/lib/neurostore/packages
MAX_PACKAGE_SIZE_MB=100

# Security Scanner
SCANNER_ENABLED=true
SCANNER_TIMEOUT_SEC=300
MALWARE_DB_PATH=/var/lib/neurostore/security/malware-signatures.db
```

## Integration with Other Components

NeuroStore integrates with other NeuroLinux components:

- **NeuroHub**: Provides packages for OTA updates
- **NeuroForge**: Publishes packages developed with the SDK
- **NeuroGrid**: Distributes package information across the network

## Usage Examples

### Publishing a Package

1. Create a package with the required structure
2. Compress it as a TAR.GZ file
3. Log in to NeuroStore
4. Navigate to "Publish"
5. Fill in the package details
6. Upload the package file
7. Submit for security scanning
8. Review the scan results
9. Publish the package if it passes the scan

### Downloading a Package

1. Search for the package by name or browse categories
2. Select the desired package
3. Choose the version to download
4. Click the "Download" button
5. Use the package in your NeuroLinux project

## Next Steps

- [Package Management](package-management.md): Learn how to manage packages
- [Security Scanning](security-scanning.md): Understand the security features
- [Dependency Resolution](dependency-resolution.md): Learn how dependencies work
- [Registry Interface](registry-interface.md): Navigate the NeuroStore interface
