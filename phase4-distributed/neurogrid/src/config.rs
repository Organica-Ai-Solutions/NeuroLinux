use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, fs, path::Path};
use tracing::{debug, error, info, warn};

/// Configuration for NeuroGrid
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Config {
    /// Node configuration
    pub node: NodeConfig,
    
    /// Mesh network configuration
    pub mesh: MeshConfig,
    
    /// DHT configuration
    pub dht: DhtConfig,
    
    /// Consensus configuration
    pub consensus: ConsensusConfig,
}

/// Node configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct NodeConfig {
    /// Node ID
    #[serde(default = "default_node_id")]
    pub id: String,
    
    /// Listen address
    #[serde(default = "default_listen_address")]
    pub listen_address: String,
    
    /// Bootstrap peers
    #[serde(default)]
    pub bootstrap_peers: Vec<String>,
    
    /// Node capabilities
    #[serde(default)]
    pub capabilities: Vec<String>,
}

/// Mesh network configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MeshConfig {
    /// Enable mDNS discovery
    #[serde(default = "default_true")]
    pub mdns_enabled: bool,
    
    /// Topics to subscribe to
    #[serde(default)]
    pub topics: Vec<String>,
    
    /// Gossipsub heartbeat interval in seconds
    #[serde(default = "default_heartbeat_interval")]
    pub heartbeat_interval: u64,
}

/// DHT configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct DhtConfig {
    /// Enable DHT
    #[serde(default = "default_true")]
    pub enabled: bool,
    
    /// Query timeout in seconds
    #[serde(default = "default_query_timeout")]
    pub query_timeout: u64,
    
    /// Replication factor
    #[serde(default = "default_replication_factor")]
    pub replication_factor: u32,
}

/// Consensus configuration
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConsensusConfig {
    /// Enable consensus
    #[serde(default = "default_true")]
    pub enabled: bool,
    
    /// Consensus algorithm
    #[serde(default = "default_consensus_algorithm")]
    pub algorithm: String,
    
    /// Election timeout in milliseconds
    #[serde(default = "default_election_timeout")]
    pub election_timeout: u64,
    
    /// Heartbeat interval in milliseconds
    #[serde(default = "default_consensus_heartbeat_interval")]
    pub heartbeat_interval: u64,
}

// Default functions
fn default_node_id() -> String {
    use rand::{thread_rng, Rng};
    let mut rng = thread_rng();
    format!("node-{:016x}", rng.gen::<u64>())
}

fn default_listen_address() -> String {
    "0.0.0.0:5100".to_string()
}

fn default_true() -> bool {
    true
}

fn default_heartbeat_interval() -> u64 {
    5
}

fn default_query_timeout() -> u64 {
    60
}

fn default_replication_factor() -> u32 {
    3
}

fn default_consensus_algorithm() -> String {
    "raft".to_string()
}

fn default_election_timeout() -> u64 {
    1000
}

fn default_consensus_heartbeat_interval() -> u64 {
    300
}

impl Default for Config {
    fn default() -> Self {
        Self {
            node: NodeConfig {
                id: default_node_id(),
                listen_address: default_listen_address(),
                bootstrap_peers: vec![],
                capabilities: vec![],
            },
            mesh: MeshConfig {
                mdns_enabled: default_true(),
                topics: vec![],
                heartbeat_interval: default_heartbeat_interval(),
            },
            dht: DhtConfig {
                enabled: default_true(),
                query_timeout: default_query_timeout(),
                replication_factor: default_replication_factor(),
            },
            consensus: ConsensusConfig {
                enabled: default_true(),
                algorithm: default_consensus_algorithm(),
                election_timeout: default_election_timeout(),
                heartbeat_interval: default_consensus_heartbeat_interval(),
            },
        }
    }
}

impl Config {
    /// Load configuration from a file
    pub fn load<P: AsRef<Path>>(path: P) -> Result<Self> {
        let content = fs::read_to_string(path)?;
        let config = toml::from_str(&content)?;
        Ok(config)
    }
    
    /// Save configuration to a file
    pub fn save<P: AsRef<Path>>(&self, path: P) -> Result<()> {
        let content = toml::to_string_pretty(self)?;
        fs::write(path, content)?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::tempdir;
    
    #[test]
    fn test_default_config() {
        let config = Config::default();
        assert!(config.mesh.mdns_enabled);
        assert_eq!(config.consensus.algorithm, "raft");
    }
    
    #[test]
    fn test_save_load_config() {
        let dir = tempdir().unwrap();
        let file_path = dir.path().join("config.toml");
        
        let config = Config::default();
        config.save(&file_path).unwrap();
        
        let loaded_config = Config::load(&file_path).unwrap();
        assert_eq!(loaded_config.mesh.heartbeat_interval, config.mesh.heartbeat_interval);
    }
}
