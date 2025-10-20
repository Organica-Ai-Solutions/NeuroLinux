use anyhow::Result;
use async_trait::async_trait;
use mdns_sd::{ServiceDaemon, ServiceInfo};
use serde::{Deserialize, Serialize};
use std::{collections::HashMap, net::IpAddr, time::Duration};
use tokio::sync::{mpsc, oneshot, watch};
use tracing::{debug, error, info, warn};

/// Service discovery and registration
pub struct ServiceDiscovery {
    daemon: ServiceDaemon,
    command_sender: mpsc::Sender<ServiceCommand>,
    service_change_sender: watch::Sender<Vec<ServiceInfo>>,
    service_change_receiver: watch::Receiver<Vec<ServiceInfo>>,
}

/// Service command
#[derive(Debug)]
enum ServiceCommand {
    /// Register a service
    Register {
        service_type: String,
        instance_name: String,
        port: u16,
        properties: HashMap<String, String>,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Unregister a service
    Unregister {
        service_type: String,
        instance_name: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Browse for services
    Browse {
        service_type: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
    
    /// Stop browsing for services
    StopBrowse {
        service_type: String,
        respond_to: oneshot::Sender<Result<()>>,
    },
}

impl ServiceDiscovery {
    /// Create a new service discovery instance
    pub fn new() -> Result<Self> {
        let daemon = ServiceDaemon::new()?;
        let (command_sender, mut command_receiver) = mpsc::channel(32);
        let (service_change_sender, service_change_receiver) = watch::channel(Vec::new());
        
        // Clone the senders for the returned struct
        let ret_command_sender = command_sender.clone();
        let ret_service_change_receiver = service_change_receiver.clone();
        
        // Spawn the service discovery task
        tokio::spawn(async move {
            let mut discovered_services = Vec::new();
            
            while let Some(cmd) = command_receiver.recv().await {
                match cmd {
                    ServiceCommand::Register { service_type, instance_name, port, properties, respond_to } => {
                        let service_type = format!("{}.local.", service_type);
                        let instance_name = format!("{}.{}", instance_name, service_type);
                        
                        // Create the service info
                        let service_info = match ServiceInfo::new(
                            &service_type,
                            &instance_name,
                            "localhost",
                            "0.0.0.0",
                            port,
                            Some(properties),
                        ) {
                            Ok(info) => info,
                            Err(e) => {
                                error!("Failed to create service info: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to create service info: {}", e)));
                                continue;
                            }
                        };
                        
                        // Register the service
                        match daemon.register(service_info) {
                            Ok(_) => {
                                info!("Registered service: {}", instance_name);
                                let _ = respond_to.send(Ok(()));
                            }
                            Err(e) => {
                                error!("Failed to register service: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to register service: {}", e)));
                            }
                        }
                    }
                    ServiceCommand::Unregister { service_type, instance_name, respond_to } => {
                        let service_type = format!("{}.local.", service_type);
                        let instance_name = format!("{}.{}", instance_name, service_type);
                        
                        // Unregister the service
                        match daemon.unregister(&service_type, &instance_name) {
                            Ok(_) => {
                                info!("Unregistered service: {}", instance_name);
                                let _ = respond_to.send(Ok(()));
                            }
                            Err(e) => {
                                error!("Failed to unregister service: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to unregister service: {}", e)));
                            }
                        }
                    }
                    ServiceCommand::Browse { service_type, respond_to } => {
                        let service_type = format!("{}.local.", service_type);
                        
                        // Clone the service change sender for the browse callback
                        let service_change_sender = service_change_sender.clone();
                        let discovered_services = discovered_services.clone();
                        
                        // Browse for services
                        match daemon.browse(&service_type, move |result| {
                            match result {
                                Ok(event) => {
                                    // Process the service event
                                    // In a real implementation, this would update the discovered services list
                                    // and notify listeners
                                    debug!("Service event: {:?}", event);
                                }
                                Err(e) => {
                                    error!("Service browse error: {}", e);
                                }
                            }
                        }) {
                            Ok(_) => {
                                info!("Browsing for services: {}", service_type);
                                let _ = respond_to.send(Ok(()));
                            }
                            Err(e) => {
                                error!("Failed to browse for services: {}", e);
                                let _ = respond_to.send(Err(anyhow::anyhow!("Failed to browse for services: {}", e)));
                            }
                        }
                    }
                    ServiceCommand::StopBrowse { service_type, respond_to } => {
                        let service_type = format!("{}.local.", service_type);
                        
                        // Stop browsing for services
                        daemon.stop_browse(&service_type);
                        info!("Stopped browsing for services: {}", service_type);
                        let _ = respond_to.send(Ok(()));
                    }
                }
            }
        });
        
        Ok(Self {
            daemon,
            command_sender: ret_command_sender,
            service_change_sender,
            service_change_receiver: ret_service_change_receiver,
        })
    }
    
    /// Register a service
    pub async fn register(&self, service_type: &str, instance_name: &str, port: u16, properties: HashMap<String, String>) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ServiceCommand::Register {
                service_type: service_type.to_string(),
                instance_name: instance_name.to_string(),
                port,
                properties,
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Unregister a service
    pub async fn unregister(&self, service_type: &str, instance_name: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ServiceCommand::Unregister {
                service_type: service_type.to_string(),
                instance_name: instance_name.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Browse for services
    pub async fn browse(&self, service_type: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ServiceCommand::Browse {
                service_type: service_type.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Stop browsing for services
    pub async fn stop_browse(&self, service_type: &str) -> Result<()> {
        let (sender, receiver) = oneshot::channel();
        self.command_sender
            .send(ServiceCommand::StopBrowse {
                service_type: service_type.to_string(),
                respond_to: sender,
            })
            .await?;
        receiver.await?
    }
    
    /// Get the service change receiver
    pub fn service_change_receiver(&self) -> watch::Receiver<Vec<ServiceInfo>> {
        self.service_change_receiver.clone()
    }
    
    /// Wait for services
    pub async fn wait_for_services(&self, service_type: &str, count: usize, timeout: Duration) -> Result<Vec<ServiceInfo>> {
        let mut receiver = self.service_change_receiver.clone();
        
        // Start browsing for services
        self.browse(service_type).await?;
        
        // Wait for services
        let result = tokio::select! {
            _ = tokio::time::sleep(timeout) => {
                Err(anyhow::anyhow!("Timeout waiting for services"))
            }
            _ = async {
                loop {
                    receiver.changed().await?;
                    let services = receiver.borrow();
                    if services.len() >= count {
                        return Ok(());
                    }
                }
                #[allow(unreachable_code)]
                Ok::<_, anyhow::Error>(())
            } => {
                Ok(receiver.borrow().clone())
            }
        };
        
        // Stop browsing for services
        let _ = self.stop_browse(service_type).await;
        
        result
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    
    #[tokio::test]
    async fn test_service_discovery_creation() {
        let service_discovery = ServiceDiscovery::new();
        assert!(service_discovery.is_ok());
    }
}
