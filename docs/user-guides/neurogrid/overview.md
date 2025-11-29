# NeuroGrid Overview

NeuroGrid is the distributed communication system of NeuroLinux. It provides peer-to-peer networking, distributed data storage, consensus algorithms, and resource coordination capabilities.

## What is NeuroGrid?

NeuroGrid is a Rust-based distributed communication layer that enables NeuroLinux nodes to form a resilient mesh network. It provides the foundation for distributed computing across edge devices and cloud servers.

Key features include:
- **Mesh Networking**: Peer-to-peer communication using libp2p
- **Distributed Hash Table (DHT)**: Decentralized key-value store using Kademlia
- **Consensus Algorithm**: Agreement protocols using Raft
- **Resource Coordination**: Distributed workload management

## Architecture

NeuroGrid follows a layered architecture:

1. **Transport Layer**: Handles low-level networking (TCP, UDP, WebSockets)
2. **Protocol Layer**: Implements mesh networking protocols (libp2p)
3. **Service Layer**: Provides DHT, consensus, and coordination services
4. **API Layer**: Exposes functionality to other NeuroLinux components

![NeuroGrid Architecture](../../images/neurogrid-architecture.png)

## Components

### Mesh Network

The mesh network component enables peer-to-peer communication between nodes. It provides:

- **Node Discovery**: Finding other nodes in the network
- **Connection Management**: Establishing and maintaining connections
- **NAT Traversal**: Connecting nodes behind firewalls
- **Message Routing**: Delivering messages across the network

### Distributed Hash Table (DHT)

The DHT component provides a decentralized key-value store. It enables:

- **Data Storage**: Storing and retrieving data across the network
- **Service Discovery**: Finding services provided by nodes
- **Content Addressing**: Locating content by its hash
- **Replication**: Ensuring data availability through redundancy

### Consensus

The consensus component ensures agreement among distributed nodes. It provides:

- **Leader Election**: Selecting a coordinator node
- **Log Replication**: Ensuring consistent state
- **Safety Guarantees**: Preventing inconsistencies
- **Fault Tolerance**: Handling node failures

### Resource Coordination

The resource coordination component manages distributed resources. It handles:

- **Workload Distribution**: Assigning tasks to nodes
- **Resource Allocation**: Managing CPU, memory, and network resources
- **Task Scheduling**: Determining execution order
- **Failure Recovery**: Handling node and task failures

## API

NeuroGrid provides both a Rust API and a REST API:

### Rust API

```rust
use neurogrid::{Node, Config};

// Create a node with default configuration
let config = Config::default();
let node = Node::new(config)?;

// Start the node
node.start().await?;

// Store data in the DHT
node.dht().put("key", "value").await?;

// Retrieve data from the DHT
let value = node.dht().get("key").await?;

// Participate in consensus
node.consensus().propose("topic", "value").await?;
```

### REST API

```
# Get node status
GET /api/status

# Store data in the DHT
PUT /api/dht/:key
Content-Type: application/json
{ "value": "example" }

# Retrieve data from the DHT
GET /api/dht/:key

# Propose a value for consensus
POST /api/consensus/:topic
Content-Type: application/json
{ "value": "example" }
```

## Configuration

NeuroGrid is configured through a TOML file:

```toml
[node]
id = "node1"
listen_addr = "0.0.0.0"
listen_port = 4001
bootstrap_peers = ["/ip4/192.168.1.100/tcp/4001/p2p/QmYyQSo1c1Ym7orWxLYvCrM2EmxFTANf8wXmmE7DWjhx5N"]

[mesh]
enable = true
protocol = "libp2p"
mdns_discovery = true
kad_discovery = true

[dht]
enable = true
algorithm = "kademlia"
replication_factor = 3

[consensus]
enable = true
algorithm = "raft"
timeout_ms = 5000

[api]
enable = true
listen_addr = "0.0.0.0"
listen_port = 8001
```

## Use Cases

NeuroGrid enables various distributed scenarios:

- **Edge Computing**: Distribute workloads across edge devices
- **Data Synchronization**: Keep data consistent across nodes
- **Service Discovery**: Find services provided by nodes
- **Fault Tolerance**: Continue operation despite node failures
- **Scalability**: Add nodes to increase capacity

## Integration with Other Components

NeuroGrid integrates with other NeuroLinux components:

- **NeuroKernel**: Provides distributed capabilities to the core system
- **NeuroHub**: Enables cloud management of distributed nodes
- **NeuroStore**: Facilitates distributed package management
- **NIS Protocol**: Enables distributed AI capabilities

## Next Steps

- [Mesh Networking](mesh-networking.md): Learn about peer-to-peer communication
- [Distributed Hash Table](dht.md): Explore decentralized data storage
- [Consensus Algorithms](consensus.md): Understand distributed agreement
- [Resource Coordination](resource-coordination.md): Learn about workload management
