#!/bin/bash

###############################################################################
# NeuroLinux Phase 0 - NIS Protocol Integration Setup
# Description: Sets up the development environment and integrates NIS Protocol
###############################################################################

set -e  # Exit on error

echo "======================================"
echo "NeuroLinux Phase 0 Setup"
echo "NIS Protocol Integration"
echo "======================================"
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Project paths
PROJECT_ROOT="$HOME/Desktop/NeuroLinux"
NIS_SOURCE="$HOME/Desktop/NIS_Protocol"
PHASE0_DIR="$PROJECT_ROOT/phase0-foundation"

# Check if NIS Protocol exists
if [ ! -d "$NIS_SOURCE" ]; then
    echo -e "${RED}Error: NIS Protocol not found at $NIS_SOURCE${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Found NIS Protocol at $NIS_SOURCE${NC}"

# Create symbolic link to NIS Protocol
echo ""
echo "Creating symbolic link to NIS Protocol..."
if [ -L "$PHASE0_DIR/nis_protocol" ]; then
    echo -e "${YELLOW}Link already exists, removing...${NC}"
    rm "$PHASE0_DIR/nis_protocol"
fi
ln -s "$NIS_SOURCE" "$PHASE0_DIR/nis_protocol"
echo -e "${GREEN}✓ Symbolic link created${NC}"

# Analyze NIS Protocol structure
echo ""
echo "Analyzing NIS Protocol structure..."
if [ -d "$NIS_SOURCE" ]; then
    echo "NIS Protocol Directory Structure:" > "$PHASE0_DIR/nis_analysis.txt"
    echo "=================================" >> "$PHASE0_DIR/nis_analysis.txt"
    echo "" >> "$PHASE0_DIR/nis_analysis.txt"
    tree -L 2 "$NIS_SOURCE" >> "$PHASE0_DIR/nis_analysis.txt" 2>/dev/null || \
    find "$NIS_SOURCE" -maxdepth 2 -type d >> "$PHASE0_DIR/nis_analysis.txt"
    echo -e "${GREEN}✓ Structure analysis saved to nis_analysis.txt${NC}"
fi

# Scan for Python dependencies
echo ""
echo "Scanning for Python dependencies..."
if [ -f "$NIS_SOURCE/requirements.txt" ]; then
    cp "$NIS_SOURCE/requirements.txt" "$PHASE0_DIR/nis_requirements.txt"
    echo -e "${GREEN}✓ Found requirements.txt${NC}"
elif [ -f "$NIS_SOURCE/pyproject.toml" ]; then
    cp "$NIS_SOURCE/pyproject.toml" "$PHASE0_DIR/nis_pyproject.toml"
    echo -e "${GREEN}✓ Found pyproject.toml${NC}"
else
    echo -e "${YELLOW}⚠ No Python dependency file found${NC}"
fi

# Scan for Docker configurations
echo ""
echo "Scanning for Docker configurations..."
if [ -f "$NIS_SOURCE/docker-compose.yml" ]; then
    cp "$NIS_SOURCE/docker-compose.yml" "$PHASE0_DIR/nis_docker-compose.yml"
    echo -e "${GREEN}✓ Found docker-compose.yml${NC}"
fi

if [ -f "$NIS_SOURCE/Dockerfile" ]; then
    cp "$NIS_SOURCE/Dockerfile" "$PHASE0_DIR/nis_Dockerfile"
    echo -e "${GREEN}✓ Found Dockerfile${NC}"
fi

