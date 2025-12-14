#!/usr/bin/env python3
"""
NeuroLinux Federated Learning Service

Enables multiple NeuroLinux devices to share training data and aggregate
learning without centralizing data - privacy-preserving model improvement.

Port: 8010
"""

import os
import json
import asyncio
import logging
import hashlib
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Set
from dataclasses import dataclass, asdict, field
from enum import Enum
from collections import defaultdict

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import httpx

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
COGNITIVE_SERVICE_URL = os.environ.get("COGNITIVE_SERVICE_URL", "http://localhost:8007")
DEVICE_ID = os.environ.get("NEUROLINUX_DEVICE_ID", str(uuid.uuid4())[:8])
FEDERATION_PORT = int(os.environ.get("FEDERATION_PORT", 8010))
DATA_DIR = Path(os.environ.get("NEUROLINUX_DATA_DIR", os.path.expanduser("~/neurolinux/data")))

try:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
except PermissionError:
    DATA_DIR = Path.home() / "neurolinux" / "data"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="NeuroLinux Federated Learning Service",
    description="Privacy-preserving distributed learning across NeuroLinux devices",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# DATA MODELS
# ============================================================================

class FederationRole(str, Enum):
    COORDINATOR = "coordinator"
    PARTICIPANT = "participant"


class AggregationStrategy(str, Enum):
    FEDAVG = "federated_averaging"
    FEDPROX = "federated_proximal"
    SCAFFOLD = "scaffold"


@dataclass
class PeerDevice:
    device_id: str
    address: str
    port: int
    last_seen: str
    capabilities: List[str] = field(default_factory=list)
    training_examples: int = 0
    model_version: str = "1.0.0"
    is_online: bool = True


@dataclass
class TrainingRound:
    round_id: str
    started_at: str
    participants: List[str]
    status: str  # waiting, training, aggregating, complete
    contributions: Dict[str, Dict] = field(default_factory=dict)
    aggregated_model: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelGradient:
    """Represents model gradients/updates for federated averaging"""
    device_id: str
    round_id: str
    gradient_hash: str
    num_examples: int
    domains: List[str]
    quality_score: float
    timestamp: str


# Global state
peers: Dict[str, PeerDevice] = {}
current_round: Optional[TrainingRound] = None
round_history: List[TrainingRound] = []
local_gradients: List[ModelGradient] = []
role: FederationRole = FederationRole.PARTICIPANT


# ============================================================================
# REQUEST MODELS
# ============================================================================

class RegisterPeerRequest(BaseModel):
    device_id: str
    address: str
    port: int = 8010
    capabilities: List[str] = []


class ShareTrainingRequest(BaseModel):
    round_id: Optional[str] = None
    domains: Optional[List[str]] = None
    differential_privacy: bool = True
    noise_multiplier: float = 0.1


class StartRoundRequest(BaseModel):
    min_participants: int = 2
    timeout_seconds: int = 300
    aggregation_strategy: AggregationStrategy = AggregationStrategy.FEDAVG


class ContributeRequest(BaseModel):
    round_id: str
    gradient_hash: str
    num_examples: int
    domains: List[str]
    quality_score: float
    encrypted_gradients: Optional[str] = None  # For secure aggregation


# ============================================================================
# PRIVACY FUNCTIONS
# ============================================================================

def add_differential_privacy(data: List[Dict], epsilon: float = 1.0) -> List[Dict]:
    """Add differential privacy noise to training data summaries"""
    import random
    
    # Don't share actual data - only share statistics with noise
    noisy_data = []
    for item in data:
        noisy_item = {
            "domain": item.get("domain"),
            "quality_score": item.get("quality", 0.5) + random.gauss(0, 1/epsilon),
            "instruction_length": len(item.get("instruction", "")) + random.randint(-10, 10),
            "output_length": len(item.get("output", "")) + random.randint(-20, 20),
            # Hash the content for deduplication without revealing it
            "content_hash": hashlib.sha256(
                (item.get("instruction", "") + item.get("output", "")).encode()
            ).hexdigest()[:16]
        }
        noisy_data.append(noisy_item)
    return noisy_data


