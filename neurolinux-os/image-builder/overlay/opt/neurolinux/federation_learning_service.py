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
class TrustScore:
    """
    Probabilistic trust scoring for federation nodes.
    
    Trust is earned through consistent, verifiable behavior - not identity alone.
    Based on NeuroLinux Federation Principles doctrine.
    """
    base_trust: float = 0.5  # Start neutral
    uptime_score: float = 0.5
    consistency_score: float = 0.5
    quality_score: float = 0.5
    safety_score: float = 1.0
    observations: int = 0
    divergence_count: int = 0
    last_updated: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    # TTL for trust score (1 hour)
    TTL_SECONDS: int = 3600
    
    def update_from_observation(self, peer_consensus: float, local_value: float):
        """Bayesian update based on divergence from peer consensus."""
        divergence = abs(peer_consensus - local_value)
        self.observations += 1
        
        if divergence < 0.1:
            # Agrees with consensus - increase trust
            self.consistency_score = min(1.0, self.consistency_score + 0.05)
        elif divergence > 0.5:
            # Significant divergence - decrease trust
            self.consistency_score = max(0.0, self.consistency_score - 0.15)
            self.divergence_count += 1
        
        self.last_updated = datetime.utcnow().isoformat()
        self._recalculate_base()
    
    def update_uptime(self, was_online: bool):
        """Update uptime score based on availability."""
        if was_online:
            self.uptime_score = min(1.0, self.uptime_score + 0.02)
        else:
            self.uptime_score = max(0.0, self.uptime_score - 0.1)
        self._recalculate_base()
    
    def update_quality(self, contribution_quality: float):
        """Update quality score based on contribution quality."""
        # Exponential moving average
        alpha = 0.3
        self.quality_score = alpha * contribution_quality + (1 - alpha) * self.quality_score
        self._recalculate_base()
    
    def _recalculate_base(self):
        """Recalculate base trust from component scores."""
        # Weighted combination per Federation Principles
        self.base_trust = (
            0.15 * self.uptime_score +
            0.25 * self.consistency_score +
            0.20 * self.quality_score +
            0.25 * self.safety_score +
            0.15 * min(1.0, self.observations / 100)  # Experience factor
        )
    
    def get_weight(self, context: Dict[str, Any] = None) -> float:
        """Get context-adjusted trust weight for aggregation."""
        weight = self.base_trust
        context = context or {}
        
        # Environmental adjustments
        if context.get("sensor_degraded"):
            weight *= 0.7
        if context.get("low_battery"):
            weight *= 0.9
        if context.get("safety_critical"):
            weight *= self.safety_score
        
        # Check if trust score is stale
        try:
            last_update = datetime.fromisoformat(self.last_updated)
            age_seconds = (datetime.utcnow() - last_update).total_seconds()
            if age_seconds > self.TTL_SECONDS:
                # Stale trust - decay toward neutral
                decay_factor = min(1.0, age_seconds / (self.TTL_SECONDS * 2))
                weight = weight * (1 - decay_factor) + 0.5 * decay_factor
        except:
            pass
        
        return max(0.0, min(1.0, weight))
    
    def is_byzantine(self) -> bool:
        """Check if node shows Byzantine behavior (consistent divergence)."""
        return self.divergence_count > 5 and self.consistency_score < 0.3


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
    trust: TrustScore = field(default_factory=TrustScore)
    
    # Soft state TTL (30 seconds for heartbeat)
    HEARTBEAT_TTL: int = 30
    
    def is_stale(self) -> bool:
        """Check if peer data is stale (soft state expired)."""
        try:
            last_seen = datetime.fromisoformat(self.last_seen)
            age = (datetime.utcnow() - last_seen).total_seconds()
            return age > self.HEARTBEAT_TTL
        except:
            return True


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


