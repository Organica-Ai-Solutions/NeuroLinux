//! ZeroMQ-based IPC Implementation

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::Arc;
use tokio::sync::RwLock;
use tracing::{debug, error, info};
use zmq::{Context as ZmqContext, Socket, SocketType};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Message {
    pub topic: String,
    pub payload: Vec<u8>,
    pub timestamp: i64,
}

pub struct ZeroMQHandler {
    context: ZmqContext,
    publishers: Arc<RwLock<HashMap<String, Socket>>>,
    subscribers: Arc<RwLock<HashMap<String, Socket>>>,
    req_socket: Arc<RwLock<Option<Socket>>>,
    rep_socket: Arc<RwLock<Option<Socket>>>,
}

impl ZeroMQHandler {
    pub fn new() -> Result<Self> {
        let context = ZmqContext::new();
        Ok(Self {
            context,
            publishers: Arc::new(RwLock::new(HashMap::new())),
            subscribers: Arc::new(RwLock::new(HashMap::new())),
            req_socket: Arc::new(RwLock::new(None)),
            rep_socket: Arc::new(RwLock::new(None)),
        })
    }

    pub async fn create_publisher(&self, topic: &str, port: u16) -> Result<()> {
        let socket = self.context.socket(SocketType::PUB)
            .context("Failed to create PUB socket")?;
        socket.bind(&format!("tcp://*:{}", port))
            .context("Failed to bind PUB socket")?;
        self.publishers.write().await.insert(topic.to_string(), socket);
        info!("Created publisher for topic '{}' on port {}", topic, port);
        Ok(())
    }

    pub async fn create_subscriber(&self, topic: &str, address: &str) -> Result<()> {
        let socket = self.context.socket(SocketType::SUB)
            .context("Failed to create SUB socket")?;
        socket.connect(address)
            .context("Failed to connect SUB socket")?;
        socket.set_subscribe(topic.as_bytes())
            .context("Failed to set subscription")?;
        self.subscribers.write().await.insert(topic.to_string(), socket);
        info!("Created subscriber for topic '{}' at {}", topic, address);
        Ok(())
    }

    pub async fn publish(&self, topic: &str, data: &[u8]) -> Result<()> {
        let publishers = self.publishers.read().await;
        if let Some(socket) = publishers.get(topic) {
            let message = format!("{} ", topic);
            socket.send(message.as_bytes(), zmq::SNDMORE)
                .context("Failed to send topic")?;
            socket.send(data, 0)
                .context("Failed to send data")?;
            debug!("Published {} bytes to topic '{}'", data.len(), topic);
            Ok(())
        } else {
            anyhow::bail!("Publisher for topic '{}' not found", topic);
        }
    }

    pub async fn receive(&self, topic: &str) -> Result<Vec<u8>> {
        let subscribers = self.subscribers.read().await;
        if let Some(socket) = subscribers.get(topic) {
            let _ = socket.recv_bytes(0)?; // Topic
            let data = socket.recv_bytes(0)?;
            debug!("Received {} bytes from topic '{}'", data.len(), topic);
            Ok(data)
        } else {
            anyhow::bail!("Subscriber for topic '{}' not found", topic);
        }
    }

    pub async fn request(&self, endpoint: &str, data: &[u8]) -> Result<Vec<u8>> {
        let mut req = self.req_socket.write().await;
        if req.is_none() {
            let socket = self.context.socket(SocketType::REQ)?;
            socket.connect(endpoint)?;
            *req = Some(socket);
        }
        if let Some(socket) = req.as_ref() {
            socket.send(data, 0)?;
            let response = socket.recv_bytes(0)?;
            Ok(response)
        } else {
            anyhow::bail!("REQ socket not initialized");
        }
    }

    pub async fn reply(&self, data: &[u8]) -> Result<()> {
        let rep = self.rep_socket.read().await;
        if let Some(socket) = rep.as_ref() {
            socket.send(data, 0)?;
            Ok(())
        } else {
            anyhow::bail!("REP socket not initialized");
        }
    }
}
