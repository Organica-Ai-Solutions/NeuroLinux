//! NeuroKernel - Agent Process Manager for NeuroLinux
use anyhow::Result;
use clap::Parser;
use std::collections::HashMap;
use std::path::PathBuf;
use std::sync::Arc;
use tracing::{error, info, warn, debug};
use tracing_subscriber;

mod agent_manager;
mod scheduler;
mod monitoring;
mod config;
mod ipc;
mod hal;

use agent_manager::{AgentManager, AgentConfig, AgentPriority, ResourceLimits};
use scheduler::Scheduler;
use ipc::{ZeroMQHandler, SharedMemoryPool};
use config::Config;
use hal::NeuroHAL;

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
    
    // Load configuration
    let config = match Config::load(&args.config) {
        Ok(config) => {
            info!("✓ Configuration loaded from {}", args.config);
            config
        }
        Err(_) => {
            warn!("Failed to load configuration, using defaults");
            Config::default_config()
        }
    };

    let (agent_manager, mut event_rx) = AgentManager::new();
    let agent_manager = Arc::new(agent_manager);
    let scheduler = Scheduler::new(
        config.scheduler.max_cpu_percent as f32,
        config.scheduler.max_memory_mb as u64 * 1024 * 1024
    );
    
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
    
    let shared_mem = SharedMemoryPool::new(config.ipc.shared_memory_size_mb);
    info!("✓ Shared memory pool initialized");
    
    // Initialize hardware abstraction layer
    info!("Initializing hardware abstraction layer...");
    let hal = match NeuroHAL::init() {
        Ok(hal) => {
            info!("✓ Hardware abstraction layer initialized");
            
            // Detect sensors
            match hal.get_device_count(hal::neurohal_device_type_t_NEUROHAL_DEVICE_SENSOR) {
                Ok(count) => {
                    info!("✓ Found {} sensor devices", count);
                    for i in 0..count {
                        match hal.get_device_info(hal::neurohal_device_type_t_NEUROHAL_DEVICE_SENSOR, i) {
                            Ok(info) => {
                                let name = unsafe { std::ffi::CStr::from_ptr(info.name.as_ptr()) };
                                let vendor = unsafe { std::ffi::CStr::from_ptr(info.vendor.as_ptr()) };
                                let model = unsafe { std::ffi::CStr::from_ptr(info.model.as_ptr()) };
                                debug!("  Sensor {}: {} {} ({})", i, vendor.to_string_lossy(), 
                                       model.to_string_lossy(), name.to_string_lossy());
                            },
                            Err(e) => warn!("  Failed to get sensor info for device {}: {}", i, e),
                        }
                    }
                },
                Err(e) => warn!("Failed to get sensor count: {}", e),
            }
            
            // Detect cameras
            match hal.get_device_count(hal::neurohal_device_type_t_NEUROHAL_DEVICE_CAMERA) {
                Ok(count) => {
                    info!("✓ Found {} camera devices", count);
                    for i in 0..count {
                        match hal.get_device_info(hal::neurohal_device_type_t_NEUROHAL_DEVICE_CAMERA, i) {
                            Ok(info) => {
                                let name = unsafe { std::ffi::CStr::from_ptr(info.name.as_ptr()) };
                                let vendor = unsafe { std::ffi::CStr::from_ptr(info.vendor.as_ptr()) };
                                let model = unsafe { std::ffi::CStr::from_ptr(info.model.as_ptr()) };
                                debug!("  Camera {}: {} {} ({})", i, vendor.to_string_lossy(), 
                                       model.to_string_lossy(), name.to_string_lossy());
                            },
                            Err(e) => warn!("  Failed to get camera info for device {}: {}", i, e),
                        }
                    }
                },
                Err(e) => warn!("Failed to get camera count: {}", e),
            }
            
            Some(hal)
        },
        Err(e) => {
            warn!("Hardware abstraction layer initialization failed: {}", e);
            None
        }
    };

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

    // Spawn the neuroctl API server
    let api_manager = Arc::clone(&agent_manager);
    tokio::spawn(async move {
        if let Err(e) = ipc::kernel_api::run_api_server(api_manager, "tcp://*:5559").await {
            error!("API server error: {}", e);
        }
    });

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
    
    // Shutdown HAL if initialized
    if let Some(hal) = hal {
        match hal.shutdown() {
            Ok(_) => info!("✓ Hardware abstraction layer shutdown complete"),
            Err(e) => warn!("Hardware abstraction layer shutdown failed: {}", e),
        }
    }
    
    agent_manager.shutdown().await?;
    info!("NeuroKernel stopped");

    Ok(())
}