async def aggregate_contributions(round: TrainingRound, min_contributors: int = 2) -> Dict[str, Any]:
    """
    Aggregate training contributions using trust-weighted federated averaging.
    
    Per Federation Principles:
    - Probabilistic trust weights each contribution
    - Byzantine nodes are excluded
    - Minimum crowd threshold enforced for privacy
    """
    if not round.contributions:
        return {"error": "No contributions to aggregate"}
    
    # Filter out Byzantine nodes and stale peers
    valid_contributions = {}
    excluded_nodes = []
    
    for device_id, contribution in round.contributions.items():
        peer = peers.get(device_id)
        if peer:
            if peer.trust.is_byzantine():
                excluded_nodes.append({"device_id": device_id, "reason": "byzantine_behavior"})
                logger.warning(f"Excluding Byzantine node {device_id} from aggregation")
                continue
            if peer.is_stale():
                excluded_nodes.append({"device_id": device_id, "reason": "stale_data"})
                continue
            valid_contributions[device_id] = contribution
        else:
            # Unknown peer - include with neutral trust
            valid_contributions[device_id] = contribution
    
    # Enforce minimum crowd threshold (differential privacy requirement)
    if len(valid_contributions) < min_contributors:
        return {
            "error": f"Insufficient contributors: {len(valid_contributions)} < {min_contributors}",
            "excluded_nodes": excluded_nodes
        }
    
    # Trust-weighted aggregation
    total_weight = 0.0
    weighted_examples = 0.0
    weighted_quality = 0.0
    all_domains = set()
    trust_scores = {}
    
    for device_id, contribution in valid_contributions.items():
        peer = peers.get(device_id)
        trust_weight = peer.trust.get_weight() if peer else 0.5
        num_examples = contribution.get("num_examples", 0)
        quality = contribution.get("quality_score", 0.5)
        
        # Weight by both trust and number of examples
        combined_weight = trust_weight * num_examples
        total_weight += combined_weight
        weighted_examples += num_examples
        weighted_quality += quality * combined_weight
        
        all_domains.update(contribution.get("domains", []))
        trust_scores[device_id] = trust_weight
        
        # Update peer trust based on contribution quality
        if peer:
            peer.trust.update_quality(quality)
    
    # Compute weighted averages
    final_quality = weighted_quality / max(total_weight, 1)
    
    return {
        "total_examples": int(weighted_examples),
        "num_contributors": len(valid_contributions),
        "excluded_contributors": len(excluded_nodes),
        "weighted_quality": final_quality,
        "domains_covered": list(all_domains),
        "aggregation_strategy": "trust_weighted_federated_averaging",
        "trust_scores": trust_scores,
        "excluded_nodes": excluded_nodes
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


@app.get("/federation/trust")
async def get_trust_scores():
    """
    Get trust scores for all peers.
    
    Per Federation Principles: Trust is probabilistic, not binary.
    Nodes are weighted by uptime, consistency, quality, and safety.
    """
    trust_data = {}
    for device_id, peer in peers.items():
        trust_data[device_id] = {
            "base_trust": peer.trust.base_trust,
            "uptime_score": peer.trust.uptime_score,
            "consistency_score": peer.trust.consistency_score,
            "quality_score": peer.trust.quality_score,
            "safety_score": peer.trust.safety_score,
            "observations": peer.trust.observations,
            "divergence_count": peer.trust.divergence_count,
            "is_byzantine": peer.trust.is_byzantine(),
            "is_stale": peer.is_stale(),
            "current_weight": peer.trust.get_weight(),
            "last_updated": peer.trust.last_updated
        }
    
    return {
        "device_id": DEVICE_ID,
        "peers": trust_data,
        "total_peers": len(peers),
        "trusted_peers": sum(1 for p in peers.values() if p.trust.get_weight() > 0.5),
        "byzantine_peers": sum(1 for p in peers.values() if p.trust.is_byzantine()),
        "stale_peers": sum(1 for p in peers.values() if p.is_stale())
    }


@app.post("/federation/trust/{device_id}/report")
async def report_peer_observation(device_id: str, consensus_value: float, observed_value: float):
    """
    Report an observation about a peer for trust scoring.
    
    This allows nodes to cross-validate each other's observations
    and update trust scores based on divergence from consensus.
    """
    if device_id not in peers:
        raise HTTPException(status_code=404, detail="Peer not found")
    
    peer = peers[device_id]
    old_trust = peer.trust.base_trust
    peer.trust.update_from_observation(consensus_value, observed_value)
    
    return {
        "device_id": device_id,
        "old_trust": old_trust,
        "new_trust": peer.trust.base_trust,
        "divergence": abs(consensus_value - observed_value),
        "is_byzantine": peer.trust.is_byzantine()
    }


# ============================================================================
# SOFT STATE CLEANUP (Background Task)
# ============================================================================

async def cleanup_stale_peers():
    """
    Periodically clean up stale peer data.
    
    Per Federation Principles: Soft state everywhere.
    Data expires fast. No device is a single point of truth.
    """
    while True:
        await asyncio.sleep(60)  # Run every minute
        
        stale_count = 0
        for device_id, peer in list(peers.items()):
            if peer.is_stale():
                peer.is_online = False
                peer.trust.update_uptime(False)
                stale_count += 1
        
        if stale_count > 0:
            logger.info(f"Marked {stale_count} stale peers as offline")


@app.on_event("startup")
async def startup_event():
    """Start background tasks on startup."""
    asyncio.create_task(cleanup_stale_peers())
    logger.info("🌐 Federation Learning Service started with soft-state cleanup")


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    logger.info(f"Starting Federation Learning Service on port {FEDERATION_PORT}")
    logger.info(f"Device ID: {DEVICE_ID}")
    uvicorn.run(app, host="0.0.0.0", port=FEDERATION_PORT)
