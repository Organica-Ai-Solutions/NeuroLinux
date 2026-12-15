//! Inter-Process Communication Module

pub mod zeromq;
pub mod shared_memory;
pub mod kernel_api;

pub use zeromq::ZeroMQHandler;
pub use shared_memory::SharedMemoryPool;