# Create dependency map
echo ""
echo "Creating dependency map..."
cat > "$PHASE0_DIR/dependency_map.json" << 'DEPMAP'
{
  "nis_protocol_version": "3.2.x",
  "analysis_date": "2025-10-18",
  "dependencies": {
    "core_services": {
      "fastapi": "Web framework for APIs",
      "redis": "In-memory data store",
      "kafka": "Event streaming platform",
      "postgresql": "Relational database (if used)",
      "mongodb": "Document database (if used)"
    },
    "ai_ml_frameworks": {
      "pytorch": "Deep learning framework",
      "transformers": "HuggingFace transformers",
      "langchain": "LLM application framework",
      "langgraph": "Agent workflow framework",
      "sentence_transformers": "Embedding models"
    },
    "vector_databases": {
      "chromadb": "Vector database",
      "pinecone": "Cloud vector database",
      "qdrant": "Vector search engine",
      "faiss": "Facebook AI similarity search"
    },
    "cognitive_modules": {
      "vision": "Multi-modal perception",
      "memory": "Episodic/semantic memory",
      "reasoning": "KAN-based reasoning",
      "emotion": "Affective computing",
      "action": "Action planning"
    },
    "infrastructure": {
      "docker": "Containerization",
      "kubernetes": "Orchestration (optional)",
      "nginx": "Reverse proxy",
      "prometheus": "Monitoring",
      "grafana": "Visualization"
    }
  },
  "migration_targets": {
    "redis_kafka": "→ ZeroMQ / Shared Memory",
    "docker": "→ systemd services",
    "fastapi": "→ Embedded service"
  },
  "next_steps": [
    "Analyze codebase structure",
    "Document API endpoints",
    "Create bridge layer design",
    "Plan service migration strategy"
  ]
}
DEPMAP

echo -e "${GREEN}✓ Dependency map created${NC}"

# Create integration plan
echo ""
echo "Creating integration plan..."
cat > "$PHASE0_DIR/integration_plan.md" << 'INTPLAN'
# NeuroLinux Integration Plan

## Phase 0: NIS Protocol Foundation

### 1. Architecture Analysis

#### Current NIS Protocol Architecture
- **API Layer**: FastAPI-based REST APIs
- **Message Queue**: Redis + Kafka for event streaming
- **Cognitive Modules**: Vision, Memory, Reasoning, Emotion, Action
- **Storage**: Vector databases + traditional databases
- **Deployment**: Docker containers

#### Target NeuroLinux Architecture
- **Kernel Layer**: Custom neurokernel for agent management
- **IPC**: ZeroMQ or shared memory (replaces Redis/Kafka)
- **Service Model**: systemd services (replaces Docker)
- **Storage**: Embedded databases (SQLite, RocksDB)
- **Hardware Interface**: NeuroHAL for direct I/O access

### 2. Migration Strategy

#### Phase 0.1: Analysis (Week 1)
- [ ] Document all NIS Protocol services
- [ ] Map API endpoints
- [ ] Identify external dependencies
- [ ] Create service dependency graph
- [ ] Analyze resource requirements

#### Phase 0.2: Bridge Development (Week 2)
- [ ] Design NIS Bridge API
- [ ] Implement service orchestrator
- [ ] Create IPC abstraction layer
- [ ] Add monitoring hooks
- [ ] Write integration tests

### 3. Bridge Layer Design

```
┌────────────────────────────────────────┐
│         NeuroKernel (Future)           │
├────────────────────────────────────────┤
│         NIS Bridge Layer               │
│  ┌──────────────────────────────────┐  │
│  │  Service Orchestrator            │  │
│  │  - Start/stop NIS services       │  │
│  │  - Health monitoring             │  │
│  │  - Resource management           │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │  API Gateway                     │  │
│  │  - REST → IPC translation        │  │
│  │  - Request routing               │  │
│  │  - Authentication                │  │
│  └──────────────────────────────────┘  │
│  ┌──────────────────────────────────┐  │
│  │  IPC Handler                     │  │
│  │  - ZeroMQ sockets                │  │
│  │  - Shared memory management      │  │
│  │  - Message serialization         │  │
│  └──────────────────────────────────┘  │
├────────────────────────────────────────┤
│         NIS Protocol v3.2.x            │
│  Vision │ Memory │ Reasoning │ etc.    │
└────────────────────────────────────────┘
```

### 4. Key Integration Points

#### 4.1 Service Discovery
- Replace Docker service discovery with systemd
- Use D-Bus for inter-service communication
- Implement health check endpoints

#### 4.2 Message Queuing
- Migrate Redis pub/sub → ZeroMQ pub/sub
- Migrate Kafka topics → ZeroMQ topics or shared memory
- Maintain message format compatibility

#### 4.3 Storage
- Evaluate vector database options for embedded use
- Consider FAISS for local vector search
- Use SQLite for relational data
- RocksDB for key-value storage

#### 4.4 API Exposure
- Maintain FastAPI compatibility initially
- Gradually migrate to kernel-level APIs
- Support gRPC for efficient communication

