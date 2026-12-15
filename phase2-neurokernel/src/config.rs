//! Configuration management for NeuroKernel

use anyhow::Result;
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::Path;

#[derive(Debug, Deserialize, Serialize, Clone)]
pub struct Config {
    pub agent_manager: AgentManagerConfig,
    pub scheduler: SchedulerConfig,
    pub ipc: IpcConfig,
    pub monitoring: MonitoringConfig,
}

#[derive(Debug, Deserialize, Serialize, Clone)]
pub struct AgentManagerConfig {
    pub max_agents: usize,
    pub spawn_timeout_ms: u64,
    pub health_check_interval_ms: u64,
    pub auto_restart: bool,
}

#[derive(Debug, Deserialize, Serialize, Clone)]
pub struct SchedulerConfig {
    pub algorithm: String,  // "round-robin", "priority", "deadline"
    pub time_slice_ms: u64,
    pub max_cpu_percent: u32,
    pub max_memory_mb: u64,
}

#[derive(Debug, Deserialize, Serialize, Clone)]
pub struct IpcConfig {
    pub backend: String,  // "zeromq", "shared-memory"
    pub zeromq_address: String,
    pub shared_memory_size_mb: usize,
}

#[derive(Debug, Deserialize, Serialize, Clone)]
pub struct MonitoringConfig {
    pub enabled: bool,
    pub metrics_port: u16,
    pub log_level: String,
}

impl Config {
    pub fn load(path: &str) -> Result<Self> {
        let content = fs::read_to_string(path)?;
        let config: Config = toml::from_str(&content)?;
        Ok(config)
    }

    pub fn default_config() -> Self {
        Config {
            agent_manager: AgentManagerConfig {
                max_agents: 100,
                spawn_timeout_ms: 5000,
                health_check_interval_ms: 10000,
                auto_restart: true,
            },
            scheduler: SchedulerConfig {
                algorithm: "priority".to_string(),
                time_slice_ms: 100,
                max_cpu_percent: 80,
                max_memory_mb: 4096,
            },
            ipc: IpcConfig {
                backend: "zeromq".to_string(),
                zeromq_address: "tcp://127.0.0.1:5555".to_string(),
                shared_memory_size_mb: 256,
            },
            monitoring: MonitoringConfig {
                enabled: true,
                metrics_port: 9090,
                log_level: "info".to_string(),
            },
        }
    }
}

pub mod agent_manager {
    use super::{AgentManagerConfig, Config};
    use anyhow::Result;
    use std::collections::HashMap;

    #[derive(Debug, Clone, PartialEq)]
    pub enum AgentStatus {
        Running,
        Stopped,
        Crashed,
    }

    #[derive(Debug)]
    pub struct AgentRecord {
        pub name: String,
        pub status: AgentStatus,
        pub pid: Option<u32>,
        pub restart_count: u32,
    }

    pub struct AgentManager {
        config: AgentManagerConfig,
        agents: HashMap<String, AgentRecord>,
    }

    impl AgentManager {
        pub async fn new(c: Config) -> Result<Self> {
            Ok(Self {
                config: c.agent_manager,
                agents: HashMap::new(),
            })
        }

        pub async fn start(&mut self) -> Result<()> {
            tracing::info!(
                "AgentManager started (max_agents={}, auto_restart={})",
                self.config.max_agents,
                self.config.auto_restart
            );
            Ok(())
        }

        pub async fn shutdown(&mut self) -> Result<()> {
            tracing::info!("AgentManager shutting down, stopping {} agents", self.agents.len());
            self.agents.clear();
            Ok(())
        }

        pub fn register(&mut self, name: &str) -> Result<()> {
            anyhow::ensure!(
                self.agents.len() < self.config.max_agents,
                "Agent limit reached ({})",
                self.config.max_agents
            );
            self.agents.insert(name.to_string(), AgentRecord {
                name: name.to_string(),
                status: AgentStatus::Stopped,
                pid: None,
                restart_count: 0,
            });
            Ok(())
        }

        pub fn set_running(&mut self, name: &str, pid: u32) {
            if let Some(rec) = self.agents.get_mut(name) {
                rec.status = AgentStatus::Running;
                rec.pid = Some(pid);
            }
        }

        pub fn mark_stopped(&mut self, name: &str) {
            if let Some(rec) = self.agents.get_mut(name) {
                rec.status = AgentStatus::Stopped;
                rec.pid = None;
                if self.config.auto_restart {
                    rec.restart_count += 1;
                }
            }
        }

        pub fn agent_count(&self) -> usize {
            self.agents.len()
        }
    }
}

pub mod scheduler {
    use super::SchedulerConfig;
    use anyhow::Result;

    pub struct Scheduler {
        config: SchedulerConfig,
    }

    impl Scheduler {
        pub fn new(config: SchedulerConfig) -> Self {
            Self { config }
        }

        pub fn algorithm(&self) -> &str {
            &self.config.algorithm
        }

        pub fn time_slice_ms(&self) -> u64 {
            self.config.time_slice_ms
        }

        pub fn within_cpu_budget(&self, cpu_percent: u32) -> bool {
            cpu_percent <= self.config.max_cpu_percent
        }

        pub fn within_memory_budget(&self, memory_mb: u64) -> bool {
            memory_mb <= self.config.max_memory_mb
        }
    }
}

pub mod monitoring {
    use super::MonitoringConfig;
    use anyhow::Result;

    pub struct Monitor {
        config: MonitoringConfig,
    }

    impl Monitor {
        pub fn new(config: MonitoringConfig) -> Self {
            Self { config }
        }

        pub fn is_enabled(&self) -> bool {
            self.config.enabled
        }

        pub fn metrics_port(&self) -> u16 {
            self.config.metrics_port
        }

        pub fn log_level(&self) -> &str {
            &self.config.log_level
        }

        pub async fn start(&self) -> Result<()> {
            if self.config.enabled {
                tracing::info!(
                    "Monitoring started on port {} (log_level={})",
                    self.config.metrics_port,
                    self.config.log_level
                );
            }
            Ok(())
        }
    }
}
