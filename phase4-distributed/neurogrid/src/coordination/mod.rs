/*!
# NeuroGrid Coordination

This module contains the high-level coordination mechanisms for NeuroGrid:

- **Workload**: Distributed workload management
- **Resource**: Resource discovery and allocation
- **Task**: Distributed task execution
- **State**: Shared state management

These components build on top of the low-level protocols to provide
a complete distributed coordination system for NeuroLinux devices.
*/

pub mod resource;
pub mod state;
pub mod task;
pub mod workload;

// Re-exports
pub use resource::ResourceManager;
pub use state::StateManager;
pub use task::TaskManager;
pub use workload::WorkloadManager;
