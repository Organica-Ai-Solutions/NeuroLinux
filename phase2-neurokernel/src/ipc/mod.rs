//! Inter-Process Communication Module

pub mod zeromq;
pub mod shared_memory;

pub use zeromq::ZeroMQHandler;
pub use shared_memory::SharedMemoryPool;
