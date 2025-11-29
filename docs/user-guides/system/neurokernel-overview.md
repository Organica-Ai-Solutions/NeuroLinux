# NeuroKernel Overview

NeuroKernel is the core system component of NeuroLinux. It provides agent process management, scheduling, inter-process communication, and system monitoring capabilities.

## What is NeuroKernel?

NeuroKernel is a Rust-based agent process manager that serves as the foundation of the NeuroLinux operating system. It handles the lifecycle of agents (self-contained processes), manages resources, facilitates communication between agents, and monitors system health.

Key features include:
- **Agent Management**: Process lifecycle control
- **Priority-based Scheduling**: Resource allocation
- **IPC Mechanisms**: Inter-process communication
- **System Monitoring**: Health checks and metrics
- **Hardware Abstraction**: Device access through HAL

## Architecture

NeuroKernel follows a modular architecture:

1. **Core**: Central management and coordination
2. **Agent Manager**: Process lifecycle control
3. **Scheduler**: Resource allocation and prioritization
4. **IPC**: Communication mechanisms
5. **Monitoring**: System health and metrics
6. **HAL**: Hardware abstraction layer

![NeuroKernel Architecture](../../images/neurokernel-architecture.png)

## Components

### Core

The core component provides:

- **Initialization**: System startup and configuration
- **Command Processing**: Handling external commands
- **Event Loop**: Asynchronous event handling
- **Shutdown**: Graceful system termination
- **Error Handling**: System-wide error management

### Agent Manager

The agent manager handles:

- **Process Spawning**: Creating new agent processes
- **Process Termination**: Stopping agents
- **Lifecycle Control**: Starting, pausing, resuming agents
- **Status Tracking**: Monitoring agent state
- **Resource Limits**: Enforcing memory and CPU constraints

### Scheduler

The scheduler provides:

- **Priority Queues**: Organizing agents by priority
- **Resource Allocation**: Distributing CPU and memory
- **Fairness Policies**: Ensuring equitable access
- **Preemption**: Interrupting lower-priority agents
- **Deadline Management**: Handling time-sensitive tasks

### IPC Mechanisms

The IPC component enables:

- **ZeroMQ Messaging**: Pub/sub and req/rep patterns
- **Shared Memory**: Zero-copy data transfer
- **Unix Domain Sockets**: Local communication
- **Named Pipes**: Stream-based communication
- **Event Channels**: Asynchronous notifications

### Monitoring

The monitoring component provides:

- **Health Checks**: Verifying system functionality
- **Resource Metrics**: CPU, memory, disk usage
- **Performance Tracking**: Throughput and latency
- **Event Logging**: Recording system events
- **Alert Generation**: Notifying about issues

### Hardware Abstraction Layer (HAL)

The HAL provides:

- **Sensor Access**: Reading from physical sensors
- **Camera Control**: Capturing and processing images
- **Actuator Control**: Manipulating physical devices
- **GPIO Management**: Controlling digital pins
- **Bus Communication**: I2C, SPI, UART interfaces

## Command Line Interface

NeuroKernel is controlled through the `neuroctl` command-line tool:

```bash
# Start an agent
neuroctl agent start my-agent

# Stop an agent
neuroctl agent stop my-agent

# Restart an agent
neuroctl agent restart my-agent

# List all agents
neuroctl agent list

# Show agent status
neuroctl agent status my-agent

# View agent logs
neuroctl agent logs my-agent

# Show system status
neuroctl system status

# Monitor system resources
neuroctl system monitor

# Show system version
neuroctl system version
```

## Configuration

NeuroKernel is configured through a TOML file:

```toml
[kernel]
name = "neurokernel"
version = "0.4.0"
log_level = "info"
data_dir = "/var/lib/neurolinux"

[agent_manager]
max_agents = 100
auto_restart = true
restart_backoff_ms = 1000
restart_max_attempts = 5

[scheduler]
default_priority = 50
time_slice_ms = 100
preemption_enabled = true

[ipc]
zeromq_enabled = true
zeromq_pub_port = 5555
zeromq_rep_port = 5556
shared_memory_enabled = true
shared_memory_size_mb = 64

[monitoring]
health_check_interval_ms = 5000
metrics_collection_interval_ms = 1000
metrics_retention_hours = 24

[hal]
enable_sensors = true
enable_cameras = true
enable_actuators = true
enable_gpio = true
```

## Agent Configuration

Each agent is configured through a YAML file:

```yaml
name: example-agent
description: An example agent for demonstration
version: 1.0.0
author: NeuroLinux Team

execution:
  command: /opt/neurolinux/bin/example-agent
  args: ["--config", "/etc/neurolinux/example-agent.conf"]
  working_dir: /opt/neurolinux
  environment:
    LOG_LEVEL: info
    RUST_BACKTRACE: 1

resources:
  cpu_limit: 50  # percentage
  memory_limit_mb: 256
  file_descriptors: 1024
  disk_quota_mb: 1000

scheduling:
  priority: 50  # 0-100, higher is more important
  realtime: false
  time_slice_ms: 100

lifecycle:
  auto_start: true
  auto_restart: true
  restart_backoff_ms: 1000
  restart_max_attempts: 5
  shutdown_timeout_ms: 5000

ipc:
  subscribe_topics: ["system.events", "sensors.data"]
  publish_topics: ["example.events", "example.data"]
  request_endpoints: ["system.service", "database.service"]
  reply_endpoints: ["example.service"]
  shared_memory_access: true
```

## API

NeuroKernel provides a Rust API for programmatic control:

```rust
use neurokernel::{Kernel, Config, Agent, AgentConfig};

// Create a kernel with default configuration
let config = Config::default();
let kernel = Kernel::new(config)?;

// Start the kernel
kernel.start().await?;

// Create an agent configuration
let agent_config = AgentConfig::new("example-agent")
    .with_command("/opt/neurolinux/bin/example-agent")
    .with_args(&["--config", "/etc/neurolinux/example-agent.conf"])
    .with_priority(50)
    .with_memory_limit(256);

// Create and start an agent
let agent = Agent::new(agent_config);
kernel.agent_manager().start_agent(agent).await?;

// Get agent status
let status = kernel.agent_manager().get_agent_status("example-agent").await?;
println!("Agent status: {:?}", status);

// Stop an agent
kernel.agent_manager().stop_agent("example-agent").await?;

// Stop the kernel
kernel.stop().await?;
```

## Integration with Other Components

NeuroKernel integrates with other NeuroLinux components:

- **NeuroGrid**: Enables distributed agent management
- **NeuroHub**: Provides remote management capabilities
- **NeuroStore**: Deploys agents from packages
- **NIS Protocol**: Adds AI capabilities to agents

## Use Cases

NeuroKernel enables various scenarios:

- **IoT Edge Computing**: Run agents on resource-constrained devices
- **Real-time Control**: Manage time-sensitive control systems
- **AI Inference**: Execute machine learning models
- **Sensor Fusion**: Combine data from multiple sensors
- **Autonomous Systems**: Control robots and drones

## Next Steps

- [Agent Management](agent-management.md): Learn how to manage agents
- [Resource Scheduling](resource-scheduling.md): Understand resource allocation
- [IPC Mechanisms](ipc-mechanisms.md): Explore communication options
- [System Monitoring](system-monitoring.md): Learn about health checks and metrics
