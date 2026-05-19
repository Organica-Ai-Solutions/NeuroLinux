//! Simplified Agent Manager - Working Version
use anyhow::{Context, Result};
use chrono;
use nix::sys::signal::{self, Signal};
use nix::unistd::Pid;
use parking_lot::RwLock;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::path::PathBuf;
use std::process::Stdio;
use std::sync::Arc;
use std::time::{Duration, Instant};
use tokio::io::{AsyncBufReadExt, BufReader};
use tokio::process::{Child, Command};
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
    pub agents: Arc<RwLock<HashMap<String, AgentInstance>>>,
    pub event_tx: mpsc::UnboundedSender<AgentEvent>,
}

#[derive(Debug, Clone)]
pub enum AgentEvent {
    Started { name: String, pid: u32 },
    Stopped { name: String, exit_code: Option<i32> },
    Restarting { name: String, attempt: u32 },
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

        let mut child = command.spawn().context("Failed to spawn agent process")?;
        let pid = child.id().unwrap_or(0);

        // Extract stdout/stderr handles before moving child into AgentInstance
        let stdout = child.stdout.take();
        let stderr = child.stderr.take();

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

        // Spawn stdout log forwarder
        let name_owned = name.to_string();
        if let Some(stdout) = stdout {
            let log_name = name_owned.clone();
            tokio::spawn(async move {
                let log_dir = std::path::Path::new("/var/log/neurolinux");
                let _ = tokio::fs::create_dir_all(log_dir).await;
                let log_path = log_dir.join(format!("{}.log", log_name));
                let reader = BufReader::new(stdout);
                let mut lines = reader.lines();
                if let Ok(mut f) = tokio::fs::OpenOptions::new()
                    .create(true)
                    .append(true)
                    .open(&log_path)
                    .await
                {
                    use tokio::io::AsyncWriteExt;
                    while let Ok(Some(line)) = lines.next_line().await {
                        let entry = format!(
                            "[{}][stdout] {}\n",
                            chrono::Local::now().format("%Y-%m-%dT%H:%M:%S"),
                            line
                        );
                        let _ = f.write_all(entry.as_bytes()).await;
                    }
                }
            });
        }

        // Spawn stderr log forwarder
        if let Some(stderr) = stderr {
            let log_name = name_owned.clone();
            tokio::spawn(async move {
                let log_dir = std::path::Path::new("/var/log/neurolinux");
                let _ = tokio::fs::create_dir_all(log_dir).await;
                let log_path = log_dir.join(format!("{}.log", log_name));
                let reader = BufReader::new(stderr);
                let mut lines = reader.lines();
                if let Ok(mut f) = tokio::fs::OpenOptions::new()
                    .create(true)
                    .append(true)
                    .open(&log_path)
                    .await
                {
                    use tokio::io::AsyncWriteExt;
                    while let Ok(Some(line)) = lines.next_line().await {
                        let entry = format!(
                            "[{}][stderr] {}\n",
                            chrono::Local::now().format("%Y-%m-%dT%H:%M:%S"),
                            line
                        );
                        let _ = f.write_all(entry.as_bytes()).await;
                    }
                }
            });
        }

        // Spawn watchdog task to monitor process exit and handle restart
        let agents_watch = Arc::clone(&self.agents);
        let event_tx_watch = self.event_tx.clone();
        let name_watch = name_owned.clone();

