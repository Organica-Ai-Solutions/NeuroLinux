//! NeuroKernel client for IPC communication

use anyhow::{Context, Result};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AgentInfo {
    pub name: String,
    pub status: String,
    pub pid: Option<u32>,
    pub uptime: Option<u64>,
    pub restart_count: u32,
    pub priority: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SystemInfo {
    pub hostname: String,
    pub kernel_version: String,
    pub uptime: u64,
    pub load_average: [f32; 3],
    pub cpu_count: usize,
    pub total_memory: u64,
    pub used_memory: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Request {
    ListAgents,
    StartAgent { name: String },
    StopAgent { name: String, force: bool },
    GetAgentStatus { name: String },
    GetSystemInfo,
    GetConfig { key: String },
    SetConfig { key: String, value: String },
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(tag = "status")]
pub enum Response {
    Success { data: serde_json::Value },
    Error { message: String },
}

pub struct KernelClient {
    socket: zmq::Socket,
    context: zmq::Context,
}

impl KernelClient {
    pub fn new(addr: &str) -> Result<Self> {
        let context = zmq::Context::new();
        let socket = context.socket(zmq::REQ)?;
        socket.set_rcvtimeo(5000)?; // 5 second timeout
        socket.set_sndtimeo(5000)?;
        socket.connect(addr)?;

        Ok(Self { socket, context })
    }

    pub fn send_request(&self, request: &Request) -> Result<Response> {
        // Serialize request
        let msg = serde_json::to_vec(request)?;

        // Send request
        self.socket
            .send(&msg, 0)
            .context("Failed to send request to NeuroKernel")?;

        // Receive response
        let response = self
            .socket
            .recv_bytes(0)
            .context("Failed to receive response from NeuroKernel")?;

        // Deserialize response
        let response: Response = serde_json::from_slice(&response)?;

        Ok(response)
    }

    pub fn list_agents(&self) -> Result<Vec<AgentInfo>> {
        let response = self.send_request(&Request::ListAgents)?;
        match response {
            Response::Success { data } => {
                let agents: Vec<AgentInfo> = serde_json::from_value(data)?;
                Ok(agents)
            }
            Response::Error { message } => {
                anyhow::bail!("NeuroKernel error: {}", message);
            }
        }
    }

    pub fn start_agent(&self, name: &str) -> Result<()> {
        let response = self.send_request(&Request::StartAgent {
            name: name.to_string(),
        })?;
        match response {
            Response::Success { .. } => Ok(()),
            Response::Error { message } => {
                anyhow::bail!("Failed to start agent: {}", message);
            }
        }
    }

    pub fn stop_agent(&self, name: &str, force: bool) -> Result<()> {
        let response = self.send_request(&Request::StopAgent {
            name: name.to_string(),
            force,
        })?;
        match response {
            Response::Success { .. } => Ok(()),
            Response::Error { message } => {
                anyhow::bail!("Failed to stop agent: {}", message);
            }
        }
    }

    pub fn get_agent_status(&self, name: &str) -> Result<AgentInfo> {
        let response = self.send_request(&Request::GetAgentStatus {
            name: name.to_string(),
        })?;
        match response {
            Response::Success { data } => {
                let info: AgentInfo = serde_json::from_value(data)?;
                Ok(info)
            }
            Response::Error { message } => {
                anyhow::bail!("Failed to get agent status: {}", message);
            }
        }
    }

    pub fn get_system_info(&self) -> Result<SystemInfo> {
        let response = self.send_request(&Request::GetSystemInfo)?;
        match response {
            Response::Success { data } => {
                let info: SystemInfo = serde_json::from_value(data)?;
                Ok(info)
            }
            Response::Error { message } => {
                anyhow::bail!("Failed to get system info: {}", message);
            }
        }
    }

    pub fn get_config(&self, key: &str) -> Result<String> {
        let response = self.send_request(&Request::GetConfig {
            key: key.to_string(),
        })?;
        match response {
            Response::Success { data } => {
                let value: String = serde_json::from_value(data)?;
                Ok(value)
            }
            Response::Error { message } => {
                anyhow::bail!("Failed to get config: {}", message);
            }
        }
    }

    pub fn set_config(&self, key: &str, value: &str) -> Result<()> {
        let response = self.send_request(&Request::SetConfig {
            key: key.to_string(),
            value: value.to_string(),
        })?;
        match response {
            Response::Success { .. } => Ok(()),
            Response::Error { message } => {
                anyhow::bail!("Failed to set config: {}", message);
            }
        }
    }
}