### 5. Development Workflow

```bash
# 1. Analyze NIS Protocol
cd phase0-foundation/nis_protocol
./analyze_codebase.sh

# 2. Run NIS Protocol (baseline)
docker-compose up -d

# 3. Develop bridge layer
cd ../
python nis_bridge_api.py

# 4. Test integration
./test_integration.sh

# 5. Document findings
vim integration_report.md
```

### 6. Success Criteria

- [ ] Complete documentation of NIS architecture
- [ ] Working bridge layer prototype
- [ ] Dependency map with migration paths
- [ ] Integration test suite passing
- [ ] Performance baseline established

### 7. Risk Mitigation

| Risk | Mitigation |
|------|------------|
| Performance degradation | Benchmark at each migration step |
| Service incompatibility | Maintain backward compatibility layer |
| Data loss during migration | Comprehensive backup strategy |
| Hardware limitations | Profile and optimize critical paths |

### 8. Next Phase Preparation

- Yocto Project environment setup
- meta-neurolinux layer design
- Build recipe creation
- Target hardware acquisition (Jetson, RPi)

## Timeline

**Start Date**: October 18, 2025  
**End Date**: November 1, 2025  
**Duration**: 2 weeks

## Resources

- NIS Protocol source: `~/Desktop/NIS_Protocol`
- NeuroLinux project: `~/Desktop/NeuroLinux`
- Documentation: `phase0-foundation/docs/`
INTPLAN

echo -e "${GREEN}✓ Integration plan created${NC}"

# Create initial bridge API skeleton
echo ""
echo "Creating NIS Bridge API skeleton..."
cat > "$PHASE0_DIR/nis_bridge_api.py" << 'BRIDGEAPI'
#!/usr/bin/env python3
"""
NeuroLinux Phase 0 - NIS Bridge API
Provides abstraction layer between NIS Protocol and NeuroLinux kernel
"""

import asyncio
import logging
from typing import Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ServiceStatus(Enum):
    """Service status enumeration"""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class ServiceInfo:
    """Information about a NIS service"""
    name: str
    status: ServiceStatus
    pid: Optional[int] = None
    uptime: Optional[float] = None
    resource_usage: Optional[Dict[str, Any]] = None


class NISBridgeAPI:
    """
    Bridge layer between NIS Protocol and NeuroLinux
    
    This class provides:
    - Service orchestration
    - API gateway functionality
    - IPC handling
    - Resource management
    """
    
    def __init__(self):
        self.services: Dict[str, ServiceInfo] = {}
        self.initialized = False
        logger.info("NIS Bridge API initialized")
    
    async def initialize(self):
        """Initialize the bridge layer"""
        logger.info("Initializing NIS Bridge...")
        
        # TODO: Connect to NIS Protocol services
        # TODO: Set up IPC channels
        # TODO: Initialize monitoring
        
        self.initialized = True
        logger.info("NIS Bridge initialized successfully")
    
    async def start_service(self, service_name: str) -> bool:
        """Start a NIS service"""
        logger.info(f"Starting service: {service_name}")
        
        # TODO: Implement service startup logic
        self.services[service_name] = ServiceInfo(
            name=service_name,
            status=ServiceStatus.STARTING
        )
        
        # Simulate startup
        await asyncio.sleep(1)
        self.services[service_name].status = ServiceStatus.RUNNING
        
        logger.info(f"Service {service_name} started successfully")
        return True
    
    async def stop_service(self, service_name: str) -> bool:
        """Stop a NIS service"""
        logger.info(f"Stopping service: {service_name}")
        
        if service_name not in self.services:
            logger.warning(f"Service {service_name} not found")
            return False
        
        self.services[service_name].status = ServiceStatus.STOPPING
        
        # TODO: Implement graceful shutdown
        await asyncio.sleep(1)
        self.services[service_name].status = ServiceStatus.STOPPED
        
        logger.info(f"Service {service_name} stopped successfully")
        return True
    
    def get_service_status(self, service_name: str) -> Optional[ServiceInfo]:
        """Get status of a service"""
        return self.services.get(service_name)
    
    def list_services(self) -> Dict[str, ServiceInfo]:
        """List all services"""
        return self.services
    
    async def forward_request(self, service: str, method: str, params: Dict[str, Any]) -> Any:
        """Forward API request to NIS Protocol service"""
        logger.info(f"Forwarding request: {service}.{method}")
        
        # TODO: Implement request routing
        # TODO: Handle IPC communication
        # TODO: Return response
        
        return {"status": "success", "message": "Request forwarded"}
    
    async def shutdown(self):
        """Shutdown the bridge layer"""
        logger.info("Shutting down NIS Bridge...")
        
        # Stop all services
        for service_name in list(self.services.keys()):
            await self.stop_service(service_name)
        
        self.initialized = False
        logger.info("NIS Bridge shutdown complete")