        tokio::spawn(async move {
            loop {
                tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;

                let (exited, exit_code, should_restart, restart_count, backoff) = {
                    let mut agents = agents_watch.write();
                    if let Some(agent) = agents.get_mut(&name_watch) {
                        if let Some(ref mut child) = agent.process {
                            match child.try_wait() {
                                Ok(Some(status)) => {
                                    let code = status.code();
                                    agent.status = AgentStatus::Error;
                                    agent.pid = None;
                                    let should_restart = agent.config.auto_restart
                                        && agent.restart_count < agent.config.max_restarts;
                                    agent.restart_count += 1;
                                    (
                                        true,
                                        code,
                                        should_restart,
                                        agent.restart_count,
                                        agent.config.restart_backoff,
                                    )
                                }
                                Ok(None) => (false, None, false, 0, 0),
                                Err(_) => (true, None, false, 0, 0),
                            }
                        } else {
                            break;
                        }
                    } else {
                        break;
                    }
                };

                if exited {
                    warn!("Agent {} exited with code {:?}", name_watch, exit_code);
                    let _ = event_tx_watch.send(AgentEvent::Stopped {
                        name: name_watch.clone(),
                        exit_code,
                    });

                    if should_restart {
                        warn!(
                            "Auto-restarting {} (attempt {})",
                            name_watch, restart_count
                        );
                        let _ = event_tx_watch.send(AgentEvent::Restarting {
                            name: name_watch.clone(),
                            attempt: restart_count,
                        });
                        tokio::time::sleep(tokio::time::Duration::from_secs(backoff)).await;

                        let config = {
                            agents_watch
                                .read()
                                .get(&name_watch)
                                .map(|a| a.config.clone())
                        };
                        if let Some(cfg) = config {
                            let mut command = tokio::process::Command::new(&cfg.executable);
                            command
                                .args(&cfg.args)
                                .envs(&cfg.env)
                                .stdin(Stdio::null())
                                .stdout(Stdio::piped())
                                .stderr(Stdio::piped());
                            if let Some(ref dir) = cfg.working_dir {
                                command.current_dir(dir);
                            }
                            if let Ok(mut child) = command.spawn() {
                                let new_pid = child.id().unwrap_or(0);

                                // Redirect stdout to log on restart
                                if let Some(stdout) = child.stdout.take() {
                                    let log_path = format!(
                                        "/var/log/neurolinux/{}.log",
                                        name_watch
                                    );
                                    let name_for_log = name_watch.clone();
                                    tokio::spawn(async move {
                                        use tokio::io::AsyncWriteExt;
                                        let reader = BufReader::new(stdout);
                                        let mut lines = reader.lines();
                                        if let Ok(mut f) = tokio::fs::OpenOptions::new()
                                            .create(true)
                                            .append(true)
                                            .open(&log_path)
                                            .await
                                        {
                                            while let Ok(Some(line)) = lines.next_line().await {
                                                let entry = format!(
                                                    "[{}][stdout] {}\n",
                                                    chrono::Local::now()
                                                        .format("%Y-%m-%dT%H:%M:%S"),
                                                    line
                                                );
                                                let _ = f.write_all(entry.as_bytes()).await;
                                            }
                                        }
                                        drop(name_for_log);
                                    });
                                }

                                // Redirect stderr to log on restart
                                if let Some(stderr) = child.stderr.take() {
                                    let log_path = format!(
                                        "/var/log/neurolinux/{}.log",
                                        name_watch
                                    );
                                    let name_for_log = name_watch.clone();
                                    tokio::spawn(async move {
                                        use tokio::io::AsyncWriteExt;
                                        let reader = BufReader::new(stderr);
                                        let mut lines = reader.lines();
                                        if let Ok(mut f) = tokio::fs::OpenOptions::new()
                                            .create(true)
                                            .append(true)
                                            .open(&log_path)
                                            .await
                                        {
                                            while let Ok(Some(line)) = lines.next_line().await {
                                                let entry = format!(
                                                    "[{}][stderr] {}\n",
                                                    chrono::Local::now()
                                                        .format("%Y-%m-%dT%H:%M:%S"),
                                                    line
                                                );
                                                let _ = f.write_all(entry.as_bytes()).await;
                                            }
                                        }
                                        drop(name_for_log);
                                    });
                                }

                                {
                                    let mut agents = agents_watch.write();
                                    if let Some(agent) = agents.get_mut(&name_watch) {
                                        agent.pid = Some(new_pid);
                                        agent.process = Some(child);
                                        agent.status = AgentStatus::Running;
                                        agent.start_time = Some(Instant::now());
                                    }
                                }
                                let _ = event_tx_watch.send(AgentEvent::Started {
                                    name: name_watch.clone(),
                                    pid: new_pid,
                                });
                                info!(
                                    "Agent {} restarted (PID {})",
                                    name_watch, new_pid
                                );
                                // Continue the watchdog loop for the new process
                                continue;
                            }
                        }
                    }
                    break;
                }
            }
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
        self.agents.read().get(name).map(|agent| AgentInfo {
            name: agent.config.name.clone(),
            status: agent.status,
            pid: agent.pid,
            uptime: agent.uptime(),
            restart_count: agent.restart_count,
            priority: agent.config.priority,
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