def compute_gradient_hash(examples: List[Dict]) -> str:
    """Compute a hash representing the training contribution"""
    content = json.dumps(examples, sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()[:16]


# ============================================================================
# FEDERATION FUNCTIONS
# ============================================================================

async def discover_peers():
    """Discover other NeuroLinux devices on the network via mDNS"""
    # This would integrate with the federation_service.py mDNS discovery
    # For now, we maintain a manual peer list
    pass


async def sync_with_peer(peer: PeerDevice) -> bool:
    """Sync training metadata with a peer"""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"http://{peer.address}:{peer.port}/federation/status"
            )
            if response.status_code == 200:
                data = response.json()
                peer.training_examples = data.get("training_examples", 0)
                peer.model_version = data.get("model_version", "1.0.0")
                peer.last_seen = datetime.utcnow().isoformat()
                peer.is_online = True
                return True
    except Exception as e:
        logger.warning(f"Failed to sync with peer {peer.device_id}: {e}")
        peer.is_online = False
    return False


async def aggregate_contributions(round: TrainingRound) -> Dict[str, Any]:
    """Aggregate training contributions using federated averaging"""
    if not round.contributions:
        return {"error": "No contributions to aggregate"}
    
    total_examples = sum(c.get("num_examples", 0) for c in round.contributions.values())
    
    # Weighted average of quality scores
    weighted_quality = sum(
        c.get("quality_score", 0.5) * c.get("num_examples", 1)
        for c in round.contributions.values()
    ) / max(total_examples, 1)
    
    # Collect all domains
    all_domains = set()
    for c in round.contributions.values():
        all_domains.update(c.get("domains", []))
    
    return {
        "total_examples": total_examples,
        "num_contributors": len(round.contributions),
        "weighted_quality": weighted_quality,
        "domains_covered": list(all_domains),
        "aggregation_strategy": "federated_averaging"
    }


# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "federation-learning",
        "version": "1.0.0",
        "device_id": DEVICE_ID,
        "role": role.value,
        "peers_count": len(peers),
        "current_round": current_round.round_id if current_round else None
    }


@app.get("/federation/status")
async def federation_status():
    """Get federation status for this device"""
    # Get local training stats
    training_examples = 0
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/stats")
            if response.status_code == 200:
                data = response.json()
                training_examples = data.get("total_examples", 0)
    except:
        pass
    
    return {
        "device_id": DEVICE_ID,
        "role": role.value,
        "training_examples": training_examples,
        "model_version": "1.0.0",
        "peers": len(peers),
        "online_peers": sum(1 for p in peers.values() if p.is_online),
        "current_round": current_round.round_id if current_round else None,
        "completed_rounds": len(round_history)
    }


@app.post("/federation/register")
async def register_peer(request: RegisterPeerRequest):
    """Register a peer device"""
    peer = PeerDevice(
        device_id=request.device_id,
        address=request.address,
        port=request.port,
        last_seen=datetime.utcnow().isoformat(),
        capabilities=request.capabilities
    )
    peers[request.device_id] = peer
    
    # Try to sync with the new peer
    await sync_with_peer(peer)
    
    return {
        "status": "registered",
        "device_id": request.device_id,
        "total_peers": len(peers)
    }


@app.get("/federation/peers")
async def list_peers():
    """List all known peers"""
    return {
        "device_id": DEVICE_ID,
        "peers": [asdict(p) for p in peers.values()]
    }


@app.post("/federation/sync")
async def sync_all_peers():
    """Sync with all known peers"""
    results = {}
    for device_id, peer in peers.items():
        success = await sync_with_peer(peer)
        results[device_id] = "online" if success else "offline"
    
    return {
        "synced": sum(1 for r in results.values() if r == "online"),
        "total": len(peers),
        "results": results
    }


@app.post("/federation/round/start")
async def start_training_round(request: StartRoundRequest):
    """Start a new federated training round (coordinator only)"""
    global current_round, role
    
    if current_round and current_round.status not in ["complete", "failed"]:
        raise HTTPException(status_code=409, detail="A training round is already in progress")
    
    role = FederationRole.COORDINATOR
    
    round_id = f"round_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    current_round = TrainingRound(
        round_id=round_id,
        started_at=datetime.utcnow().isoformat(),
        participants=[DEVICE_ID],  # Coordinator participates too
        status="waiting"
    )
    
    # Notify peers about the new round
    for peer in peers.values():
        if peer.is_online:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    await client.post(
                        f"http://{peer.address}:{peer.port}/federation/round/join",
                        json={"round_id": round_id, "coordinator": DEVICE_ID}
                    )
            except:
                pass
    
    return {
        "round_id": round_id,
        "status": "started",
        "participants": current_round.participants,
        "min_participants": request.min_participants
    }


