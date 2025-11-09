//! NeuroKernel - Agent Process Manager for NeuroLinux
use anyhow::Result;
use clap::Parser;
use std::collections::HashMap;
use std::path::PathBuf;
use tracing::{info, warn};
use tracing_subscriber;

mod agent_manager;
mod scheduler;
mod monitoring;
mod config;
mod ipc;

use agent_manager::{AgentManager, AgentConfig, AgentPriority, ResourceLimits};
use scheduler::Scheduler;
use ipc::{ZeroMQHandler, SharedMemoryPool};

#[derive(Parser, Debug)]
#[command(author, version, about, long_about = None)]
struct Args {
    #[arg(short, long, default_value = "/etc/neurolinux/neurokernel.toml")]
    config: String,
    #[arg(short, long)]
    debug: bool,
}

#[tokio::main]
async fn main() -> Result<()> {
    let args = Args::parse();

    tracing_subscriber::fmt()
        .with_max_level(if args.debug {
            tracing::Level::DEBUG
        } else {
            tracing::Level::INFO
        })
        .init();

    info!("=== NeuroKernel Starting ===");
    info!("Version: {}", env!("CARGO_PKG_VERSION"));

    let (agent_manager, mut event_rx) = AgentManager::new();
    let scheduler = Scheduler::new(80.0, 4 * 1024 * 1024 * 1024);
    
    info!("Initializing IPC layer...");
    let zeromq = match ZeroMQHandler::new() {
        Ok(zmq) => {
            info!("✓ ZeroMQ initialized");
            Some(zmq)
        }
        Err(e) => {
            warn!("ZeroMQ initialization failed: {}", e);
            None
        }
    };
    
    let shared_mem = SharedMemoryPool::new(256);
    info!("✓ Shared memory pool initialized");

    info!("Registering cognitive agents...");
    
    // Determine the appropriate agent executable based on platform
    let agent_executable = if cfg!(target_os = "windows") {
        // On Windows, use a Python script or the actual agent binary
        PathBuf::from("python")
    } else {
        // On Linux, use the actual agent binary or a long-running process
        PathBuf::from("/usr/bin/python3")
    };
    
    for agent_name in ["vision", "memory", "reasoning", "emotion", "action"] {
        let (exec_path, exec_args) = if cfg!(target_os = "windows") {
            // Windows: Use Python to run agent script
            (
                PathBuf::from("python"),
                vec![
                    "-c".to_string(),
                    format!("import time; print('Agent {} started'); time.sleep(3600)", agent_name)
                ]
            )
        } else {
            // Linux: Try to use actual agent binary, fallback to sleep
            let agent_bin = PathBuf::from(format!("/usr/lib/neurolinux/agents/{}_agent", agent_name));
            if agent_bin.exists() {
                (agent_bin, vec![])
            } else {
                // Fallback to long-running process
                (PathBuf::from("/bin/sleep"), vec!["3600".to_string()])
            }
        };
        
        let config = AgentConfig {
            name: agent_name.to_string(),
            executable: exec_path,
            args: exec_args,
            env: HashMap::new(),
            working_dir: None,
            limits: ResourceLimits::default(),
            priority: AgentPriority::Normal,
            auto_restart: true,
            max_restarts: 3,
            restart_backoff: 5,
        };
        
        agent_manager.register(config)?;
        info!("✓ Registered agent: {}", agent_name);
    }

    info!("Starting agents...");
    for agent_name in ["vision", "memory", "reasoning", "emotion", "action"] {
        match agent_manager.start(agent_name).await {
            Ok(pid) => info!("✓ Started {} (PID: {})", agent_name, pid),
            Err(e) => warn!("Failed to start {}: {}", agent_name, e),
        }
    }

    let (shutdown_tx, mut shutdown_rx) = tokio::sync::mpsc::channel::<()>(1);
    
    tokio::spawn(async move {
        tokio::signal::ctrl_c().await.ok();
        warn!("Received shutdown signal");
        shutdown_tx.send(()).await.ok();
    });

    tokio::spawn(async move {
        while let Some(event) = event_rx.recv().await {
            info!("Agent event: {:?}", event);
        }
    });

    info!("NeuroKernel is running. Press Ctrl+C to stop.");
    
    shutdown_rx.recv().await;

    info!("Shutting down NeuroKernel...");
    agent_manager.shutdown().await?;
    info!("NeuroKernel stopped");

    Ok(())
}
