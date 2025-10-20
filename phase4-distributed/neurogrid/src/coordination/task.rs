use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, sync::Arc};
use tokio::sync::{mpsc, oneshot, watch, RwLock};
use tracing::{debug, error, info, warn};

use crate::protocol::mesh::{MeshMessage, MeshNetwork};

/// Task status
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum TaskStatus {
    /// Task is pending
    Pending,
    
    /// Task is running
    Running,
    
    /// Task is completed
    Completed,
    
    /// Task failed
    Failed,
    
    /// Task was cancelled
    Cancelled,
}

/// Task definition
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Task {
    /// Task ID
    pub id: String,
    
    /// Task type
    pub task_type: String,
    
    /// Task parameters
    pub parameters: serde_json::Value,
    
    /// Task status
    pub status: TaskStatus,
    
    /// Task result
    pub result: Option<serde_json::Value>,
    
    /// Task error
    pub error: Option<String>,
    
    /// Task priority
    pub priority: u32,
    
    /// Task dependencies
    pub dependencies: Vec<String>,
    
    /// Task created timestamp
    pub created: u64,
    
    /// Task updated timestamp
    pub updated: u64,
    
    /// Task node
    pub node: Option<String>,
}

/// Task manager command
#[derive(Debug)]
enum TaskCommand {
    /// Submit a task
    Submit {
        task_type: String,
        parameters: serde_json::Value,
        priority: u32,
        dependencies: Vec<String>,
        respond_to: oneshot::Sender<Result<String>>,
    },
    
    /// Get a task
    Get {
        task_id: String,
        respond_to: oneshot::Sender<Result<Option<Task>>>,
    },
    
    /// Watch a task
    Watch {
        task_id: String,
        respond_to: oneshot::Sender<Result<watch::Receiver<Option<Task>>>>,
    },
    
