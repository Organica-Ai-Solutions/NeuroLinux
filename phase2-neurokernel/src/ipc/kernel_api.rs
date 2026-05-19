//! ZMQ REP socket handler for neuroctl API

use anyhow::Result;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::sync::Arc;
use tracing::{debug, error, info};

use crate::agent_manager::AgentManager;

// Mirror of neuroctl's Request/Response enums
#[derive(Debug, Deserialize)]
#[serde(tag = "type")]
enum Request {
    ListAgents,
    StartAgent { name: String },
    StopAgent { name: String, force: bool },
    GetAgentStatus { name: String },
    GetSystemInfo,
    GetConfig { key: String },
    SetConfig { key: String, value: String },
}

#[derive(Debug, Serialize)]
#[serde(tag = "status")]
enum Response {
    Success { data: Value },
    Error { message: String },
}

pub async fn run_api_server(agent_manager: Arc<AgentManager>, bind_addr: &str) -> Result<()> {
    let ctx = zmq::Context::new();
    let socket = ctx.socket(zmq::REP)?;
    socket.bind(bind_addr)?;
    info!("NeuroKernel API listening on {}", bind_addr);

    loop {
        // Receive request (blocking)
        match socket.recv_bytes(0) {
            Ok(bytes) => {
                debug!(
                    "Received API request ({} bytes)",
                    bytes.len()
                );
                let response = match serde_json::from_slice::<Request>(&bytes) {
                    Ok(req) => handle_request(req, &agent_manager).await,
                    Err(e) => Response::Error {
                        message: format!("Parse error: {}", e),
                    },
                };
                let resp_bytes = serde_json::to_vec(&response).unwrap_or_default();
                if let Err(e) = socket.send(&resp_bytes, 0) {
                    error!("Failed to send API response: {}", e);
                }
            }
            Err(e) => {
                error!("API recv error: {}", e);
            }
        }
    }
}

async fn handle_request(req: Request, mgr: &Arc<AgentManager>) -> Response {
    match req {
        Request::ListAgents => {
            let names = mgr.list_agents();
            let agents: Vec<Value> = names
                .iter()
                .filter_map(|n| mgr.get_info(n))
                .map(|info| {
                    serde_json::json!({
                        "name": info.name,
                        "status": format!("{:?}", info.status),
                        "pid": info.pid,
                        "uptime": info.uptime.map(|u| u.as_secs()),
                        "restart_count": info.restart_count,
                        "priority": format!("{:?}", info.priority),
                    })
                })
                .collect();
            Response::Success {
                data: serde_json::json!(agents),
            }
        }
        Request::StartAgent { name } => match mgr.start(&name).await {
            Ok(pid) => Response::Success {
                data: serde_json::json!({"pid": pid}),
            },
            Err(e) => Response::Error {
                message: e.to_string(),
            },
        },
        Request::StopAgent { name, force } => match mgr.stop(&name, force).await {
            Ok(_) => Response::Success {
                data: serde_json::json!(null),
            },
            Err(e) => Response::Error {
                message: e.to_string(),
            },
        },
        Request::GetAgentStatus { name } => match mgr.get_info(&name) {
            Some(info) => Response::Success {
                data: serde_json::json!({
                    "name": info.name,
                    "status": format!("{:?}", info.status),
                    "pid": info.pid,
                    "uptime": info.uptime.map(|u| u.as_secs()),
                    "restart_count": info.restart_count,
                    "priority": format!("{:?}", info.priority),
                }),
            },
            None => Response::Error {
                message: format!("Agent '{}' not found", name),
            },
        },
        Request::GetSystemInfo => {
            let mut sys = sysinfo::System::new_all();
            sys.refresh_all();
            let load = sysinfo::System::load_average();
            Response::Success {
                data: serde_json::json!({
                    "hostname": sysinfo::System::host_name().unwrap_or_default(),
                    "kernel_version": sysinfo::System::kernel_version().unwrap_or_default(),
                    "uptime": sysinfo::System::uptime(),
                    "load_average": [load.one, load.five, load.fifteen],
                    "cpu_count": sys.cpus().len(),
                    "total_memory": sys.total_memory(),
                    "used_memory": sys.used_memory(),
                }),
            }
        }
        Request::GetConfig { key } => Response::Success {
            data: serde_json::json!(format!("<config:{}>", key)),
        },
        Request::SetConfig { key, value } => {
            info!("Config set: {} = {}", key, value);
            Response::Success {
                data: serde_json::json!(null),
            }
        }
    }
}
