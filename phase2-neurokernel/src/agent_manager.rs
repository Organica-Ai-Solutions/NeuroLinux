//! Simplified Agent Manager - Working Version
use anyhow::{Context, Result};
use nix::sys::signal::{self, Signal};
use nix::unistd::Pid;
use parking_lot::RwLock;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tokio::sync::mpsc;
use tracing::{error, info, warn};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum AgentStatus {
    Stopped,
    Starting,
    Running,
    Stopping,
    Error,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum AgentPriority {
    Low = 0,
    Normal = 1,
    High = 2,
    Critical = 3,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ResourceLimits {
    pub max_memory_bytes: Option<u64>,
    pub cpu_percent: Option<u32>,
    pub max_fds: Option<u32>,
}

impl Default for ResourceLimits {
    fn default() -> Self {
        Self {
            max_memory_bytes: Some(512 * 1024 * 1024),
            cpu_percent: Some(80),
            max_fds: Some(1024),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentConfig {
    pub name: String,
    pub executable: PathBuf,
    pub args: Vec<String>,
    pub env: HashMap<String, String>,
    pub working_dir: Option<PathBuf>,
    pub limits: ResourceLimits,
    pub priority: AgentPriority,
    pub auto_restart: bool,
    pub max_restarts: u32,
    pub restart_backoff: u64,
}

#[derive(Debug)]
pub struct AgentInstance {
    pub config: AgentConfig,
    pub status: AgentStatus,
    pub pid: Option<u32>,
    pub process: Option<Child>,
    pub start_time: Option<Instant>,
    pub restart_count: u32,
}

impl AgentInstance {
    fn new(config: AgentConfig) -> Self {
        Self {
            config,
            status: AgentStatus::Stopped,
            pid: None,
            process: None,
            start_time: None,
            restart_count: 0,
        }
    }

    fn uptime(&self) -> Option<Duration> {
        self.start_time.map(|start| start.elapsed())
    }
}

pub struct AgentManager {
    agents: Arc<RwLock<HashMap<String, AgentInstance>>>,
    event_tx: mpsc::UnboundedSender<AgentEvent>,
}

#[derive(Debug, Clone)]
pub enum AgentEvent {
    Started { name: String, pid: u32 },
    Stopped { name: String, exit_code: Option<i32> },
}

impl AgentManager {
    pub fn new() -> (Self, mpsc::UnboundedReceiver<AgentEvent>) {
        let (event_tx, event_rx) = mpsc::unbounded_channel();
        let manager = Self {
            agents: Arc::new(RwLock::new(HashMap::new())),
            event_tx,
        };
        (manager, event_rx)
    }

    pub fn register(&self, config: AgentConfig) -> Result<()> {
        let name = config.name.clone();
        let mut agents = self.agents.write();
        if agents.contains_key(&name) {
            anyhow::bail!("Agent {} already registered", name);
        }
        agents.insert(name.clone(), AgentInstance::new(config));
        info!("Registered agent: {}", name);
        Ok(())
    }

    pub async fn start(&self, name: &str) -> Result<u32> {
        info!("Starting agent: {}", name);
        
        let config = {
            let agents = self.agents.read();
            agents.get(name).context("Agent not found")?.config.clone()
        };

        let mut command = Command::new(&config.executable);
        command
            .args(&config.args)
            .envs(&config.env)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped());

        if let Some(ref dir) = config.working_dir {
            command.current_dir(dir);
        }

        let child = command.spawn().context("Failed to spawn agent process")?;
        let pid = child.id();

        {
            let mut agents = self.agents.write();
            if let Some(agent) = agents.get_mut(name) {
                agent.pid = Some(pid);
                agent.process = Some(child);
                agent.status = AgentStatus::Running;
                agent.start_time = Some(Instant::now());
            }
        }

        info!("Agent {} started with PID {}", name, pid);
        let _ = self.event_tx.send(AgentEvent::Started {
            name: name.to_string(),
            pid,
        });

        Ok(pid)
    }

    pub async fn stop(&self, name: &str, force: bool) -> Result<()> {
        info!("Stopping agent: {} (force: {})", name, force);

        let pid = {
            let mut agents = self.agents.write();
            let agent = agents.get_mut(name).context("Agent not found")?;
            if agent.status == AgentStatus::Stopped {
                return Ok(());
            }
            agent.status = AgentStatus::Stopping;
            agent.pid
        };

        if let Some(pid) = pid {
            let signal = if force { Signal::SIGKILL } else { Signal::SIGTERM };
            let _ = signal::kill(Pid::from_raw(pid as i32), signal);
            tokio::time::sleep(Duration::from_millis(500)).await;
        }

        {
            let mut agents = self.agents.write();
            if let Some(agent) = agents.get_mut(name) {
                agent.status = AgentStatus::Stopped;
                agent.pid = None;
                agent.process = None;
            }
        }

        info!("Agent {} stopped", name);
        Ok(())
    }

    pub fn get_status(&self, name: &str) -> Option<AgentStatus> {
        self.agents.read().get(name).map(|a| a.status)
    }

    pub fn get_pid(&self, name: &str) -> Option<u32> {
        self.agents.read().get(name).and_then(|a| a.pid)
    }

    pub fn list_agents(&self) -> Vec<String> {
        self.agents.read().keys().cloned().collect()
    }

    pub fn get_info(&self, name: &str) -> Option<AgentInfo> {
        self.agents.read().get(name).map(|agent| {
            AgentInfo {
                name: agent.config.name.clone(),
                status: agent.status,
                pid: agent.pid,
                uptime: agent.uptime(),
                restart_count: agent.restart_count,
                priority: agent.config.priority,
            }
        })
    }

    pub async fn shutdown(&self) -> Result<()> {
        info!("Shutting down agent manager");
        let agent_names: Vec<String> = self.list_agents();
        for name in agent_names {
            if let Err(e) = self.stop(&name, true).await {
                error!("Failed to stop agent {}: {}", name, e);
            }
        }
        info!("Agent manager shutdown complete");
        Ok(())
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentInfo {
    pub name: String,
    pub status: AgentStatus,
    pub pid: Option<u32>,
    pub uptime: Option<Duration>,
    pub restart_count: u32,
    pub priority: AgentPriority,
}
