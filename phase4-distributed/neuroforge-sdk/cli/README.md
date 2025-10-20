# NeuroForge CLI

Command-line interface for the NeuroForge SDK, providing tools for developing, deploying, and managing NeuroLinux applications.

## Features

- **Project Management**: Create, build, and manage NeuroLinux projects
- **Device Management**: Register, configure, and monitor devices
- **Deployment**: Deploy applications to NeuroLinux devices
- **Development Tools**: Generate code, templates, and scaffolding
- **Diagnostics**: Troubleshoot and debug NeuroLinux applications

## Installation

### Using pip

```bash
pip install neuroforge-cli
```

### From Source

```bash
git clone https://github.com/Organica-Ai-Solutions/NeuroLinux.git
cd NeuroLinux/phase4-distributed/neuroforge-sdk/cli
pip install -e .
```

## Quick Start

### Initialize a New Project

```bash
neuroforge init my-project
cd my-project
```

### Create a Component

```bash
neuroforge create component my-component
```

### Build the Project

```bash
neuroforge build
```

### Deploy to a Device

```bash
neuroforge deploy --device device-id
```

## Commands

### Project Management

- `neuroforge init [project-name]`: Initialize a new project
- `neuroforge create [component-type] [name]`: Create a new component
- `neuroforge build`: Build the project
- `neuroforge clean`: Clean build artifacts

### Device Management

- `neuroforge device list`: List registered devices
- `neuroforge device register [device-id]`: Register a new device
- `neuroforge device info [device-id]`: Show device information
- `neuroforge device logs [device-id]`: Show device logs

### Deployment

- `neuroforge deploy`: Deploy the project
- `neuroforge rollback`: Rollback to previous version
- `neuroforge status`: Show deployment status

### Development Tools

- `neuroforge generate [generator] [name]`: Generate code from templates
- `neuroforge lint`: Lint the project
- `neuroforge test`: Run tests

### Configuration

- `neuroforge config set [key] [value]`: Set configuration value
- `neuroforge config get [key]`: Get configuration value
- `neuroforge config list`: List all configuration values

## Configuration

NeuroForge CLI uses a configuration file located at `~/.neuroforge/config.yaml`. You can edit this file directly or use the `neuroforge config` commands.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
