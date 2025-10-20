use anyhow::Result;
use async_trait::async_trait;
use libp2p::{
    core::transport::Transport,
    gossipsub::{
        Gossipsub, GossipsubConfig, GossipsubEvent, IdentTopic,
        MessageAuthenticity, ValidationMode,
    },
    identity::Keypair,
    mdns::{Mdns, MdnsConfig, MdnsEvent},
    noise,
    swarm::{NetworkBehaviour, Swarm, SwarmBuilder, SwarmEvent},
    tcp::TokioTcpConfig,
    yamux, PeerId, Multiaddr,
};
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, time::Duration};
use tokio::sync::{mpsc, oneshot};
use tracing::{debug, error, info, warn};

/// Message types for mesh network
#[derive(Debug, Serialize, Deserialize, Clone)]
pub enum MeshMessage {
    /// Node joined the network
    NodeJoined {
        node_id: String,
        capabilities: Vec<String>,
    },
    
    /// Node left the network
    NodeLeft {
        node_id: String,
    },
    
    /// Resource announcement
    ResourceAnnounce {
        resource_id: String,
        node_id: String,
        resource_type: String,
        metadata: serde_json::Value,
    },
    
    /// Resource request
    ResourceRequest {
        request_id: String,
        resource_type: String,
        constraints: serde_json::Value,
    },
    
    /// Resource response
    ResourceResponse {
        request_id: String,
        resources: Vec<Resource>,
    },
    
    /// Custom application message
    Custom {
        message_type: String,
        payload: Vec<u8>,
    },
}

/// Resource description
#[derive(Debug, Serialize, Deserialize, Clone)]
pub struct Resource {
    pub id: String,
    pub node_id: String,
    pub resource_type: String,
    pub metadata: serde_json::Value,
    pub availability: f32,
}

/// Mesh network behavior
#[derive(NetworkBehaviour)]
#[behaviour(out_event = "MeshEvent")]
pub struct MeshBehaviour {
    gossipsub: Gossipsub,
    mdns: Mdns,
}

/// Events from the mesh network
#[derive(Debug)]
pub enum MeshEvent {
    Gossipsub(GossipsubEvent),
    Mdns(MdnsEvent),
}

impl From<GossipsubEvent> for MeshEvent {
    fn from(event: GossipsubEvent) -> Self {
        MeshEvent::Gossipsub(event)
    }
}

impl From<MdnsEvent> for MeshEvent {
    fn from(event: MdnsEvent) -> Self {
        MeshEvent::Mdns(event)
    }
}

/// Commands for the mesh network
#[derive(Debug)]
pub enum MeshCommand {
    /// Publish a message to the network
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
    
    /// Get list of peers
    GetPeers {
        respond_to: oneshot::Sender<Vec<PeerId>>,
    },
    
    /// Connect to a peer
    ConnectPeer {
        address: Multiaddr,
        respond_to: oneshot::Sender<Result<()>>,
    },
}

/// Mesh network manager
pub struct MeshNetwork {
    command_sender: mpsc::Sender<MeshCommand>,
    message_receiver: mpsc::Receiver<(String, MeshMessage)>,
    local_peer_id: PeerId,
}