@app.post("/federation/round/join")
async def join_training_round(round_id: str, coordinator: str):
    """Join an existing training round"""
    global current_round
    
    current_round = TrainingRound(
        round_id=round_id,
        started_at=datetime.utcnow().isoformat(),
        participants=[coordinator, DEVICE_ID],
        status="joined"
    )
    
    return {
        "status": "joined",
        "round_id": round_id,
        "device_id": DEVICE_ID
    }


@app.post("/federation/contribute")
async def contribute_to_round(request: ContributeRequest):
    """Contribute local training to the current round"""
    global current_round
    
    if not current_round or current_round.round_id != request.round_id:
        raise HTTPException(status_code=404, detail="Round not found or not active")
    
    # Record the contribution
    current_round.contributions[DEVICE_ID] = {
        "gradient_hash": request.gradient_hash,
        "num_examples": request.num_examples,
        "domains": request.domains,
        "quality_score": request.quality_score,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    return {
        "status": "contributed",
        "round_id": request.round_id,
        "device_id": DEVICE_ID,
        "total_contributions": len(current_round.contributions)
    }


@app.post("/federation/share")
async def share_training_data(request: ShareTrainingRequest):
    """Share training data summary with federation (privacy-preserving)"""
    # Fetch local training data
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{COGNITIVE_SERVICE_URL}/learning/export")
            if response.status_code != 200:
                raise HTTPException(status_code=500, detail="Failed to fetch training data")
            
            data = response.json()
            examples = data.get("data", [])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    
    # Filter by domains if specified
    if request.domains:
        examples = [e for e in examples if e.get("domain") in request.domains]
    
    # Apply differential privacy
    if request.differential_privacy:
        privacy_data = add_differential_privacy(examples, epsilon=1.0/request.noise_multiplier)
    else:
        privacy_data = [{"domain": e.get("domain"), "quality": e.get("quality", 0.5)} for e in examples]
    
    # Compute contribution hash
    gradient_hash = compute_gradient_hash(examples)
    
    # Create gradient record
    gradient = ModelGradient(
        device_id=DEVICE_ID,
        round_id=request.round_id or "standalone",
        gradient_hash=gradient_hash,
        num_examples=len(examples),
        domains=list(set(e.get("domain", "unknown") for e in examples)),
        quality_score=sum(e.get("quality", 0.5) for e in examples) / max(len(examples), 1),
        timestamp=datetime.utcnow().isoformat()
    )
    local_gradients.append(gradient)
    
    return {
        "device_id": DEVICE_ID,
        "gradient_hash": gradient_hash,
        "num_examples": len(examples),
        "domains": gradient.domains,
        "quality_score": gradient.quality_score,
        "privacy_applied": request.differential_privacy,
        "summary": privacy_data[:10]  # Only share summary, not full data
    }


@app.post("/federation/aggregate")
async def aggregate_round():
    """Aggregate contributions and complete the round (coordinator only)"""
    global current_round
    
    if not current_round:
        raise HTTPException(status_code=404, detail="No active round")
    
    if role != FederationRole.COORDINATOR:
        raise HTTPException(status_code=403, detail="Only coordinator can aggregate")
    
    current_round.status = "aggregating"
    
    # Perform aggregation
    aggregation_result = await aggregate_contributions(current_round)
    
    current_round.metrics = aggregation_result
    current_round.status = "complete"
    
    # Save to history
    round_history.append(current_round)
    
    result = {
        "round_id": current_round.round_id,
        "status": "complete",
        "aggregation": aggregation_result
    }
    
    current_round = None
    
    return result


@app.get("/federation/rounds")
async def list_rounds():
    """List all training rounds"""
    return {
        "current": asdict(current_round) if current_round else None,
        "history": [asdict(r) for r in round_history]
    }


@app.get("/federation/gradients")
async def list_local_gradients():
    """List local gradient contributions"""
    return {
        "device_id": DEVICE_ID,
        "gradients": [asdict(g) for g in local_gradients]
    }


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting Federation Learning Service on port {FEDERATION_PORT}")
    logger.info(f"Device ID: {DEVICE_ID}")
    uvicorn.run(app, host="0.0.0.0", port=FEDERATION_PORT)