async def main():
    """Main entry point for testing"""
    logger.info("=== NeuroLinux NIS Bridge API ===")
    
    # Create bridge instance
    bridge = NISBridgeAPI()
    
    try:
        # Initialize
        await bridge.initialize()
        
        # Start some test services
        await bridge.start_service("vision")
        await bridge.start_service("memory")
        await bridge.start_service("reasoning")
        
        # List services
        services = bridge.list_services()
        logger.info(f"Running services: {list(services.keys())}")
        
        # Test request forwarding
        response = await bridge.forward_request(
            service="vision",
            method="process_image",
            params={"image_path": "/test/image.jpg"}
        )
        logger.info(f"Response: {response}")
        
        # Keep running
        logger.info("Bridge is running. Press Ctrl+C to stop.")
        await asyncio.sleep(10)
        
    except KeyboardInterrupt:
        logger.info("Received interrupt signal")
    finally:
        await bridge.shutdown()


if __name__ == "__main__":
    asyncio.run(main())
BRIDGEAPI

chmod +x "$PHASE0_DIR/nis_bridge_api.py"
echo -e "${GREEN}✓ NIS Bridge API created${NC}"

# Create analysis script
echo ""
echo "Creating analysis script..."
cat > "$PHASE0_DIR/analyze_codebase.sh" << 'ANALYZE'
#!/bin/bash

###############################################################################
# NIS Protocol Codebase Analysis Script
###############################################################################

NIS_DIR="$HOME/Desktop/NIS_Protocol"
OUTPUT_DIR="$HOME/Desktop/NeuroLinux/phase0-foundation"

echo "Analyzing NIS Protocol codebase..."
echo ""

# Count Python files
echo "=== Python Files ==="
find "$NIS_DIR" -name "*.py" -type f | wc -l

# List main modules
echo ""
echo "=== Main Modules ==="
find "$NIS_DIR" -maxdepth 2 -type d | grep -v "__pycache__" | grep -v ".git"

# Find configuration files
echo ""
echo "=== Configuration Files ==="
find "$NIS_DIR" -name "*.yml" -o -name "*.yaml" -o -name "*.toml" -o -name "*.json" | head -20

# Find API endpoints
echo ""
echo "=== FastAPI Endpoints ==="
grep -r "@app\." "$NIS_DIR" --include="*.py" | head -20

# Find Docker files
echo ""
echo "=== Docker Files ==="
find "$NIS_DIR" -name "Dockerfile" -o -name "docker-compose*"

echo ""
echo "Analysis complete. Check $OUTPUT_DIR/nis_analysis.txt for details."
ANALYZE

chmod +x "$PHASE0_DIR/analyze_codebase.sh"
echo -e "${GREEN}✓ Analysis script created${NC}"

# Summary
echo ""
echo "======================================"
echo "Phase 0 Setup Complete!"
echo "======================================"
echo ""
echo "Created files:"
echo "  - nis_protocol (symlink to NIS Protocol)"
echo "  - dependency_map.json"
echo "  - integration_plan.md"
echo "  - nis_bridge_api.py"
echo "  - analyze_codebase.sh"
echo "  - nis_analysis.txt"
echo ""
echo "Next steps:"
echo "  1. Review integration_plan.md"
echo "  2. Run ./analyze_codebase.sh for detailed analysis"
echo "  3. Test NIS Bridge API: python nis_bridge_api.py"
echo "  4. Document findings and proceed to Phase 1"
echo ""
echo -e "${GREEN}Ready to begin Phase 0 development!${NC}"
