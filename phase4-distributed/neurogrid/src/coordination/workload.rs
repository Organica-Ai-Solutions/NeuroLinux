use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, sync::Arc};
use tokio::sync::{mpsc, oneshot, watch, RwLock};
use tracing::{debug, error, info, warn};

use super::{
    resource::{ResourceAllocation, ResourceCapability, ResourceManager},
    task::{Task, TaskManager, TaskStatus},
};
use crate::protocol::mesh::MeshNetwork;

/// Workload status
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum WorkloadStatus {
    /// Workload is pending
    Pending,
    
    /// Workload is running
    Running,
    
    /// Workload is completed
    Completed,
    
    /// Workload failed
    Failed,
    
    /// Workload was cancelled
    Cancelled,
}

/// Workload definition
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Workload {
    /// Workload ID
    pub id: String,
    
    /// Workload name
    pub name: String,
    
    /// Workload description
    pub description: String,
    
    /// Workload status
    pub status: WorkloadStatus,
    
    /// Workload tasks
    pub tasks: Vec<String>,
    
    /// Workload resource requirements
    pub resource_requirements: HashMap<String, f64>,
    
    /// Workload created timestamp
    pub created: u64,
    
    /// Workload updated timestamp
    pub updated: u64,
}

/// Workload manager command
#[derive(Debug)]
enum WorkloadCommand {
    /// Create a workload
    Create {
        name: String,
        description: String,
        tasks: Vec<String>,
        resource_requirements: HashMap<String, f64>,
        respond_to: oneshot::Sender<Result<String>>,
    },
    
    /// Get a workload
    Get {
        workload_id: String,
        respond_to: oneshot::Sender<Result<Option<Workload>>>,
    },
    
    /// Watch a workload
    Watch {
        workload_id: String,
        respond_to: oneshot::Sender<Result<watch::Receiver<Option<Workload>>>>,
    },
    
