use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, sync::Arc};
use tokio::sync::{mpsc, oneshot, watch, RwLock};
use tracing::{debug, error, info, warn};

use crate::protocol::consensus::ConsensusProtocol;

/// State change
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StateChange {
    /// Key
    pub key: String,
    
    /// Value
    pub value: serde_json::Value,
    
    /// Version
    pub version: u64,
    
    /// Timestamp
    pub timestamp: u64,
    
    /// Node ID
    pub node_id: String,
}

/// State manager command
#[derive(Debug)]
enum StateCommand {
    /// Set a state value
    Set {
        key: String,
        value: serde_json::Value,
        respond_to: oneshot::Sender<Result<u64>>,
    },
    
    /// Get a state value
    Get {
        key: String,
        respond_to: oneshot::Sender<Result<Option<serde_json::Value>>>,
    },
    
    /// Watch a state value
    Watch {
        key: String,
        respond_to: oneshot::Sender<Result<watch::Receiver<Option<serde_json::Value>>>>,
    },
    
    /// Delete a state value
    Delete {
        key: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
}

/// State manager
pub struct StateManager {
    command_sender: mpsc::Sender<StateCommand>,
    consensus: Arc<ConsensusProtocol>,
    state: Arc<RwLock<HashMap<String, serde_json::Value>>>,
    versions: Arc<RwLock<HashMap<String, u64>>>,
    watchers: Arc<RwLock<HashMap<String, Vec<watch::Sender<Option<serde_json::Value>>>>>>,
}

impl StateManager {
    /// Create a new state manager
    pub fn new(consensus: Arc<ConsensusProtocol>) -> Self {
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        
        let state = Arc::new(RwLock::new(HashMap::new()));
        let versions = Arc::new(RwLock::new(HashMap::new()));
        let watchers = Arc::new(RwLock::new(HashMap::new()));
        
        // Clone the state, versions, and watchers for the task
        let task_state = state.clone();
        let task_versions = versions.clone();
        let task_watchers = watchers.clone();
        let task_consensus = consensus.clone();
        
        // Spawn the state manager task
        tokio::spawn(async move {
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    StateCommand::Set { key, value, respond_to } => {
                        // Get the current version
                        let version = {
                            let mut versions = task_versions.write().await;
                            let version = versions.entry(key.clone()).or_insert(0);
                            *version += 1;
                            *version
                        };
                        
                        // Create the state change
                        let state_change = StateChange {
                            key: key.clone(),
                            value: value.clone(),
                            version,
                            timestamp: chrono::Utc::now().timestamp() as u64,
                            node_id: "local".to_string(), // In a real implementation, this would be the actual node ID
                        };
                        
                        // Serialize the state change
                        let state_change_bytes = match serde_json::to_vec(&state_change) {
                            Ok(bytes) => bytes,
                            Err(e) => {
                                error!("Failed to serialize state change: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to serialize state change: {}", e)));
                                continue;
                            }
                        };
                        
                        // Propose the state change to the consensus protocol
                        if let Err(e) = task_consensus.propose(&key, &state_change_bytes).await {
                            error!("Failed to propose state change: {}", e);
                            let _ = respond_to.send(Err(anyhow::anyhow!("Failed to propose state change: {}", e)));
                            continue;
                        }
                        
                        // Update the state
                        {
                            let mut state = task_state.write().await;
                            state.insert(key.clone(), value.clone());
                        }
                        
                        // Notify watchers
                        {
                            let watchers = task_watchers.read().await;
                            if let Some(senders) = watchers.get(&key) {
                                for sender in senders {
                                    let _ = sender.send(Some(value.clone()));
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(version));
                    }
                    StateCommand::Get { key, respond_to } => {
                        // Get the state value
                        let value = {
                            let state = task_state.read().await;
                            state.get(&key).cloned()
                        };
                        
                        let _ = respond_to.send(Ok(value));
                    }
                    StateCommand::Watch { key, respond_to } => {
                        // Create a channel for the watcher
                        let (sender, receiver) = watch::channel(None);
                        
                        // Get the current value
                        let current_value = {
                            let state = task_state.read().await;
                            state.get(&key).cloned()
                        };
                        
                        // Set the initial value
                        if let Some(value) = current_value {
                            let _ = sender.send(Some(value));
                        }
                        
                        // Add the watcher
                        {
                            let mut watchers = task_watchers.write().await;
                            let key_watchers = watchers.entry(key.clone()).or_insert_with(Vec::new);
                            key_watchers.push(sender);
                        }
                        
                        let _ = respond_to.send(Ok(receiver));
                    }
                    StateCommand::Delete { key, respond_to } => {
                        // Create the state change
                        let state_change = StateChange {
                            key: key.clone(),
                            value: serde_json::Value::Null,
                            version: 0,
                            timestamp: chrono::Utc::now().timestamp() as u64,
                            node_id: "local".to_string(), // In a real implementation, this would be the actual node ID
                        };
                        
                        // Serialize the state change
                        let state_change_bytes = match serde_json::to_vec(&state_change) {
                            Ok(bytes) => bytes,
                            Err(e) => {
                                error!("Failed to serialize state change: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to serialize state change: {}", e)));
                                continue;
                            }
                        };
                        
                        // Propose the state change to the consensus protocol
                        if let Err(e) = task_consensus.propose(&key, &state_change_bytes).await {
                            error!("Failed to propose state change: {}", e);
                            let _ = respond_to.send(Err(anyhow::anyhow!("Failed to propose state change: {}", e)));
                            continue;
                        }
                        
                        // Update the state
                        {
                            let mut state = task_state.write().await;
                            state.remove(&key);
                        }
                        
                        // Update the version
                        {
                            let mut versions = task_versions.write().await;
                            versions.remove(&key);
                        }
                        
                        // Notify watchers
                        {
                            let watchers = task_watchers.read().await;
                            if let Some(senders) = watchers.get(&key) {
                                for sender in senders {
                                    let _ = sender.send(None);
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                }
            }
        });
        
        Self {
            command_sender,
            consensus,
            state,
            versions,
            watchers,
        }
    }
    
    /// Set a state value
    pub async fn set(&self, key: &str, value: serde_json::Value) -> Result<u64> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(StateCommand::Set {
                key: key.to_string(),
                value,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get a state value
    pub async fn get(&self, key: &str) -> Result<Option<serde_json::Value>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(StateCommand::Get {
                key: key.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Watch a state value
    pub async fn watch(&self, key: &str) -> Result<watch::Receiver<Option<serde_json::Value>>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(StateCommand::Watch {
                key: key.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Delete a state value
    pub async fn delete(&self, key: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(StateCommand::Delete {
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
    use std::collections::HashMap;
    
    #[tokio::test]
    async fn test_state_manager_creation() {
        let consensus = ConsensusProtocol::new(1, HashMap::new()).unwrap();
        let state_manager = StateManager::new(Arc::new(consensus));
        
        // Set a value
        let result = state_manager.set("test", serde_json::json!("value")).await;
        assert!(result.is_ok());
        
        // Get the value
        let value = state_manager.get("test").await.unwrap();
        assert_eq!(value, Some(serde_json::json!("value")));
    }
}
