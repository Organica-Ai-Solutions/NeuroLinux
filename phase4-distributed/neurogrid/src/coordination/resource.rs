use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, sync::Arc};
use tokio::sync::{mpsc, oneshot, RwLock};
use tracing::{debug, error, info, warn};

use crate::protocol::mesh::{MeshMessage, MeshNetwork, Resource};

/// Resource capabilities
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ResourceCapability {
    /// Resource type
    pub resource_type: String,
    
    /// Resource capacity
    pub capacity: f64,
    
    /// Resource properties
    pub properties: HashMap<String, serde_json::Value>,
}

/// Resource allocation
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ResourceAllocation {
    /// Resource ID
    pub resource_id: String,
    
    /// Allocation ID
    pub allocation_id: String,
    
    /// Node ID
    pub node_id: String,
    
    /// Resource type
    pub resource_type: String,
    
    /// Allocated capacity
    pub allocated: f64,
    
    /// Allocation timestamp
    pub timestamp: u64,
    
    /// Allocation expiry
    pub expiry: Option<u64>,
}

/// Resource manager command
#[derive(Debug)]
enum ResourceCommand {
    /// Register a resource
    Register {
        capability: ResourceCapability,
        respond_to: oneshot::Sender<Result<String>>,
    },
    
    /// Unregister a resource
    Unregister {
        resource_id: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Discover resources
    Discover {
        resource_type: String,
        constraints: Option<serde_json::Value>,
        respond_to: oneshot::Sender<Result<Vec<Resource>>>,
    },
    
    /// Allocate a resource
    Allocate {
        resource_id: String,
        capacity: f64,
        expiry: Option<u64>,
        respond_to: oneshot::Sender<Result<ResourceAllocation>>,
    },
    
    /// Release a resource allocation
    Release {
        allocation_id: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
}

/// Resource manager
pub struct ResourceManager {
    command_sender: mpsc::Sender<ResourceCommand>,
    mesh: Arc<MeshNetwork>,
    local_resources: Arc<RwLock<HashMap<String, ResourceCapability>>>,
    remote_resources: Arc<RwLock<HashMap<String, Resource>>>,
    allocations: Arc<RwLock<HashMap<String, ResourceAllocation>>>,
}

impl ResourceManager {
    /// Create a new resource manager
    pub fn new(mesh: Arc<MeshNetwork>) -> Self {
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        
        let local_resources = Arc::new(RwLock::new(HashMap::new()));
        let remote_resources = Arc::new(RwLock::new(HashMap::new()));
        let allocations = Arc::new(RwLock::new(HashMap::new()));
        
        // Clone the resources and allocations for the task
        let task_local_resources = local_resources.clone();
        let task_remote_resources = remote_resources.clone();
        let task_allocations = allocations.clone();
        let task_mesh = mesh.clone();
        
        // Spawn the resource manager task
        tokio::spawn(async move {
            // Subscribe to resource topics
            if let Err(e) = task_mesh.subscribe("neurogrid/resources").await {
                error!("Failed to subscribe to resource topic: {}", e);
            }
            
            // Process commands
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    ResourceCommand::Register { capability, respond_to } => {
                        // Generate a resource ID
                        let resource_id = format!("res-{}", uuid::Uuid::new_v4());
                        
                        // Register the resource locally
                        {
                            let mut resources = task_local_resources.write().await;
                            resources.insert(resource_id.clone(), capability.clone());
                        }
                        
                        // Announce the resource to the network
                        let message = MeshMessage::ResourceAnnounce {
                            resource_id: resource_id.clone(),
                            node_id: "local".to_string(), // In a real implementation, this would be the actual node ID
                            resource_type: capability.resource_type,
                            metadata: serde_json::to_value(capability.properties).unwrap_or_default(),
                        };
                        
                        if let Err(e) = task_mesh.publish("neurogrid/resources", message).await {
                            error!("Failed to announce resource: {}", e);
                        }
                        
                        let _ = respond_to.send(Ok(resource_id));
                    }
                    ResourceCommand::Unregister { resource_id, respond_to } => {
                        // Unregister the resource locally
                        {
                            let mut resources = task_local_resources.write().await;
                            resources.remove(&resource_id);
                        }
                        
                        // Announce the resource removal to the network
                        let message = MeshMessage::NodeLeft {
                            node_id: resource_id,
                        };
                        
                        if let Err(e) = task_mesh.publish("neurogrid/resources", message).await {
                            error!("Failed to announce resource removal: {}", e);
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                    ResourceCommand::Discover { resource_type, constraints, respond_to } => {
                        // Collect matching resources
                        let mut matching_resources = Vec::new();
                        
                        // Check local resources
                        {
                            let resources = task_local_resources.read().await;
                            for (id, capability) in resources.iter() {
                                if capability.resource_type == resource_type {
                                    // Check constraints
                                    if let Some(constraints) = &constraints {
                                        // In a real implementation, this would check if the resource meets the constraints
                                        // For now, we just assume it does
                                    }
                                    
                                    // Add the resource to the list
                                    matching_resources.push(Resource {
                                        id: id.clone(),
                                        node_id: "local".to_string(), // In a real implementation, this would be the actual node ID
                                        resource_type: capability.resource_type.clone(),
                                        metadata: serde_json::to_value(capability.properties.clone()).unwrap_or_default(),
                                        availability: 1.0, // In a real implementation, this would be calculated based on current allocations
                                    });
                                }
                            }
                        }
                        
                        // Check remote resources
                        {
                            let resources = task_remote_resources.read().await;
                            for resource in resources.values() {
                                if resource.resource_type == resource_type {
                                    // Check constraints
                                    if let Some(constraints) = &constraints {
                                        // In a real implementation, this would check if the resource meets the constraints
                                        // For now, we just assume it does
                                    }
                                    
                                    // Add the resource to the list
                                    matching_resources.push(resource.clone());
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(matching_resources));
                    }
                    ResourceCommand::Allocate { resource_id, capacity, expiry, respond_to } => {
                        // Check if the resource exists
                        let resource_exists = {
                            let resources = task_local_resources.read().await;
                            resources.contains_key(&resource_id)
                        };
                        
                        if !resource_exists {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Resource not found: {}", resource_id)));
                            continue;
                        }
                        
                        // Generate an allocation ID
                        let allocation_id = format!("alloc-{}", uuid::Uuid::new_v4());
                        
                        // Create the allocation
                        let allocation = ResourceAllocation {
                            resource_id: resource_id.clone(),
                            allocation_id: allocation_id.clone(),
                            node_id: "local".to_string(), // In a real implementation, this would be the actual node ID
                            resource_type: "unknown".to_string(), // In a real implementation, this would be the actual resource type
                            allocated: capacity,
                            timestamp: chrono::Utc::now().timestamp() as u64,
                            expiry,
                        };
                        
                        // Store the allocation
                        {
                            let mut allocations = task_allocations.write().await;
                            allocations.insert(allocation_id.clone(), allocation.clone());
                        }
                        
                        let _ = respond_to.send(Ok(allocation));
                    }
                    ResourceCommand::Release { allocation_id, respond_to } => {
                        // Remove the allocation
                        {
                            let mut allocations = task_allocations.write().await;
                            allocations.remove(&allocation_id);
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                }
            }
        });
        
        Self {
            command_sender,
            mesh,
            local_resources,
            remote_resources,
            allocations,
        }
    }
    
    /// Register a resource
    pub async fn register(&self, capability: ResourceCapability) -> Result<String> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ResourceCommand::Register {
                capability,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Unregister a resource
    pub async fn unregister(&self, resource_id: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ResourceCommand::Unregister {
                resource_id: resource_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Discover resources
    pub async fn discover(&self, resource_type: &str, constraints: Option<serde_json::Value>) -> Result<Vec<Resource>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ResourceCommand::Discover {
                resource_type: resource_type.to_string(),
                constraints,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Allocate a resource
    pub async fn allocate(&self, resource_id: &str, capacity: f64, expiry: Option<u64>) -> Result<ResourceAllocation> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ResourceCommand::Allocate {
                resource_id: resource_id.to_string(),
                capacity,
                expiry,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Release a resource allocation
    pub async fn release(&self, allocation_id: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ResourceCommand::Release {
                allocation_id: allocation_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::protocol::mesh::MeshNetwork;
    
    #[tokio::test]
    async fn test_resource_manager_creation() {
        let mesh = MeshNetwork::new("127.0.0.1:0").await.unwrap();
        let resource_manager = ResourceManager::new(Arc::new(mesh));
        
        // Register a resource
        let capability = ResourceCapability {
            resource_type: "cpu".to_string(),
            capacity: 4.0,
            properties: HashMap::new(),
        };
        
        let result = resource_manager.register(capability.clone()).await;
        assert!(result.is_ok());
    }
}