impl MeshNetwork {
    /// Create a new mesh network
    pub async fn new(listen_address: &str) -> Result<Self> {
        // Create a random keypair for this node
        let local_key = Keypair::generate_ed25519();
        let local_peer_id = PeerId::from(local_key.public());
        info!("Local peer id: {}", local_peer_id);
        
        // Create a transport
        let noise_keys = noise::Keypair::<noise::X25519Spec>::new()
            .into_authentic(&local_key)?;
        
        let transport = TokioTcpConfig::new()
            .nodelay(true)
            .upgrade(libp2p::core::upgrade::Version::V1)
            .authenticate(noise::NoiseConfig::xx(noise_keys).into_authenticated())
            .multiplex(yamux::YamuxConfig::default())
            .boxed();
        
        // Create an mDNS service for peer discovery
        let mdns = Mdns::new(MdnsConfig::default()).await?;
        
        // Set up gossipsub
        let gossipsub_config = GossipsubConfig::default();
        let gossipsub = Gossipsub::new(
            MessageAuthenticity::Signed(local_key.clone()),
            gossipsub_config,
        )?;
        
        // Create a Swarm to manage peers and events
        let behaviour = MeshBehaviour {
            gossipsub,
            mdns,
        };
        
        let mut swarm = SwarmBuilder::new(transport, behaviour, local_peer_id.clone())
            .executor(Box::new(|fut| {
                tokio::spawn(fut);
            }))
            .build();
        
        // Listen on the specified address
        let addr: Multiaddr = listen_address.parse()?;
        swarm.listen_on(addr)?;
        
        // Create channels for communication
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        let (message_sender, message_receiver) = mpsc::channel(32);
        
        // Spawn the network task
        tokio::spawn(async move {
            loop {
                tokio::select! {
                    event = swarm.select_next_some() => {
                        match event {
                            SwarmEvent::NewListenAddr { address, .. } => {
                                info!("Listening on {}", address);
                            }
                            SwarmEvent::Behaviour(MeshEvent::Mdns(MdnsEvent::Discovered(list))) => {
                                for (peer_id, addr) in list {
                                    info!("mDNS discovered peer: {peer_id} at {addr}");
                                    swarm.behaviour_mut().gossipsub.add_explicit_peer(&peer_id);
                                }
                            }
                            SwarmEvent::Behaviour(MeshEvent::Mdns(MdnsEvent::Expired(list))) => {
                                for (peer_id, addr) in list {
                                    info!("mDNS expired peer: {peer_id} at {addr}");
                                    swarm.behaviour_mut().gossipsub.remove_explicit_peer(&peer_id);
                                }
                            }
                            SwarmEvent::Behaviour(MeshEvent::Gossipsub(GossipsubEvent::Message {
                                propagation_source: peer_id,
                                message_id,
                                message,
                            })) => {
                                debug!("Received gossipsub message from {peer_id}: {message_id}");
                                
                                // Try to deserialize the message
                                match serde_json::from_slice::<MeshMessage>(&message.data) {
                                    Ok(msg) => {
                                        if let Err(e) = message_sender.send((message.topic.to_string(), msg)).await {
                                            error!("Failed to forward message: {}", e);
                                        }
                                    }
                                    Err(e) => {
                                        error!("Failed to deserialize message: {}", e);
                                    }
                                }
                            }
                            _ => {}
                        }
                    }
                    cmd = command_receiver.recv() => {
                        match cmd {
                            Some(MeshCommand::Publish { topic, message, respond_to }) => {
                                let topic = IdentTopic::new(topic);
                                match serde_json::to_vec(&message) {
                                    Ok(data) => {
                                        match swarm.behaviour_mut().gossipsub.publish(topic, data) {
                                            Ok(_) => {
                                                let _ = respond_to.send(Ok(()));
                                            }
                                            Err(e) => {
                                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to publish: {}", e)));
                                            }
                                        }
                                    }
                                    Err(e) => {
                                        let _ = respond_to.send(Err(anyhow::anyhow!("Failed to serialize message: {}", e)));
                                    }
                                }
                            }
                            Some(MeshCommand::Subscribe { topic, respond_to }) => {
                                let topic = IdentTopic::new(topic);
                                match swarm.behaviour_mut().gossipsub.subscribe(&topic) {
                                    Ok(_) => {
                                        let _ = respond_to.send(Ok(()));
                                    }
                                    Err(e) => {
                                        let _ = respond_to.send(Err(anyhow::anyhow!("Failed to subscribe: {}", e)));
                                    }
                                }
                            }
                            Some(MeshCommand::Unsubscribe { topic, respond_to }) => {
                                let topic = IdentTopic::new(topic);
                                let result = swarm.behaviour_mut().gossipsub.unsubscribe(&topic);
                                let _ = respond_to.send(result.map_err(|e| anyhow::anyhow!("Failed to unsubscribe: {}", e)));
                            }
                            Some(MeshCommand::GetPeers { respond_to }) => {
                                let peers = swarm.behaviour().gossipsub.all_peers().cloned().collect();
                                let _ = respond_to.send(peers);
                            }
                            Some(MeshCommand::ConnectPeer { address, respond_to }) => {
                                match swarm.dial(address) {
                                    Ok(_) => {
                                        let _ = respond_to.send(Ok(()));
                                    }
                                    Err(e) => {
                                        let _ = respond_to.send(Err(anyhow::anyhow!("Failed to connect: {}", e)));
                                    }
                                }
                            }
                            None => break,
                        }
                    }
                }
            }
        });
        
        Ok(Self {
            command_sender,
            message_receiver,
            local_peer_id,
        })
    }
    
    /// Get the local peer ID
    pub fn local_peer_id(&self) -> &PeerId {
        &self.local_peer_id
    }
    
    /// Publish a message to a topic
    pub async fn publish(&self, topic: &str, message: MeshMessage) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(MeshCommand::Publish {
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
            .send(MeshCommand::Subscribe {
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
            .send(MeshCommand::Unsubscribe {
                topic: topic.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get the list of connected peers
    pub async fn get_peers(&self) -> Result<Vec<PeerId>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(MeshCommand::GetPeers {
                respond_to: sender,
            })
            .await?;
        Ok(receiver.await?)
    }
    
    /// Connect to a peer
    pub async fn connect_peer(&self, address: &str) -> Result<()> {
        let addr: Multiaddr = address.parse()?;
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(MeshCommand::ConnectPeer {
                address: addr,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Receive the next message
    pub async fn next_message(&mut self) -> Option<(String, MeshMessage)> {
        self.message_receiver.recv().await
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::time::sleep;
    
    #[tokio::test]
    async fn test_mesh_creation() {
        let mesh = MeshNetwork::new("127.0.0.1:0").await;
        assert!(mesh.is_ok());
    }
}
