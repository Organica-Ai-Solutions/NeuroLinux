//! Shared Memory IPC for Zero-Copy Data Transfer

use anyhow::{Context, Result};
use std::sync::Arc;
use parking_lot::RwLock;
use std::collections::HashMap;
use tracing::{debug, info};

pub struct SharedMemoryPool {
    regions: Arc<RwLock<HashMap<String, Vec<u8>>>>,
    max_size: usize,
}

impl SharedMemoryPool {
    pub fn new(max_size_mb: usize) -> Self {
        Self {
            regions: Arc::new(RwLock::new(HashMap::new())),
            max_size: max_size_mb * 1024 * 1024,
        }
    }

    pub fn create_region(&self, name: &str, size: usize) -> Result<()> {
        if size > self.max_size {
            anyhow::bail!("Region size exceeds maximum");
        }
        let mut regions = self.regions.write();
        if regions.contains_key(name) {
            anyhow::bail!("Region already exists");
        }
        regions.insert(name.to_string(), vec![0u8; size]);
        info!("Created shared memory region '{}' ({} bytes)", name, size);
        Ok(())
    }

    pub fn write(&self, name: &str, offset: usize, data: &[u8]) -> Result<()> {
        let mut regions = self.regions.write();
        let region = regions.get_mut(name)
            .context("Region not found")?;
        if offset + data.len() > region.len() {
            anyhow::bail!("Write would exceed region bounds");
        }
        region[offset..offset + data.len()].copy_from_slice(data);
        debug!("Wrote {} bytes to region '{}' at offset {}", data.len(), name, offset);
        Ok(())
    }

    pub fn read(&self, name: &str, offset: usize, len: usize) -> Result<Vec<u8>> {
        let regions = self.regions.read();
        let region = regions.get(name)
            .context("Region not found")?;
        if offset + len > region.len() {
            anyhow::bail!("Read would exceed region bounds");
        }
        let data = region[offset..offset + len].to_vec();
        debug!("Read {} bytes from region '{}' at offset {}", len, name, offset);
        Ok(data)
    }

    pub fn remove_region(&self, name: &str) -> Result<()> {
        self.regions.write().remove(name)
            .context("Region not found")?;
        info!("Removed shared memory region '{}'", name);
        Ok(())
    }

    pub fn get_usage(&self) -> (usize, usize) {
        let regions = self.regions.read();
        let used: usize = regions.values().map(|v| v.len()).sum();
        (used, self.max_size)
    }
}
