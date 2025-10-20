# Phase 2: NeuroKernel Layer (Agent Kernel & Scheduling)

## Overview

Phase 2 develops the NeuroKernel - a lightweight kernel process manager for NIS agents, implementing shared memory, resource scheduling, hardware abstraction, and high-performance IPC.

## Goals

1. Create lightweight kernel process manager for NIS agents
2. Implement shared memory and resource scheduling
3. Develop NeuroHAL for hardware I/O (sensors, cameras, actuators)
4. Replace Redis/Kafka with ZeroMQ or shared memory queues
5. Enable multi-agent execution with resource isolation

## Languages & Technologies

- **Rust**: Core kernel implementation
- **C++**: Hardware abstraction layer (HAL)
- **ZeroMQ**: High-performance messaging
- **Shared Memory**: Zero-copy IPC
- **systemd**: Process supervision

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    NeuroKernel                          │
├─────────────────────────────────────────────────────────┤
│  Agent Process Manager (Rust)                           │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │  Scheduler   │   Resource   │  Lifecycle   │        │
│  │              │   Manager    │   Manager    │        │
│  └──────────────┴──────────────┴──────────────┘        │
├─────────────────────────────────────────────────────────┤
│  NeuroHAL (C++/Rust)                                    │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │  Sensor I/O  │  Camera I/F  │  Actuator    │        │
│  │              │              │  Control     │        │
│  └──────────────┴──────────────┴──────────────┘        │
├─────────────────────────────────────────────────────────┤
│  IPC Layer (ZeroMQ + Shared Memory)                     │
│  ┌──────────────┬──────────────┬──────────────┐        │
│  │   Pub/Sub    │  Req/Reply   │   Shared     │        │
│  │   Patterns   │   Patterns   │   Memory     │        │
│  └──────────────┴──────────────┴──────────────┘        │
└─────────────────────────────────────────────────────────┘
```

## Components

### 1. Agent Process Manager

**File**: `src/agent_manager.rs`

Responsibilities:
- Agent lifecycle management (spawn, monitor, terminate)
- Resource allocation (CPU, memory, GPU)
- Process isolation and sandboxing
- Health monitoring and auto-restart

Key Features:
- Multi-agent concurrent execution
- Resource quotas and limits
- Priority-based scheduling
- Graceful shutdown handling

### 2. Resource Scheduler

**File**: `src/scheduler.rs`

Responsibilities:
- Fair resource distribution
- Priority queuing
- Load balancing
- Deadline scheduling

Algorithms:
- Round-robin for fairness
- Priority-based for critical agents
- Deadline-aware for real-time tasks
- Adaptive based on load

### 3. NeuroHAL (Hardware Abstraction Layer)

**Files**: `hal/sensor_hal.cpp`, `hal/camera_hal.cpp`, `hal/actuator_hal.cpp`

Interfaces:
- **Sensors**: IMU, GPS, LIDAR, sonar, temperature, etc.
- **Cameras**: V4L2, CSI, USB cameras
- **Actuators**: Motors, servos, PWM control
- **GPIO**: Digital I/O, interrupts

Abstractions:
- Unified API across hardware platforms
- Hot-plug detection
- Error handling and recovery
- Performance optimization

### 4. IPC Layer

**Files**: `src/ipc/zeromq.rs`, `src/ipc/shared_memory.rs`

Patterns:
- **Pub/Sub**: Event broadcasting
- **Req/Reply**: Request-response
- **Push/Pull**: Pipeline processing
- **Shared Memory**: Zero-copy large data

Features:
- High throughput (>1M msg/sec)
- Low latency (<1ms)
- Reliable delivery
- Message serialization (ProtoBuf/MessagePack)

## Directory Structure

```
phase2-neurokernel/
├── Cargo.toml                    # Rust project manifest
├── src/
│   ├── main.rs                   # Entry point
│   ├── agent_manager.rs          # Agent process manager
│   ├── scheduler.rs              # Resource scheduler
│   ├── config.rs                 # Configuration
│   ├── monitoring.rs             # Health monitoring
│   └── ipc/
│       ├── mod.rs
│       ├── zeromq.rs             # ZeroMQ implementation
│       └── shared_memory.rs      # Shared memory IPC
├── hal/
│   ├── CMakeLists.txt            # C++ build config
│   ├── neurohal.h                # HAL interface
│   ├── sensor_hal.cpp            # Sensor interface
│   ├── camera_hal.cpp            # Camera interface
│   └── actuator_hal.cpp          # Actuator control
├── tests/
│   ├── integration_tests.rs
│   └── performance_tests.rs
├── examples/
│   ├── simple_agent.rs
│   └── multi_agent.rs
└── docs/
    ├── architecture.md
    └── api_reference.md
