# NeuroLinux API Reference

This document provides a comprehensive reference for all APIs in the NeuroLinux system.

## Table of Contents

1. [Phase 0: NIS Protocol Bridge](#phase-0-nis-protocol-bridge)
2. [Phase 2: NeuroKernel](#phase-2-neurokernel)
3. [Phase 3: System Layer](#phase-3-system-layer)
4. [Phase 4: Distributed Components](#phase-4-distributed-components)

## Phase 0: NIS Protocol Bridge

### ZeroMQHandler

High-performance messaging interface using ZeroMQ.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `__init__` | `context: Optional[zmq.asyncio.Context]` | `None` | Initialize ZeroMQ handler |
| `create_publisher` | `topic: str, port: int = 5555` | `zmq.Socket` | Create a publisher socket for a topic |
| `create_subscriber` | `topic: str, address: str = "tcp://localhost:5555"` | `zmq.Socket` | Create a subscriber socket for a topic |
| `publish` | `topic: str, data: Dict[str, Any]` | `None` | Publish message to topic |
| `subscribe` | `topic: str, callback` | `None` | Subscribe to topic with callback |
| `close` | None | `None` | Close all sockets |

### ServiceOrchestrator

Manages NIS services with lifecycle management.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `start_service` | `service_name: str, config: Optional[Dict] = None` | `bool` | Start a NIS service |
| `stop_service` | `service_name: str, force: bool = False` | `bool` | Stop a NIS service |
| `restart_service` | `service_name: str` | `bool` | Restart a service |
| `get_service_status` | `service_name: str` | `Optional[ServiceInfo]` | Get status of a service |
| `list_services` | None | `Dict[str, ServiceInfo]` | List all services |
| `health_check` | `service_name: str` | `bool` | Perform health check on service |
| `get_metrics` | None | `ServiceMetrics` | Get overall metrics |

### EnhancedNISBridge

Main bridge layer between NIS Protocol and NeuroLinux.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `__init__` | `use_zeromq: bool = True, auto_restart: bool = True` | `None` | Initialize the bridge |
| `initialize` | None | `None` | Initialize the bridge layer |
| `start_all_services` | `services: List[str]` | `None` | Start all specified services |
| `publish_event` | `topic: str, data: Dict[str, Any]` | `None` | Publish event through ZeroMQ or fallback |
| `monitor_services` | `interval: float = 5.0` | `None` | Continuously monitor service health |
| `shutdown` | None | `None` | Shutdown the bridge layer |

## Phase 2: NeuroKernel

### AgentManager

Manages agent processes in the NeuroKernel.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `new` | None | `(AgentManager, mpsc::Receiver<AgentEvent>)` | Create a new agent manager |
| `register` | `config: AgentConfig` | `Result<()>` | Register an agent |
| `start` | `name: &str` | `Result<u32>` | Start an agent |
| `stop` | `name: &str` | `Result<()>` | Stop an agent |
| `restart` | `name: &str` | `Result<u32>` | Restart an agent |
| `get_status` | `name: &str` | `Result<AgentStatus>` | Get agent status |
| `list` | None | `Vec<AgentInfo>` | List all agents |
| `shutdown` | None | `Result<()>` | Shutdown all agents |

### Scheduler

Resource scheduler for agents.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `new` | `total_cpu_limit: f32, total_memory_limit: u64` | `Scheduler` | Create a new scheduler |
| `allocate` | `agent_id: &str, config: &ResourceRequest` | `Result<ResourceAllocation>` | Allocate resources |
| `deallocate` | `agent_id: &str` | `Result<()>` | Deallocate resources |
| `update` | `agent_id: &str, usage: &ResourceUsage` | `Result<()>` | Update resource usage |
| `get_allocation` | `agent_id: &str` | `Result<ResourceAllocation>` | Get resource allocation |

### NeuroHAL

Hardware abstraction layer.

#### Methods

| Method | Parameters | Return Type | Description |
|--------|------------|-------------|-------------|
| `init` | None | `Result<NeuroHAL>` | Initialize the HAL |
| `shutdown` | None | `Result<()>` | Shutdown the HAL |
| `get_device_count` | `device_type: neurohal_device_type_t` | `Result<u32>` | Get device count |
| `get_device_info` | `device_type: neurohal_device_type_t, index: u32` | `Result<neurohal_device_info_t>` | Get device info |
| `read_sensor` | `sensor_id: u32` | `Result<neurohal_sensor_data_t>` | Read sensor data |
| `capture_frame` | `camera_id: u32` | `Result<neurohal_frame_t>` | Capture camera frame |
| `set_actuator` | `actuator_id: u32, value: f32` | `Result<()>` | Set actuator value |

## Phase 3: System Layer

### First Contact Protocol

Security and authentication system.

#### Commands

| Command | Parameters | Description |
|---------|------------|-------------|
| `init` | None | Initialize security system |
| `shutdown` | None | Shutdown security system |
| `keygen` | `--output <PATH>` | Generate device keys |
| `verify` | None | Verify boot integrity |
| `status` | None | Show security status |

### neuroctl

Command-line utility for system management.

#### Commands

| Command | Parameters | Description |
|---------|------------|-------------|
| `agent list` | None | List all agents |
| `agent start` | `<NAME>` | Start an agent |
| `agent stop` | `<NAME>` | Stop an agent |
| `agent restart` | `<NAME>` | Restart an agent |
| `agent status` | `<NAME>` | Show agent status |
| `agent logs` | `<NAME>` | Show agent logs |
| `system status` | None | Show system status |
| `system resources` | None | Show resource usage |
| `system health` | None | Run health checks |
| `system version` | None | Show version info |
| `system monitor` | None | Monitor system in real-time |
| `config get` | `<KEY>` | Get config value |
| `config set` | `<KEY> <VALUE>` | Set config value |
| `config show` | None | Show all config |
| `config validate` | `<FILE>` | Validate config file |
| `config edit` | None | Edit config in editor |

## Phase 4: Distributed Components

### NeuroGrid API

Distributed communication system.

#### Endpoints

| Endpoint | Method | Parameters | Description |
|----------|--------|------------|-------------|
| `/api/nodes` | GET | None | List all nodes |
| `/api/nodes/{id}` | GET | `id` | Get node info |
| `/api/nodes/{id}/status` | GET | `id` | Get node status |
| `/api/nodes/{id}/connect` | POST | `id, peer` | Connect to peer |
| `/api/topics` | GET | None | List all topics |
| `/api/topics/{name}` | GET | `name` | Get topic info |
| `/api/topics/{name}/publish` | POST | `name, message` | Publish to topic |
| `/api/topics/{name}/subscribe` | POST | `name` | Subscribe to topic |
| `/api/dht/keys` | GET | None | List all DHT keys |
| `/api/dht/keys/{key}` | GET | `key` | Get DHT value |
| `/api/dht/keys/{key}` | PUT | `key, value` | Store DHT value |

### NeuroHub API

Cloud controller for NeuroLinux.

#### Endpoints

| Endpoint | Method | Parameters | Description |
|----------|--------|------------|-------------|
| `/api/devices` | GET | None | List all devices |
| `/api/devices` | POST | `id, name, device_type` | Register device |
| `/api/devices/{id}` | GET | `id` | Get device info |
| `/api/devices/{id}` | PUT | `id, status` | Update device |
| `/api/devices/{id}/command` | POST | `id, command, args` | Send command |
| `/api/models` | GET | None | List all models |
| `/api/models/{id}` | GET | `id` | Get model info |
| `/api/updates` | GET | None | List all updates |
| `/api/updates/{id}` | GET | `id` | Get update info |
| `/api/updates/{id}/deploy` | POST | `id, devices` | Deploy update |
| `/api/monitoring/metrics` | GET | None | Get system metrics |
| `/api/monitoring/alerts` | GET | None | Get system alerts |
| `/api/federation/peers` | GET | None | List federation peers |

### NeuroStore API

Package registry for NeuroLinux.

#### Endpoints

| Endpoint | Method | Parameters | Description |
|----------|--------|------------|-------------|
| `/api/v1/packages` | GET | None | List all packages |
| `/api/v1/packages` | POST | `name, version, description` | Create package |
| `/api/v1/packages/{name}` | GET | `name` | Get package info |
| `/api/v1/packages/{name}/versions` | GET | `name` | List versions |
| `/api/v1/packages/{name}/{version}` | GET | `name, version` | Get version |
| `/api/v1/packages/{name}/{version}` | PUT | `name, version, file` | Upload package |
| `/api/v1/packages/{name}/{version}/download` | GET | `name, version` | Download package |
| `/api/v1/packages/{name}/{version}/scan` | POST | `name, version` | Scan package |
| `/api/v1/search` | GET | `q` | Search packages |
| `/api/v1/security/scans` | GET | None | List security scans |
| `/api/v1/security/vulnerabilities` | GET | None | List vulnerabilities |
