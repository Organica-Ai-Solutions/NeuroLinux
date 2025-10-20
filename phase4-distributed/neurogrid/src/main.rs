use anyhow::Result;
use clap::{Parser, Subcommand};
use std::path::PathBuf;
use tracing::{info, Level};
use tracing_subscriber::FmtSubscriber;

mod config;
mod node;
mod protocol;
mod service;

#[derive(Parser)]
#[command(author, version, about, long_about = None)]
struct Cli {
    /// Optional config file path
    #[arg(short, long, value_name = "FILE")]
    config: Option<PathBuf>,

    /// Sets the log level
    #[arg(short, long, default_value = "info")]
    log_level: Level,

    #[command(subcommand)]
    command: Commands,
}

#[derive(Subcommand)]
enum Commands {
    /// Start a NeuroGrid node
    Start {
        /// Node ID (must be unique in the network)
        #[arg(short, long)]
        id: Option<String>,
        
        /// Listen address
        #[arg(short, long, default_value = "0.0.0.0:5100")]
        listen: String,
        
        /// Bootstrap nodes to connect to
        #[arg(short, long)]
        peers: Option<Vec<String>>,
    },
    
    /// Join an existing NeuroGrid network
    Join {
        /// Node to join
        #[arg(short, long)]
        peer: String,
    },
    
    /// Leave the NeuroGrid network
    Leave,
    
    /// Show network status
    Status,
}

#[tokio::main]
async fn main() -> Result<()> {
    let cli = Cli::parse();
    
    // Initialize logging
    let subscriber = FmtSubscriber::builder()
        .with_max_level(cli.log_level)
        .finish();
    tracing::subscriber::set_global_default(subscriber)?;
    
    info!("NeuroGrid v0.1.0 starting...");
    
    match cli.command {
        Commands::Start { id, listen, peers } => {
            info!("Starting NeuroGrid node...");
            let node_id = id.unwrap_or_else(|| generate_node_id());
            info!("Node ID: {}", node_id);
            info!("Listening on: {}", listen);
            
            if let Some(peer_list) = peers {
                info!("Connecting to {} peers", peer_list.len());
                for peer in peer_list {
                    info!("Peer: {}", peer);
                }
            }
            
            // Start the node
            let node = node::Node::new(node_id, listen)?;
            node.run().await?;
        },
        Commands::Join { peer } => {
            info!("Joining NeuroGrid network via {}", peer);
            // Join logic
        },
        Commands::Leave => {
            info!("Leaving NeuroGrid network");
            // Leave logic
        },
        Commands::Status => {
            info!("NeuroGrid network status");
            // Status logic
        },
    }
    
    Ok(())
}

fn generate_node_id() -> String {
    use rand::{thread_rng, Rng};
    let mut rng = thread_rng();
    format!("node-{:016x}", rng.gen::<u64>())
}
