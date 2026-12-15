use anyhow::Result;
use libp2p::{
    core::upgrade,
    floodsub::{self, Floodsub, FloodsubEvent, Topic},
    identity, mdns, noise, swarm::SwarmEvent, tcp, yamux, PeerId, Swarm,
};
use serde::{Deserialize, Serialize};
use std::collections::HashSet;
use std::time::Duration;
use tokio::sync::mpsc;
use tracing::{debug, error, info, warn};

/// Message type for mesh network communication
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MeshMessage {
    pub source: String,
    pub destination: Option<String>,
    pub message_type: String,
    pub payload: Vec<u8>,
    pub timestamp: u64,
    pub message_id: String,
}

/// Mesh network implementation using libp2p
pub struct MeshNetwork {
    swarm: Swarm<Floodsub>,
    local_peer_id: PeerId,
    subscribed_topics: HashSet<String>,
    event_sender: mpsc::Sender<FloodsubEvent>,
    message_rx: mpsc::Receiver<MeshMessage>,
}

impl MeshNetwork {
    /// Create a new mesh network
    pub async fn new(listen_address: &str) -> Result<Self> {
        // Create a random PeerId
        let id_keys = identity::Keypair::generate_ed25519();
        let local_peer_id = PeerId::from(id_keys.public());
        info!("Local peer id: {}", local_peer_id);

        // Set up an encrypted TCP Transport
        let transport = tcp::tokio::Transport::new(tcp::Config::default())
            .upgrade(upgrade::Version::V1)
            .authenticate(noise::NoiseConfig::xx(id_keys.clone()).into_authenticated())
            .multiplex(yamux::YamuxConfig::default())
            .timeout(Duration::from_secs(20))
            .boxed();

        // Create a Floodsub topic
        let floodsub_config = floodsub::FloodsubConfig::default();
        let floodsub = Floodsub::new(local_peer_id);

        // Create an MDNS service
        let mdns = mdns::async_io::Behaviour::new(mdns::Config::default(), local_peer_id)?;

        // Build the Swarm
        let mut swarm = {
            let behaviour = floodsub::Behaviour::new(floodsub_config);
            Swarm::new(transport, behaviour, local_peer_id)
        };

        // Listen on all interfaces and the given port
        let addr = listen_address.parse()?;
        swarm.listen_on(addr)?;

        // Internal channel: swarm drives events into event_sender;
        // event_sender is stored so callers can push raw FloodsubEvents if needed.
        let (event_sender, mut event_receiver) = mpsc::channel::<FloodsubEvent>(32);

        // Decoded-message channel exposed to callers via receive_timeout().
        let (message_tx, message_rx) = mpsc::channel::<MeshMessage>(64);

        // Spawn a task that reads raw FloodsubEvents and decodes them into MeshMessages.
        tokio::spawn(async move {
            while let Some(event) = event_receiver.recv().await {
                debug!("Received FloodsubEvent: {:?}", event);
                if let FloodsubEvent::Message(msg) = event {
                    if let Ok(mesh_msg) = serde_json::from_slice::<MeshMessage>(&msg.data) {
                        if let Err(e) = message_tx.send(mesh_msg).await {
                            error!("Failed to forward MeshMessage: {}", e);
                        }
                    }
                }
            }
        });

        Ok(Self {
            swarm,
            local_peer_id,
            subscribed_topics: HashSet::new(),
            event_sender,
            message_rx,
        })
    }

    /// Get the local peer ID
    pub fn local_peer_id(&self) -> &PeerId {
        &self.local_peer_id
    }

    /// Connect to a peer
    pub async fn connect_peer(&self, peer_addr: &str) -> Result<()> {
        // Parse the peer address
        let addr = peer_addr.parse()?;
        
        // Connect to the peer
        self.swarm.dial(addr)?;
        
        Ok(())
    }

    /// Subscribe to a topic
    pub async fn subscribe(&mut self, topic: &str) -> Result<()> {
        let topic = Topic::new(topic);
        self.swarm.behaviour_mut().subscribe(topic.clone());
        self.subscribed_topics.insert(topic.id().to_string());
        Ok(())
    }

    /// Unsubscribe from a topic
    pub async fn unsubscribe(&mut self, topic: &str) -> Result<()> {
        let topic = Topic::new(topic);
        self.swarm.behaviour_mut().unsubscribe(topic.clone());
        self.subscribed_topics.remove(&topic.id().to_string());
        Ok(())
    }

    /// Publish a message to a topic
    pub async fn publish(&self, topic: &str, message: MeshMessage) -> Result<()> {
        let topic = Topic::new(topic);
        let data = serde_json::to_vec(&message)?;
        self.swarm.behaviour_mut().publish(topic, data);
        Ok(())
    }

    /// Get the list of connected peers
    pub async fn get_peers(&self) -> Result<Vec<PeerId>> {
        // In a real implementation, this would query the swarm for connected peers
        // For now, return an empty list
        Ok(Vec::new())
    }

    /// Receive a decoded MeshMessage with a timeout.
    /// Returns Ok(Some(msg)) if a message arrived within the timeout,
    /// Ok(None) if the timeout elapsed, or Err if the internal channel closed.
    pub async fn receive_timeout(&mut self, timeout: Duration) -> Result<Option<MeshMessage>> {
        tokio::time::timeout(timeout, self.message_rx.recv())
            .await
            .map(|opt| opt.ok_or_else(|| anyhow::anyhow!("channel closed")))
            .unwrap_or(Ok(None))
    }
}