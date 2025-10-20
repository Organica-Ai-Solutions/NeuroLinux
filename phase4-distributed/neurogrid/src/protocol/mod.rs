/*!
# NeuroGrid Protocol

This module contains the core networking protocols for NeuroGrid:

- **Mesh**: Peer-to-peer mesh networking using libp2p and gossipsub
- **Consensus**: Distributed consensus using Raft
- **DHT**: Distributed Hash Table using Kademlia

These protocols work together to provide a resilient distributed communication
layer for NeuroLinux devices.
*/

pub mod consensus;
pub mod dht;
pub mod mesh;

// Re-exports
pub use consensus::ConsensusProtocol;
pub use dht::DhtProtocol;
pub use mesh::MeshNetwork;
