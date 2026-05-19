//! Agent management commands

use anyhow::Result;
use colored::*;

use crate::client::KernelClient;

pub async fn list(client: &KernelClient, detailed: bool) -> Result<()> {
    println!("{}", "🤖 Listing agents...".cyan().bold());
    
    let agents = client.list_agents()?;
    
    if agents.is_empty() {
        println!("{}", "No agents registered.".yellow());
        return Ok(());
    }

    println!("\n{:<20} {:<12} {:<10} {:<15} {:<12}", 
        "NAME".bold(), "STATUS".bold(), "PID".bold(), 
        "UPTIME".bold(), "RESTARTS".bold());
    println!("{}", "─".repeat(75));

    for agent in agents {
        let status_colored = match agent.status.as_str() {
            "Running" => agent.status.green(),
            "Stopped" => agent.status.red(),
            "Starting" => agent.status.yellow(),
            "Stopping" => agent.status.yellow(),
            _ => agent.status.white(),
        };

        let pid_str = agent.pid.map_or("N/A".to_string(), |p| p.to_string());
        let uptime_str = agent.uptime
            .map_or("N/A".to_string(), |u| format!("{}s", u));

        println!("{:<20} {:<12} {:<10} {:<15} {:<12}",
            agent.name,
            status_colored,
            pid_str,
            uptime_str,
            agent.restart_count
        );

        if detailed {
            println!("  Priority: {}", agent.priority);
        }
    }

    println!();
    Ok(())
}

pub async fn start(client: &KernelClient, name: &str) -> Result<()> {
    println!("{} {}", "🚀 Starting agent:".cyan().bold(), name.green());
    
    client.start_agent(name)?;
    
    println!("{}", "✅ Agent started successfully!".green().bold());
    Ok(())
}

pub async fn stop(client: &KernelClient, name: &str, force: bool) -> Result<()> {
    let action = if force { "Force stopping" } else { "Stopping" };
    println!("{} {}", format!("🛑 {}:", action).cyan().bold(), name.red());
    
    client.stop_agent(name, force)?;
    
    println!("{}", "✅ Agent stopped successfully!".green().bold());
    Ok(())
}

pub async fn restart(client: &KernelClient, name: &str) -> Result<()> {
    println!("{} {}", "🔄 Restarting agent:".cyan().bold(), name.yellow());
    
    // Stop then start
    client.stop_agent(name, false)?;
    tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;
    client.start_agent(name)?;
    
    println!("{}", "✅ Agent restarted successfully!".green().bold());
    Ok(())
}

pub async fn status(client: &KernelClient, name: &str) -> Result<()> {
    println!("{} {}", "📊 Agent status:".cyan().bold(), name.green());
    
    let info = client.get_agent_status(name)?;
    
    println!("\n{:<20}: {}", "Name".bold(), info.name);
    
    let status_colored = match info.status.as_str() {
        "Running" => info.status.green(),
        "Stopped" => info.status.red(),
        _ => info.status.yellow(),
    };
    println!("{:<20}: {}", "Status".bold(), status_colored);
    
    if let Some(pid) = info.pid {
        println!("{:<20}: {}", "PID".bold(), pid);
    }
    
    if let Some(uptime) = info.uptime {
        println!("{:<20}: {}s", "Uptime".bold(), uptime);
    }
    
    println!("{:<20}: {}", "Restart Count".bold(), info.restart_count);
    println!("{:<20}: {}", "Priority".bold(), info.priority);
    
    println!();
    Ok(())
}

pub async fn logs(_client: &KernelClient, name: &str, follow: bool, lines: usize) -> Result<()> {
    println!("{} {} (last {} lines)",
        "📜 Agent logs:".cyan().bold(), name.green(), lines);

    let log_path = format!("/var/log/neurolinux/{}.log", name);

    // Print last N lines
    match std::fs::read_to_string(&log_path) {
        Ok(content) => {
            let all_lines: Vec<&str> = content.lines().collect();
            let start = all_lines.len().saturating_sub(lines);
            for line in &all_lines[start..] {
                println!("{}", line);
            }
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => {
            println!("{}", format!("No log file at {}", log_path).yellow());
        }
        Err(e) => {
            anyhow::bail!("Could not read log file: {}", e);
        }
    }

    if follow {
        use std::io::{BufRead, BufReader, Seek, SeekFrom};

        println!("{}", "Following logs (Ctrl+C to exit)...".yellow());

        // Wait for the log file to exist
        let file = loop {
            match std::fs::File::open(&log_path) {
                Ok(f) => break f,
                Err(_) => {
                    tokio::time::sleep(tokio::time::Duration::from_millis(500)).await;
                }
            }
        };

        let mut reader = BufReader::new(file);
        reader.seek(SeekFrom::End(0))?;

        loop {
            let mut line = String::new();
            match reader.read_line(&mut line) {
                Ok(0) => {
                    tokio::time::sleep(tokio::time::Duration::from_millis(200)).await;
                }
                Ok(_) => {
                    print!("{}", line);
                }
                Err(e) => {
                    eprintln!("Log read error: {}", e);
                    break;
                }
            }
        }
    }

    Ok(())
}
