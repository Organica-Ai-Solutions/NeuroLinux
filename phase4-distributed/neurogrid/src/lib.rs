/*!
# NeuroGrid

NeuroGrid is the distributed communication layer for NeuroLinux, enabling:

- Device mesh networking
- Distributed agent execution
- Workload distribution
- Consensus algorithms
- Fault tolerance

## Architecture

NeuroGrid provides a peer-to-peer mesh network for NeuroLinux devices to:

1. Discover each other using mDNS
2. Form a resilient mesh network
3. Coordinate distributed processing
4. Share knowledge and resources
5. Maintain consensus on distributed state

## Core Components

- **Protocol**: Low-level networking and communication primitives
- **Coordination**: High-level distributed coordination mechanisms
- **Service**: Service discovery and registration
*/

pub mod config;
pub mod node;
pub mod protocol;
pub mod service;

// Re-exports
pub use config::Config;
pub use node::Node;
pub use protocol::{mesh, consensus, dht};

/// NeuroGrid version
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Error type for NeuroGrid
pub type Result<T> = std::result::Result<T, Error>;

/// Error enum for NeuroGrid
#[derive(thiserror::Error, Debug)]
pub enum Error {
    #[error("Network error: {0}")]
    Network(String),
    
    #[error("Protocol error: {0}")]
    Protocol(String),
    
    #[error("Consensus error: {0}")]
    Consensus(String),
    
    #[error("Configuration error: {0}")]
    Config(String),
    
    #[error("I/O error: {0}")]
    Io(#[from] std::io::Error),
    
    #[error("Other error: {0}")]
    Other(String),
}

/// Initialize the NeuroGrid library
pub fn init() -> Result<()> {
    // Initialize logging, configuration, etc.
    Ok(())
}