    /// Cancel a task
    Cancel {
        task_id: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// List tasks
    List {
        status: Option<TaskStatus>,
        task_type: Option<String>,
        respond_to: oneshot::Sender<Result<Vec<Task>>>,
    },
}

/// Task manager
pub struct TaskManager {
    command_sender: mpsc::Sender<TaskCommand>,
    mesh: Arc<MeshNetwork>,
    tasks: Arc<RwLock<HashMap<String, Task>>>,
    watchers: Arc<RwLock<HashMap<String, Vec<watch::Sender<Option<Task>>>>>>,
}

impl TaskManager {
    /// Create a new task manager
    pub fn new(mesh: Arc<MeshNetwork>) -> Self {
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        
        let tasks = Arc::new(RwLock::new(HashMap::new()));
        let watchers = Arc::new(RwLock::new(HashMap::new()));
        
        // Clone the tasks and watchers for the task
        let task_tasks = tasks.clone();
        let task_watchers = watchers.clone();
        let task_mesh = mesh.clone();
        
        // Spawn the task manager task
        tokio::spawn(async move {
            // Subscribe to task topics
            if let Err(e) = task_mesh.subscribe("neurogrid/tasks").await {
                error!("Failed to subscribe to task topic: {}", e);
            }
            
            // Process commands
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    TaskCommand::Submit { task_type, parameters, priority, dependencies, respond_to } => {
                        // Generate a task ID
                        let task_id = format!("task-{}", uuid::Uuid::new_v4());
                        
                        // Create the task
                        let now = chrono::Utc::now().timestamp() as u64;
                        let task = Task {
                            id: task_id.clone(),
                            task_type: task_type.clone(),
                            parameters: parameters.clone(),
                            status: TaskStatus::Pending,
                            result: None,
                            error: None,
                            priority,
                            dependencies,
                            created: now,
                            updated: now,
                            node: None,
                        };
                        
                        // Store the task
                        {
                            let mut tasks = task_tasks.write().await;
                            tasks.insert(task_id.clone(), task.clone());
                        }
                        
                        // Announce the task to the network
                        let message = MeshMessage::Custom {
                            message_type: "task.submit".to_string(),
                            payload: serde_json::to_vec(&task).unwrap_or_default(),
                        };
                        
                        if let Err(e) = task_mesh.publish("neurogrid/tasks", message).await {
                            error!("Failed to announce task: {}", e);
                        }
                        
                        let _ = respond_to.send(Ok(task_id));
                    }
                    TaskCommand::Get { task_id, respond_to } => {
                        // Get the task
                        let task = {
                            let tasks = task_tasks.read().await;
                            tasks.get(&task_id).cloned()
                        };
                        
                        let _ = respond_to.send(Ok(task));
                    }
                    TaskCommand::Watch { task_id, respond_to } => {
                        // Create a channel for the watcher
                        let (sender, receiver) = watch::channel(None);
                        
                        // Get the current task
                        let current_task = {
                            let tasks = task_tasks.read().await;
                            tasks.get(&task_id).cloned()
                        };
                        
                        // Set the initial value
                        if let Some(task) = current_task {
                            let _ = sender.send(Some(task));
                        }
                        
                        // Add the watcher
                        {
                            let mut watchers = task_watchers.write().await;
                            let task_watchers = watchers.entry(task_id.clone()).or_insert_with(Vec::new);
                            task_watchers.push(sender);
                        }
                        
                        let _ = respond_to.send(Ok(receiver));
                    }
                    TaskCommand::Cancel { task_id, respond_to } => {
                        // Get the task
                        let mut task = {
                            let tasks = task_tasks.read().await;
                            match tasks.get(&task_id).cloned() {
                                Some(task) => task,
                                None => {
                                    let _ = respond_to.send(Err(anyhow::anyhow!("Task not found: {}", task_id)));
                                    continue;
                                }
                            }
                        };
                        
                        // Update the task status
                        task.status = TaskStatus::Cancelled;
                        task.updated = chrono::Utc::now().timestamp() as u64;
                        
                        // Store the updated task
                        {
                            let mut tasks = task_tasks.write().await;
                            tasks.insert(task_id.clone(), task.clone());
                        }
                        
                        // Announce the task cancellation to the network
                        let message = MeshMessage::Custom {
                            message_type: "task.cancel".to_string(),
                            payload: serde_json::to_vec(&task).unwrap_or_default(),
                        };
                        
                        if let Err(e) = task_mesh.publish("neurogrid/tasks", message).await {
                            error!("Failed to announce task cancellation: {}", e);
                        }
                        
                        // Notify watchers
                        {
                            let watchers = task_watchers.read().await;
                            if let Some(senders) = watchers.get(&task_id) {
                                for sender in senders {
                                    let _ = sender.send(Some(task.clone()));
                                }
                            }
                        }
                        
                        let _ = respond_to.send(Ok(()));
                    }
                    TaskCommand::List { status, task_type, respond_to } => {
                        // Collect matching tasks
                        let matching_tasks = {
                            let tasks = task_tasks.read().await;
                            tasks
                                .values()
                                .filter(|task| {
                                    if let Some(status) = status {
                                        if task.status != status {
                                            return false;
                                        }
                                    }
                                    
                                    if let Some(task_type) = &task_type {
                                        if task.task_type != *task_type {
                                            return false;
                                        }
                                    }
                                    
                                    true
                                })
                                .cloned()
                                .collect::<Vec<_>>()
                        };
                        
                        let _ = respond_to.send(Ok(matching_tasks));
                    }
                }
            }
        });
        
        Self {
            command_sender,
            mesh,
            tasks,
            watchers,
        }
    }
    
    /// Submit a task
    pub async fn submit(&self, task_type: &str, parameters: serde_json::Value, priority: u32, dependencies: Vec<String>) -> Result<String> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(TaskCommand::Submit {
                task_type: task_type.to_string(),
                parameters,
                priority,
                dependencies,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get a task
    pub async fn get(&self, task_id: &str) -> Result<Option<Task>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(TaskCommand::Get {
                task_id: task_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Watch a task
    pub async fn watch(&self, task_id: &str) -> Result<watch::Receiver<Option<Task>>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(TaskCommand::Watch {
                task_id: task_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Cancel a task
    pub async fn cancel(&self, task_id: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(TaskCommand::Cancel {
                task_id: task_id.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// List tasks
    pub async fn list(&self, status: Option<TaskStatus>, task_type: Option<&str>) -> Result<Vec<Task>> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(TaskCommand::List {
                status,
                task_type: task_type.map(|s| s.to_string()),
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
    async fn test_task_manager_creation() {
        let mesh = MeshNetwork::new("127.0.0.1:0").await.unwrap();
        let task_manager = TaskManager::new(Arc::new(mesh));
        
        // Submit a task
        let result = task_manager.submit("test", serde_json::json!({}), 0, vec![]).await;
        assert!(result.is_ok());
        
        // Get the task
        let task_id = result.unwrap();
        let task = task_manager.get(&task_id).await.unwrap();
        assert!(task.is_some());
        assert_eq!(task.unwrap().status, TaskStatus::Pending);
    }
}
