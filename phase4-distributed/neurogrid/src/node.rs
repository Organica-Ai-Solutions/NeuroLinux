use anyhow::Result;
use libp2p::PeerId;
use std::collections::HashMap;
use tokio::sync::{mpsc, oneshot};
use tracing::{debug, error, info, warn};

use crate::protocol::{
    consensus::ConsensusProtocol,
    dht::DhtProtocol,
    mesh::{MeshMessage, MeshNetwork},
};

/// Node command
#[derive(Debug)]
pub enum NodeCommand {
    /// Join the network
    Join {
        peer_address: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Leave the network
    Leave {
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Publish a message
    Publish {
        topic: String,
        message: MeshMessage,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Subscribe to a topic
    Subscribe {
        topic: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Unsubscribe from a topic
    Unsubscribe {
        topic: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Get the list of peers
    GetPeers {
        respond_to: oneshot::Sender<Result<Vec<String>>>,
    },
    
    /// Store a value in the DHT
    Store {
        key: String,
        value: Vec<u8>,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Retrieve a value from the DHT
    Retrieve {
        key: String,
        respond_to: oneshot::Sender<Result<Option<Vec<u8>>>>,
    },
    
    /// Propose a value to the consensus protocol
    Propose {
        key: String,
        value: Vec<u8>,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Read a value from the consensus protocol
    Read {
        key: String,
        respond_to: oneshot::Sender<Result<Option<Vec<u8>>>>,
    },
}

/// NeuroGrid node
pub struct Node {
    node_id: String,
    command_sender: mpsc::Sender<NodeCommand>,
    mesh: Option<MeshNetwork>,
    dht: Option<DhtProtocol>,
    consensus: Option<ConsensusProtocol>,
}

impl Node {
    /// Create a new node
    pub fn new(node_id: String, listen_address: String) -> Result<Self> {
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        
        // Clone the node ID and command sender for the returned struct
        let ret_node_id = node_id.clone();
        let ret_command_sender = command_sender.clone();
        
        // Spawn the node task
        tokio::spawn(async move {
            // Create the mesh network
            let mesh = match MeshNetwork::new(&listen_address).await {
                Ok(m) => {
                    info!("Mesh network created successfully");
                    Some(m)
                }
                Err(e) => {
                    error!("Failed to create mesh network: {}", e);
                    None
                }
            };
            
            // Create the DHT protocol
            let dht = if let Some(mesh) = &mesh {
                match DhtProtocol::new(*mesh.local_peer_id()).await {
                    Ok(d) => {
                        info!("DHT protocol created successfully");
                        Some(d)
                    }
                    Err(e) => {
                        error!("Failed to create DHT protocol: {}", e);
                        None
                    }
                }
            } else {
                None
            };
            
            // Create the consensus protocol
            let consensus = match ConsensusProtocol::new(1, HashMap::new()) {
                Ok(c) => {
                    info!("Consensus protocol created successfully");
                    Some(c)
                }
                Err(e) => {
                    error!("Failed to create consensus protocol: {}", e);
                    None
                }
            };
            
            // Start the consensus protocol if it was created successfully
            if let Some(consensus) = consensus.clone() {
                tokio::spawn(async move {
                    if let Err(e) = consensus.start().await {
                        error!("Consensus protocol failed: {}", e);
                    }
                });
            }
            
            // Process commands
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    NodeCommand::Join { peer_address, respond_to } => {
                        if let Some(mesh) = &mesh {
                            match mesh.connect_peer(&peer_address).await {
                                Ok(_) => {
                                    info!("Connected to peer: {}", peer_address);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to connect to peer: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to connect to peer: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Mesh network not available")));
                        }
                    }
                    NodeCommand::Leave { respond_to } => {
                        // In a real implementation, this would gracefully leave the network
                        // For now, we just simulate success
                        let _ = respond_to.send(Ok(()));
                    }
                    NodeCommand::Publish { topic, message, respond_to } => {
                        if let Some(mesh) = &mesh {
                            match mesh.publish(&topic, message).await {
                                Ok(_) => {
                                    debug!("Published message to topic: {}", topic);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to publish message: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to publish message: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Mesh network not available")));
                        }
                    }
                    NodeCommand::Subscribe { topic, respond_to } => {
                        if let Some(mesh) = &mesh {
                            match mesh.subscribe(&topic).await {
                                Ok(_) => {
                                    info!("Subscribed to topic: {}", topic);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to subscribe to topic: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to subscribe to topic: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Mesh network not available")));
                        }
                    }
                    NodeCommand::Unsubscribe { topic, respond_to } => {
                        if let Some(mesh) = &mesh {
                            match mesh.unsubscribe(&topic).await {
                                Ok(_) => {
                                    info!("Unsubscribed from topic: {}", topic);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to unsubscribe from topic: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to unsubscribe from topic: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Mesh network not available")));
                        }
                    }
                    NodeCommand::GetPeers { respond_to } => {
                        if let Some(mesh) = &mesh {
                            match mesh.get_peers().await {
                                Ok(peers) => {
                                    let peer_strings = peers.into_iter().map(|p| p.to_string()).collect();
                                    let _ = respond_to.send(Ok(peer_strings));
                                }
                                Err(e) => {
                                    error!("Failed to get peers: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to get peers: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Mesh network not available")));
                        }
                    }
                    NodeCommand::Store { key, value, respond_to } => {
                        if let Some(dht) = &dht {
                            match dht.put(&key, &value).await {
                                Ok(_) => {
                                    debug!("Stored value for key: {}", key);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to store value: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to store value: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("DHT not available")));
                        }
                    }
                    NodeCommand::Retrieve { key, respond_to } => {
                        if let Some(dht) = &dht {
                            match dht.get(&key).await {
                                Ok(value) => {
                                    debug!("Retrieved value for key: {}", key);
                                    let _ = respond_to.send(Ok(value));
                                }
                                Err(e) => {
                                    error!("Failed to retrieve value: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to retrieve value: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("DHT not available")));
                        }
                    }
                    NodeCommand::Propose { key, value, respond_to } => {
                        if let Some(consensus) = &consensus {
                            match consensus.propose(&key, &value).await {
                                Ok(_) => {
                                    debug!("Proposed value for key: {}", key);
                                    let _ = respond_to.send(Ok(()));
                                }
                                Err(e) => {
                                    error!("Failed to propose value: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to propose value: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Consensus protocol not available")));
                        }
                    }
                    NodeCommand::Read { key, respond_to } => {
                        if let Some(consensus) = &consensus {
                            match consensus.read(&key).await {
                                Ok(value) => {
                                    debug!("Read value for key: {}", key);
                                    let _ = respond_to.send(Ok(value));
                                }
                                Err(e) => {
                                    error!("Failed to read value: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to read value: {}", e)));
                                }
                            }
                        } else {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Consensus protocol not available")));
                        }
                    }
                }
            }
        });
        
        Ok(Self {
            node_id: ret_node_id,
            command_sender: ret_command_sender,
            mesh: None,
            dht: None,
            consensus: None,
        })
    }
    
    /// Run the node
    pub async fn run(self) -> Result<()> {
        // In a real implementation, this would start the node's main loop
        // For now, we just simulate a running node by waiting forever
        let (tx, rx) = oneshot::channel::<()>();
        tokio::select! {
            _ = rx => {
                info!("Node stopped");
            }
        }
        
        Ok(())
    }
    
    /// Join the network
    pub async fn join(&self, peer_address: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Join {
                peer_address: peer_address.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Leave the network
    pub async fn leave(&self) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Leave {
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Publish a message
    pub async fn publish(&self, topic: &str, message: MeshMessage) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Publish {
                topic: topic.to_string(),
                message,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Subscribe to a topic
    pub async fn subscribe(&self, topic: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Subscribe {
                topic: topic.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Unsubscribe from a topic
    pub async fn unsubscribe(&self, topic: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Unsubscribe {
                topic: topic.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get the list of peers
    pub async fn get_peers(&self) -> Result<Vec<String>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::GetPeers {
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Store a value in the DHT
    pub async fn store(&self, key: &str, value: &[u8]) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Store {
                key: key.to_string(),
                value: value.to_vec(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Retrieve a value from the DHT
    pub async fn retrieve(&self, key: &str) -> Result<Option<Vec<u8>>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Retrieve {
                key: key.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Propose a value to the consensus protocol
    pub async fn propose(&self, key: &str, value: &[u8]) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Propose {
                key: key.to_string(),
                value: value.to_vec(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Read a value from the consensus protocol
    pub async fn read(&self, key: &str) -> Result<Option<Vec<u8>>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(NodeCommand::Read {
                key: key.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    
    #[tokio::test]
    async fn test_node_creation() {
        let node = Node::new("test-node".to_string(), "127.0.0.1:0".to_string());
        assert!(node.is_ok());
    }
}
