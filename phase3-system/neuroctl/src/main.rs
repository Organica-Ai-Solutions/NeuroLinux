//! neuroctl - NeuroLinux System Control CLI
//!
//! A comprehensive CLI tool for managing NeuroLinux systems,
//! including agent lifecycle, monitoring, and configuration.

use anyhow::Result;
use clap::{Parser, Subcommand};
use colored::*;
use tracing::{info, Level};
use tracing_subscriber;

mod client;
mod commands;
mod ui;

use commands::{agent, config, system};

#[derive(Parser)]
#[command(
    name = "neuroctl",
    version = "0.1.0",
    about = "NeuroLinux System Control",
    long_about = "Command-line interface for managing NeuroLinux cognitive computing systems"
)]
struct Cli {
    /// Increase logging verbosity (-v, -vv, -vvv)
    #[arg(short, long, action = clap::ArgAction::Count)]
    verbose: u8,

    /// NeuroKernel socket address
    #[arg(short, long, default_value = "tcp://localhost:5559")]
    kernel_addr: String,

    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Agent management commands
    Agent {
        #[command(subcommand)]
        command: AgentCommands,
    },
    /// System-level commands
    System {
        #[command(subcommand)]
        command: SystemCommands,
    },
    /// Configuration management
    Config {
        #[command(subcommand)]
        command: ConfigCommands,
    },
}

#[derive(Subcommand)]
enum AgentCommands {
    /// List all agents
    List {
        /// Show detailed information
        #[arg(short, long)]
        detailed: bool,
    },
    /// Start an agent
    Start {
        /// Agent name
        name: String,
    },
    /// Stop an agent
    Stop {
        /// Agent name
        name: String,
        /// Force stop (SIGKILL)
        #[arg(short, long)]
        force: bool,
    },
    /// Restart an agent
    Restart {
        /// Agent name
        name: String,
    },
    /// Get agent status
    Status {
        /// Agent name
        name: String,
    },
    /// View agent logs
    Logs {
        /// Agent name
        name: String,
        /// Follow log output
        #[arg(short, long)]
        follow: bool,
        /// Number of lines to show
        #[arg(short, long, default_value = "50")]
        lines: usize,
    },
}

#[derive(Subcommand)]
enum SystemCommands {
    /// Show system status
    Status,
    /// Show resource usage
    Resources,
    /// Run health check
    Health,
    /// Show version information
    Version,
    /// Interactive monitoring dashboard
    Monitor,
}

#[derive(Subcommand)]
enum ConfigCommands {
    /// Get configuration value
    Get {
        /// Configuration key
        key: String,
    },
    /// Set configuration value
    Set {
        /// Configuration key
        key: String,
        /// Configuration value
        value: String,
    },
    /// Edit configuration file
    Edit,
    /// Validate configuration
    Validate,
    /// Show current configuration
    Show,
}

#[tokio::main]
async fn main() -> Result<()> {
    let cli = Cli::parse();

    // Initialize logging
    let log_level = match cli.verbose {
        0 => Level::ERROR,
        1 => Level::WARN,
        2 => Level::INFO,
        3 => Level::DEBUG,
        _ => Level::TRACE,
    };

    tracing_subscriber::fmt()
        .with_max_level(log_level)
        .with_target(false)
        .init();

    info!("neuroctl starting");

    // Create client for NeuroKernel communication
    let kernel_client = client::KernelClient::new(&cli.kernel_addr)?;

    // Execute command
    match cli.command {
        Commands::Agent { command } => match command {
            AgentCommands::List { detailed } => {
                agent::list(&kernel_client, detailed).await?;
            }
            AgentCommands::Start { name } => {
                agent::start(&kernel_client, &name).await?;
            }
            AgentCommands::Stop { name, force } => {
                agent::stop(&kernel_client, &name, force).await?;
            }
            AgentCommands::Restart { name } => {
                agent::restart(&kernel_client, &name).await?;
            }
            AgentCommands::Status { name } => {
                agent::status(&kernel_client, &name).await?;
            }
            AgentCommands::Logs { name, follow, lines } => {
                agent::logs(&kernel_client, &name, follow, lines).await?;
            }
        },
        Commands::System { command } => match command {
            SystemCommands::Status => {
                system::status(&kernel_client).await?;
            }
            SystemCommands::Resources => {
                system::resources(&kernel_client).await?;
            }
            SystemCommands::Health => {
                system::health(&kernel_client).await?;
            }
            SystemCommands::Version => {
                system::version(&kernel_client).await?;
            }
            SystemCommands::Monitor => {
                system::monitor(&kernel_client).await?;
            }
        },
        Commands::Config { command } => match command {
            ConfigCommands::Get { key } => {
                config::get(&kernel_client, &key).await?;
            }
            ConfigCommands::Set { key, value } => {
                config::set(&kernel_client, &key, &value).await?;
            }
            ConfigCommands::Edit => {
                config::edit(&kernel_client).await?;
            }
            ConfigCommands::Validate => {
                config::validate(&kernel_client).await?;
            }
            ConfigCommands::Show => {
                config::show(&kernel_client).await?;
            }
        },
    }

    Ok(())
}