```

## Implementation Steps

### Week 9-10: Core Kernel
- [ ] Set up Rust project structure
- [ ] Implement agent process manager
- [ ] Create configuration system
- [ ] Add logging and monitoring

### Week 11-12: Scheduling
- [ ] Implement resource scheduler
- [ ] Add priority queuing
- [ ] Implement resource limits
- [ ] Add CPU/memory quotas

### Week 13-14: NeuroHAL
- [ ] Design HAL interface
- [ ] Implement sensor interfaces
- [ ] Add camera support (V4L2)
- [ ] Create actuator control

### Week 15-16: IPC Layer
- [ ] Integrate ZeroMQ
- [ ] Implement shared memory
- [ ] Add message serialization
- [ ] Performance optimization

## Key APIs

### Agent Management

```rust
// Spawn a new agent
let agent_id = neurokernel.spawn_agent(AgentConfig {
    name: "vision_agent",
    binary: "/usr/lib/nis_protocol/vision.py",
    resources: ResourceLimits {
        max_memory: 512 * 1024 * 1024,  // 512MB
        max_cpu: 50,  // 50% CPU
        priority: Priority::High,
    },
})?;

// Monitor agent
let status = neurokernel.get_agent_status(agent_id)?;

// Stop agent
neurokernel.stop_agent(agent_id)?;
```

### IPC Communication

```rust
// Publish event
ipc.publish("vision/objects", &object_detection_result)?;

// Subscribe to events
ipc.subscribe("vision/objects", |msg| {
    // Handle message
})?;

// Request-reply
let response = ipc.request("memory/query", &query)?;
```

### Hardware Access

```rust
// Read sensor
let imu_data = neurohal.read_sensor("imu0")?;

// Capture frame
let frame = neurohal.capture_frame("camera0")?;

// Control actuator
neurohal.set_motor_speed("motor0", 0.5)?;
```

## Performance Targets

| Metric | Target |
|--------|--------|
| Agent Spawn Time | < 100ms |
| IPC Latency | < 1ms |
| IPC Throughput | > 1M msg/sec |
| Shared Memory | Zero-copy |
| CPU Overhead | < 5% |
| Memory Overhead | < 50MB |
| Max Concurrent Agents | 100+ |

## Testing Strategy

### Unit Tests
- Individual component testing
- Mock hardware interfaces
- Resource limit validation

### Integration Tests
- Multi-agent scenarios
- IPC communication
- Hardware interaction

### Performance Tests
- Latency measurements
- Throughput benchmarks
- Resource usage profiling

### Stress Tests
- Maximum agent count
- Heavy IPC load
- Resource exhaustion

## Deliverables

1. **neurokernel** - Binary executable
2. **libneurohal.so** - Hardware abstraction library
3. **agent_scheduler.rs** - Scheduler implementation
4. **ipc_layer.rs** - IPC implementation
5. **API documentation** - Complete API reference
6. **Test suite** - Comprehensive tests
7. **Performance report** - Benchmark results

## Timeline

**Duration**: 8 weeks (Weeks 9-16)

- Weeks 9-10: Core kernel development
- Weeks 11-12: Scheduler implementation
- Weeks 13-14: NeuroHAL development
- Weeks 15-16: IPC layer and optimization

## Dependencies

### Rust Crates
- `tokio` - Async runtime
- `zmq` - ZeroMQ bindings
- `serde` - Serialization
- `tracing` - Logging
- `anyhow` - Error handling

### System Libraries
- `libzmq` - ZeroMQ library
- `protobuf` - Message serialization
- `v4l2` - Video4Linux2
- `libudev` - Device management

## Next Steps

Once Phase 2 is complete, proceed to Phase 3: Full NeuroLinux System integration with CLI tools and networking.
