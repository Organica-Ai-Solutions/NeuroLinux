//! Monitoring and Health Checks
use crate::agent_manager::{AgentInfo, AgentStatus};
use anyhow::Result;
use std::time::{Duration, Instant};
use sysinfo::System;
use tracing::{debug, warn};

pub struct HealthCheck {
    last_check: Instant,
    check_interval: Duration,
    system: System,
}

impl HealthCheck {
    pub fn new(interval_secs: u64) -> Self {
        Self {
            last_check: Instant::now(),
            check_interval: Duration::from_secs(interval_secs),
            system: System::new_all(),
        }
    }

    pub fn should_check(&self) -> bool {
        self.last_check.elapsed() >= self.check_interval
    }

    pub fn check_agent(&mut self, agent: &AgentInfo) -> bool {
        if agent.status != AgentStatus::Running {
            return false;
        }
        if let Some(pid) = agent.pid {
            self.system.refresh_all();
            let sysinfo_pid = sysinfo::Pid::from_u32(pid);
            let alive = self.system.process(sysinfo_pid).is_some();
            if !alive {
                warn!("Agent {} (PID {}) not responding", agent.name, pid);
            }
            alive
        } else {
            false
        }
    }

    pub fn update(&mut self) {
        self.last_check = Instant::now();
    }
}

#[derive(Debug, Clone)]
pub struct Metrics {
    pub total_agents: usize,
    pub running_agents: usize,
    pub cpu_usage: f32,
    pub memory_usage: u64,
    pub uptime: Duration,
}
