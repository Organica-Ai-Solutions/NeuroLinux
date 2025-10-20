//! First Contact Protocol
//! 
//! Security and authentication system for NeuroLinux

use anyhow::Result;
use clap::{Parser, Subcommand};
use std::path::PathBuf;
use tracing::{info, error, Level};

mod auth;
mod crypto;
mod boot;

#[derive(Parser)]
#[command(name = "first-contact", version = "0.1.0")]
struct Cli {
    #[arg(short, long, default_value = "/etc/neurolinux/first-contact.toml")]
    config: PathBuf,
    
    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Initialize security system
    Init,
    /// Shutdown security system
    Shutdown,
    /// Generate device keys
    Keygen {
        #[arg(short, long)]
        output: PathBuf,
    },
    /// Verify boot integrity
    Verify,
    /// Show security status
    Status,
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_max_level(Level::INFO)
        .with_target(false)
        .init();

    let cli = Cli::parse();

    match cli.command {
        Commands::Init => {
            info!("🔐 Initializing First Contact Protocol");
            boot::initialize().await?;
            info!("✅ Security system initialized");
        }
        Commands::Shutdown => {
            info!("🔐 Shutting down First Contact Protocol");
            boot::shutdown().await?;
            info!("✅ Security system shutdown complete");
        }
        Commands::Keygen { output } => {
            info!("🔑 Generating device keys");
            crypto::generate_keys(&output).await?;
            info!("✅ Keys generated at {:?}", output);
        }
        Commands::Verify => {
            info!("🔍 Verifying boot integrity");
            if boot::verify().await? {
                info!("✅ Boot verification passed");
            } else {
                error!("❌ Boot verification failed");
                std::process::exit(1);
            }
        }
        Commands::Status => {
            info!("📊 Security Status");
            auth::show_status().await?;
        }
    }

    Ok(())
}