    /// Start a workload
    Start {
        workload_id: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Cancel a workload
    Cancel {
        workload_id: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// List workloads
    List {
        status: Option<WorkloadStatus>,
        respond_to: oneshot::Sender<Result<Vec<Workload>>>,
    },
}

/// Workload manager
pub struct WorkloadManager {
    command_sender: mpsc::Sender<WorkloadCommand>,
    mesh: Arc<MeshNetwork>,
    task_manager: Arc<TaskManager>,
    resource_manager: Arc<ResourceManager>,
    workloads: Arc<RwLock<HashMap<String, Workload>>>,
    watchers: Arc<RwLock<HashMap<String, Vec<watch::Sender<Option<Workload>>>>>>,
    allocations: Arc<RwLock<HashMap<String, Vec<ResourceAllocation>>>>,
}

impl WorkloadManager {
    /// Create a new workload manager
    pub fn new(mesh: Arc<MeshNetwork>, task_manager: Arc<TaskManager>, resource_manager: Arc<ResourceManager>) -> Self {
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        
        let workloads = Arc::new(RwLock::new(HashMap::new()));
        let watchers = Arc::new(RwLock::new(HashMap::new()));
        let allocations = Arc::new(RwLock::new(HashMap::new()));
        
        // Clone the workloads, watchers, and allocations for the task
        let task_workloads = workloads.clone();
        let task_watchers = watchers.clone();
        let task_allocations = allocations.clone();
        let task_mesh = mesh.clone();
        let task_task_manager = task_manager.clone();
        let task_resource_manager = resource_manager.clone();
        
        // Spawn the workload manager task
        tokio::spawn(async move {
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    WorkloadCommand::Create { name, description, tasks, resource_requirements, respond_to } => {
                        // Generate a workload ID
                        let workload_id = format!("workload-{}", uuid::Uuid::new_v4());
                        
                        // Create the workload
                        let now = chrono::Utc::now().timestamp() as u64;
                        let workload = Workload {
                            id: workload_id.clone(),
                            name,
                            description,
                            status: WorkloadStatus::Pending,
                            tasks,
                            resource_requirements,
                            created: now,
                            updated: now,
                        };
                        
                        // Store the workload
                        {
                            let mut workloads = task_workloads.write().await;
                            workloads.insert(workload_id.clone(), workload);
                        }
                        
                        let _ = respond_to.send(Ok(workload_id));
                    }
                    WorkloadCommand::Get { workload_id, respond_to } => {
                        // Get the workload
                        let workload = {
                            let workloads = task_workloads.read().await;
                            workloads.get(&workload_id).cloned()
                        };
                        
                        let _ = respond_to.send(Ok(workload));
                    }
                    WorkloadCommand::Watch { workload_id, respond_to } => {
                        // Create a channel for the watcher
                        let (sender, receiver) = watch::channel(None);
                        
                        // Get the current workload
                        let current_workload = {
                            let workloads = task_workloads.read().await;
                            workloads.get(&workload_id).cloned()
                        };
                        
                        // Set the initial value
                        if let Some(workload) = current_workload {
                            let _ = sender.send(Some(workload));
                        }
                        
                        // Add the watcher
                        {
                            let mut watchers = task_watchers.write().await;
                            let workload_watchers = watchers.entry(workload_id.clone()).or_insert_with(Vec::new);
                            workload_watchers.push(sender);
                        }
                        
                        let _ = respond_to.send(Ok(receiver));
                    }
                    WorkloadCommand::Start { workload_id, respond_to } => {
                        // Get the workload
                        let mut workload = {
                            let workloads = task_workloads.read().await;
                            match workloads.get(&workload_id).cloned() {
                                Some(workload) => workload,
                                None => {
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Workload not found: {}", workload_id)));
                                    continue;
                                }
                            }
                        };
                        
                        // Check if the workload is already running
                        if workload.status == WorkloadStatus::Running {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Workload is already running: {}", workload_id)));
                            continue;
                        }
                        
                        // Allocate resources
                        let mut workload_allocations = Vec::new();
                        for (resource_type, capacity) in &workload.resource_requirements {
                            // Discover resources
                            let resources = match task_resource_manager.discover(resource_type, None).await {
                                Ok(resources) => resources,
                                Err(e) => {
                                    error!("Failed to discover resources: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to discover resources: {}", e)));
                                    continue;
                                }
                            };
                            
                            if resources.is_empty() {
                                let _ = respond_to.send(Err(anyhow::anyhow!("No resources available for type: {}", resource_type)));
                                continue;
                            }
                            
                            // Allocate the resource
                            let allocation = match task_resource_manager.allocate(&resources[0].id, *capacity, None).await {
                                Ok(allocation) => allocation,
                                Err(e) => {
                                    error!("Failed to allocate resource: {}", e);
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Failed to allocate resource: {}", e)));
                                    continue;
                                }
                            };
                            
                            workload_allocations.push(allocation);
                        }
                        
                        // Store the allocations
                        {
                            let mut allocations = task_allocations.write().await;
                            allocations.insert(workload_id.clone(), workload_allocations);
                        }
                        
                        // Update the workload status
                        workload.status = WorkloadStatus::Running;
                        workload.updated = chrono::Utc::now().timestamp() as u64;
                        
                        // Store the updated workload
                        {
                            let mut workloads = task_workloads.write().await;
                            workloads.insert(workload_id.clone(), workload.clone());
                        }
                        
                        // Notify watchers
                        {
                            let watchers = task_watchers.read().await;
                            if let Some(senders) = watchers.get(&workload_id) {
                                for sender in senders {
                                    let _ = sender.send(Some(workload.clone()));
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                    WorkloadCommand::Cancel { workload_id, respond_to } => {
                        // Get the workload
                        let mut workload = {
                            let workloads = task_workloads.read().await;
                            match workloads.get(&workload_id).cloned() {
                                Some(workload) => workload,
                                None => {
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Workload not found: {}", workload_id)));
                                    continue;
                                }
                            }
                        };
                        
                        // Check if the workload is already cancelled or completed
                        if workload.status == WorkloadStatus::Cancelled || workload.status == WorkloadStatus::Completed {
                            let _ = respond_to.send(Err(anyhow::anyhow!("Workload is already cancelled or completed: {}", workload_id)));
                            continue;
                        }
                        
                        // Cancel all tasks
                        for task_id in &workload.tasks {
                            if let Err(e) = task_task_manager.cancel(task_id).await {
                                error!("Failed to cancel task: {}", e);
                            }
                        }
                        
                        // Release all allocations
                        {
                            let mut allocations = task_allocations.write().await;
                            if let Some(workload_allocations) = allocations.remove(&workload_id) {
                                for allocation in workload_allocations {
                                    if let Err(e) = task_resource_manager.release(&allocation.allocation_id).await {
                                        error!("Failed to release allocation: {}", e);
                                    }
                                }
                            }
                        }
                        
                        // Update the workload status
                        workload.status = WorkloadStatus::Cancelled;
                        workload.updated = chrono::Utc::now().timestamp() as u64;
                        
                        // Store the updated workload
                        {
                            let mut workloads = task_workloads.write().await;
                            workloads.insert(workload_id.clone(), workload.clone());
                        }
                        
                        // Notify watchers
                        {
                            let watchers = task_watchers.read().await;
                            if let Some(senders) = watchers.get(&workload_id) {
                                for sender in senders {
                                    let _ = sender.send(Some(workload.clone()));
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                    WorkloadCommand::List { status, respond_to } => {
                        // Collect matching workloads
                        let matching_workloads = {
                            let workloads = task_workloads.read().await;
                            workloads
                                .values()
                                .filter(|workload| {
                                    if let Some(status) = status {
                                        if workload.status != status {
                                            return false;
                                        }
                                    }
                                    
                                    true
                                })
                                .cloned()
                                .collect::<Vec<_>>()
                        };
                        
                        let _ = respond_to.send(Ok(matching_workloads));
                    }
                }
            }
        });
        
        Self {
            command_sender,
            mesh,
            task_manager,
            resource_manager,
            workloads,
            watchers,
            allocations,
        }
    }
    
    /// Create a workload
    pub async fn create(&self, name: &str, description: &str, tasks: Vec<String>, resource_requirements: HashMap<String, f64>) -> Result<String> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::Create {
                name: name.to_string(),
                description: description.to_string(),
                tasks,
                resource_requirements,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get a workload
    pub async fn get(&self, workload_id: &str) -> Result<Option<Workload>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::Get {
                workload_id: workload_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Watch a workload
    pub async fn watch(&self, workload_id: &str) -> Result<watch::Receiver<Option<Workload>>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::Watch {
                workload_id: workload_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Start a workload
    pub async fn start(&self, workload_id: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::Start {
                workload_id: workload_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Cancel a workload
    pub async fn cancel(&self, workload_id: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::Cancel {
                workload_id: workload_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// List workloads
    pub async fn list(&self, status: Option<WorkloadStatus>) -> Result<Vec<Workload>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(WorkloadCommand::List {
                status,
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
    async fn test_workload_manager_creation() {
        let mesh = Arc::new(MeshNetwork::new("127.0.0.1:0").await.unwrap());
        let task_manager = Arc::new(TaskManager::new(mesh.clone()));
        let resource_manager = Arc::new(ResourceManager::new(mesh.clone()));
        
        let workload_manager = WorkloadManager::new(mesh, task_manager, resource_manager);
        
        // Create a workload
        let mut resource_requirements = HashMap::new();
        resource_requirements.insert("cpu".to_string(), 2.0);
        
        let result = workload_manager.create("test", "Test workload", vec![], resource_requirements).await;
        assert!(result.is_ok());
        
        // Get the workload
        let workload_id = result.unwrap();
        let workload = workload_manager.get(&workload_id).await.unwrap();
        assert!(workload.is_some());
        assert_eq!(workload.unwrap().status, WorkloadStatus::Pending);
    }
}
