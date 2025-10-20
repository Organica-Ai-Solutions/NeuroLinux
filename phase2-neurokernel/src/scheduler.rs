//! Resource Scheduler
use crate::agent_manager::{AgentInfo, AgentPriority};
use anyhow::Result;
use parking_lot::RwLock;
use std::collections::{BinaryHeap, HashMap};
use std::cmp::Ordering;
use std::sync::Arc;
use sysinfo::System;
use tracing::{debug, info};

#[derive(Debug, Clone)]
pub struct ResourceAllocation {
    pub agent_name: String,
    pub cpu_percent: f32,
    pub memory_bytes: u64,
    pub priority: AgentPriority,
}

impl PartialEq for ResourceAllocation {
    fn eq(&self, other: &Self) -> bool {
        self.priority == other.priority
    }
}

impl Eq for ResourceAllocation {}

impl PartialOrd for ResourceAllocation {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

impl Ord for ResourceAllocation {
    fn cmp(&self, other: &Self) -> Ordering {
        self.priority.cmp(&other.priority)
    }
}

pub struct Scheduler {
    allocations: Arc<RwLock<HashMap<String, ResourceAllocation>>>,
    queue: Arc<RwLock<BinaryHeap<ResourceAllocation>>>,
    system: Arc<RwLock<System>>,
    total_cpu_limit: f32,
    total_memory_limit: u64,
}

impl Scheduler {
    pub fn new(cpu_limit: f32, memory_limit: u64) -> Self {
        Self {
            allocations: Arc::new(RwLock::new(HashMap::new())),
            queue: Arc::new(RwLock::new(BinaryHeap::new())),
            system: Arc::new(RwLock::new(System::new_all())),
            total_cpu_limit: cpu_limit,
            total_memory_limit: memory_limit,
        }
    }

    pub fn allocate(&self, agent: &AgentInfo) -> Result<ResourceAllocation> {
        let allocation = ResourceAllocation {
            agent_name: agent.name.clone(),
            cpu_percent: 10.0,
            memory_bytes: 128 * 1024 * 1024,
            priority: agent.priority,
        };
        self.allocations.write().insert(agent.name.clone(), allocation.clone());
        self.queue.write().push(allocation.clone());
        info!("Allocated resources for agent: {}", agent.name);
        Ok(allocation)
    }

    pub fn deallocate(&self, agent_name: &str) {
        self.allocations.write().remove(agent_name);
        info!("Deallocated resources for agent: {}", agent_name);
    }

    pub fn get_usage(&self, pid: u32) -> Option<(f32, u64)> {
        let mut system = self.system.write();
        system.refresh_all();
        let sysinfo_pid = sysinfo::Pid::from_u32(pid);
        system.process(sysinfo_pid).map(|p| {
            (p.cpu_usage(), p.memory())
        })
    }

    pub fn rebalance(&self) {
        debug!("Rebalancing resources");
    }
}
