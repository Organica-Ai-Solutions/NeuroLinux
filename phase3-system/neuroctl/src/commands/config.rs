//! Configuration management commands

use anyhow::Result;
use colored::*;
use toml;

use crate::client::KernelClient;

pub async fn get(client: &KernelClient, key: &str) -> Result<()> {
    println!("{} {}", "🔧 Getting config:".cyan().bold(), key.green());
    
    let value = client.get_config(key)?;
    
    println!("\n{} = {}", key.bold(), value);
    println!();
    Ok(())
}

pub async fn set(client: &KernelClient, key: &str, value: &str) -> Result<()> {
    println!("{} {} = {}", 
        "🔧 Setting config:".cyan().bold(), 
        key.green(), 
        value.yellow());
    
    client.set_config(key, value)?;
    
    println!("{}", "✅ Configuration updated!".green().bold());
    Ok(())
}

pub async fn edit(_client: &KernelClient) -> Result<()> {
    let config_path = "/etc/neurolinux/neurokernel.toml";

    // Create with defaults if missing
    if !std::path::Path::new(config_path).exists() {
        if let Some(parent) = std::path::Path::new(config_path).parent() {
            std::fs::create_dir_all(parent).ok();
        }
        std::fs::write(config_path, DEFAULT_CONFIG_TOML)?;
        println!("{}", "Created default config file.".green());
    }

    let editor = std::env::var("EDITOR")
        .or_else(|_| std::env::var("VISUAL"))
        .unwrap_or_else(|_| {
            for ed in &["nano", "vi", "vim"] {
                if std::process::Command::new("which")
                    .arg(ed)
                    .output()
                    .map(|o| o.status.success())
                    .unwrap_or(false)
                {
                    return ed.to_string();
                }
            }
            "vi".to_string()
        });

    println!("{} {}", "📝 Opening config in".cyan().bold(), editor.green());

    let status = std::process::Command::new(&editor)
        .arg(config_path)
        .status()?;

    if status.success() {
        println!("{}", "✅ Configuration saved.".green().bold());
    } else {
        anyhow::bail!("Editor exited with status: {}", status);
    }
    Ok(())
}

pub async fn validate(_client: &KernelClient) -> Result<()> {
    println!("{}", "✔️  Validating Configuration".cyan().bold());

    let config_path = "/etc/neurolinux/neurokernel.toml";

    match std::fs::read_to_string(config_path) {
        Ok(content) => {
            match toml::from_str::<toml::Value>(&content) {
                Ok(config) => {
                    let mut errors: Vec<String> = Vec::new();

                    for section in &["agent_manager", "scheduler", "ipc", "monitoring"] {
                        if config.get(section).is_none() {
                            errors.push(format!("Missing required section: [{}]", section));
                        }
                    }

                    if let Some(ipc) = config.get("ipc") {
                        if let Some(addr) = ipc.get("zeromq_address").and_then(|v| v.as_str()) {
                            if !addr.starts_with("tcp://") && !addr.starts_with("ipc://") {
                                errors.push(format!("Invalid IPC address '{}': must start with tcp:// or ipc://", addr));
                            }
                        }
                    }

                    if let Some(sched) = config.get("scheduler") {
                        if let Some(algo) = sched.get("algorithm").and_then(|v| v.as_str()) {
                            if !["round-robin", "priority", "deadline"].contains(&algo) {
                                errors.push(format!("Unknown scheduler algorithm '{}'. Valid: round-robin, priority, deadline", algo));
                            }
                        }
                    }

                    if errors.is_empty() {
                        println!("{}", "✅ Configuration is valid!".green().bold());
                    } else {
                        println!("{}", "❌ Configuration errors:".red().bold());
                        for err in &errors {
                            println!("  • {}", err.red());
                        }
                        anyhow::bail!("Configuration validation failed with {} error(s)", errors.len());
                    }
                }
                Err(e) => {
                    println!("{} {}", "❌ TOML parse error:".red().bold(), e);
                    anyhow::bail!("Configuration parse error: {}", e);
                }
            }
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            println!("{}", "⚠️  Config file not found — using built-in defaults.".yellow());
            println!("    Create {} to customize.", config_path);
        }
        Err(e) => {
            anyhow::bail!("Cannot read config file {}: {}", config_path, e);
        }
    }

    println!();
    Ok(())
}

pub async fn show(_client: &KernelClient) -> Result<()> {
    println!("{}", "📋 Current Configuration".cyan().bold());

    let config_path = "/etc/neurolinux/neurokernel.toml";

    match std::fs::read_to_string(config_path) {
        Ok(content) => {
            println!("\n{} {}", "File:".bold(), config_path.green());
            println!("{}", "─".repeat(60));
            println!("{}", content);
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            println!("\n{}", "Config file not found — showing built-in defaults:".yellow());
            println!("{}", "─".repeat(60));
            println!("{}", DEFAULT_CONFIG_TOML);
        }
        Err(e) => {
            anyhow::bail!("Cannot read config file {}: {}", config_path, e);
        }
    }

    println!();
    Ok(())
}

const DEFAULT_CONFIG_TOML: &str = r#"[agent_manager]
max_agents = 100
spawn_timeout_ms = 5000
health_check_interval_ms = 10000
auto_restart = true

[scheduler]
algorithm = "priority"
time_slice_ms = 100
max_cpu_percent = 80
max_memory_mb = 4096

[ipc]
backend = "zeromq"
zeromq_address = "tcp://127.0.0.1:5555"
shared_memory_size_mb = 256

[monitoring]
enabled = true
metrics_port = 9090
log_level = "info"
"#;
