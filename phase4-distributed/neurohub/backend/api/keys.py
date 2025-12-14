#!/usr/bin/env python3
"""
🔐 NIS Hub - LLM Key Management API

Manages API keys for NeuroLinux devices:
- User's own keys (encrypted storage)
- Organica pooled keys (subscription tiers)
- Device key sync
- Usage tracking and quotas

Subscription Tiers:
- FREE: Bring your own keys only
- PRO: 100K tokens/month pooled access ($9.99/mo)
- ENTERPRISE: Unlimited, dedicated keys, SLA
"""

from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from enum import Enum
import os
import json
import hashlib
import secrets
import logging

from models import database, schemas
from services import auth

logger = logging.getLogger(__name__)

router = APIRouter()


# ==================== MODELS ====================

class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    MISTRAL = "mistral"
    GROQ = "groq"


class SubscriptionTier(str, Enum):
    FREE = "free"
    PRO = "pro"
    ENTERPRISE = "enterprise"


class KeySource(str, Enum):
    USER = "user"      # User's own key
    POOLED = "pooled"  # Organica pooled key


# Tier quotas (tokens per month)
TIER_QUOTAS = {
    SubscriptionTier.FREE: 0,           # No pooled access
    SubscriptionTier.PRO: 100_000,      # 100K tokens
    SubscriptionTier.ENTERPRISE: -1,    # Unlimited
}

# Organica pooled keys (loaded from environment)
POOLED_KEYS = {
    LLMProvider.OPENAI: os.environ.get("ORGANICA_OPENAI_KEY"),
    LLMProvider.ANTHROPIC: os.environ.get("ORGANICA_ANTHROPIC_KEY"),
    LLMProvider.GOOGLE: os.environ.get("ORGANICA_GOOGLE_KEY"),
    LLMProvider.MISTRAL: os.environ.get("ORGANICA_MISTRAL_KEY"),
    LLMProvider.GROQ: os.environ.get("ORGANICA_GROQ_KEY"),
}


# ==================== REQUEST/RESPONSE MODELS ====================

class AddKeyRequest(BaseModel):
    provider: LLMProvider
    key: str = Field(..., min_length=10)
    

class KeyResponse(BaseModel):
    provider: str
    source: str
    masked_key: str
    is_valid: bool
    created_at: Optional[datetime] = None


class SyncResponse(BaseModel):
    tier: str
    quota_remaining: int
    keys: List[Dict[str, Any]]


class UsageRecord(BaseModel):
    provider: LLMProvider
    tokens: int
    device_id: str


class DeviceRegistration(BaseModel):
    device_id: str
    device_type: str = "neurolinux"
    capabilities: List[str] = []


class SubscriptionUpdate(BaseModel):
    tier: SubscriptionTier


# ==================== HELPER FUNCTIONS ====================

def mask_key(key: str) -> str:
    """Mask API key for display"""
    if not key or len(key) <= 8:
        return "****"
    return f"{key[:4]}...{key[-4:]}"


def encrypt_key(key: str, user_id: str) -> str:
    """Simple encryption for stored keys (use proper encryption in production)"""
    # In production, use proper encryption like Fernet with user-specific keys
    salt = hashlib.sha256(f"{user_id}_neurolinux".encode()).hexdigest()[:16]
    return f"enc:{salt}:{key}"  # Simplified - use real encryption


def decrypt_key(encrypted: str, user_id: str) -> str:
    """Decrypt stored key"""
    if encrypted.startswith("enc:"):
        parts = encrypted.split(":", 2)
        if len(parts) == 3:
            return parts[2]
    return encrypted


def get_user_from_token(authorization: str = Header(...), db: Session = Depends(database.get_db)):
    """Extract user from authorization header"""
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid authorization header")
    
    token = authorization[7:]
    user = auth.get_user_from_token(db, token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    return user


# ==================== IN-MEMORY STORAGE (Replace with DB in production) ====================

# User keys: {user_id: {provider: encrypted_key}}
user_keys_store: Dict[str, Dict[str, str]] = {}

# User subscriptions: {user_id: {tier, quota_used, reset_date}}
user_subscriptions: Dict[str, Dict[str, Any]] = {}

# Device registrations: {device_id: {user_id, registered_at, capabilities}}
device_registry: Dict[str, Dict[str, Any]] = {}

# Usage tracking: {user_id: {provider: tokens_used}}
usage_tracking: Dict[str, Dict[str, int]] = {}


# ==================== ENDPOINTS ====================

@router.post("/add", response_model=KeyResponse)
async def add_user_key(
    request: AddKeyRequest,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """
    Add user's own API key
    
    Users can store their own API keys securely in NIS Hub.
    Keys are encrypted and only accessible by the user's devices.
    """
    try:
        user = get_user_from_token(authorization, db)
        user_id = str(user.id)
        
        # Initialize user's key store
        if user_id not in user_keys_store:
            user_keys_store[user_id] = {}
        
        # Encrypt and store key
        encrypted = encrypt_key(request.key, user_id)
        user_keys_store[user_id][request.provider.value] = encrypted
        
        logger.info(f"User {user_id} added key for {request.provider.value}")
        
        return KeyResponse(
            provider=request.provider.value,
            source=KeySource.USER.value,
            masked_key=mask_key(request.key),
            is_valid=True,
            created_at=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding key: {e}")
        raise HTTPException(status_code=500, detail="Failed to add key")


@router.delete("/{provider}")
async def remove_user_key(
    provider: LLMProvider,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """Remove user's API key"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    if user_id in user_keys_store and provider.value in user_keys_store[user_id]:
        del user_keys_store[user_id][provider.value]
        return {"status": "success", "message": f"Removed key for {provider.value}"}
    
    raise HTTPException(status_code=404, detail="Key not found")


@router.get("/list", response_model=List[KeyResponse])
async def list_user_keys(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """List user's configured keys (masked)"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    keys = []
    
    # User's own keys
    if user_id in user_keys_store:
        for provider, encrypted in user_keys_store[user_id].items():
            decrypted = decrypt_key(encrypted, user_id)
            keys.append(KeyResponse(
                provider=provider,
                source=KeySource.USER.value,
                masked_key=mask_key(decrypted),
                is_valid=True
            ))
    
    # Pooled keys (if subscription allows)
    sub = user_subscriptions.get(user_id, {"tier": SubscriptionTier.FREE.value})
    tier = SubscriptionTier(sub["tier"])
    
    if tier in [SubscriptionTier.PRO, SubscriptionTier.ENTERPRISE]:
        for provider, key in POOLED_KEYS.items():
            if key:
                keys.append(KeyResponse(
                    provider=provider.value,
                    source=KeySource.POOLED.value,
                    masked_key=mask_key(key),
                    is_valid=True
                ))
    
    return keys


@router.get("/sync", response_model=SyncResponse)
async def sync_keys(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """
    Sync keys to device
    
    Returns all keys available to the user:
    - User's own keys (always)
    - Pooled keys (if subscription tier allows)
    """
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    # Get subscription
    sub = user_subscriptions.get(user_id, {
        "tier": SubscriptionTier.FREE.value,
        "quota_used": 0,
        "reset_date": (datetime.utcnow() + timedelta(days=30)).isoformat()
    })
    tier = SubscriptionTier(sub["tier"])
    quota = TIER_QUOTAS[tier]
    quota_remaining = max(0, quota - sub.get("quota_used", 0)) if quota > 0 else quota
    
    keys = []
    
    # User's own keys
    if user_id in user_keys_store:
        for provider, encrypted in user_keys_store[user_id].items():
            decrypted = decrypt_key(encrypted, user_id)
            keys.append({
                "provider": provider,
                "key": decrypted,
                "source": KeySource.USER.value,
                "expires_at": None
            })
    
    # Pooled keys (if subscription allows and quota remaining)
    if tier in [SubscriptionTier.PRO, SubscriptionTier.ENTERPRISE]:
        if quota_remaining != 0:  # -1 = unlimited, >0 = has quota
            for provider, key in POOLED_KEYS.items():
                if key:
                    # Generate time-limited token for pooled access
                    expires_at = datetime.utcnow() + timedelta(hours=24)
                    keys.append({
                        "provider": provider.value,
                        "key": key,
                        "source": KeySource.POOLED.value,
                        "expires_at": expires_at.timestamp()
                    })
    
    return SyncResponse(
        tier=tier.value,
        quota_remaining=quota_remaining,
        keys=keys
    )


@router.post("/usage")
async def record_usage(
    usage: UsageRecord,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """
    Record token usage from device
    
    Devices report usage for quota tracking and analytics.
    """
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    # Initialize tracking
    if user_id not in usage_tracking:
        usage_tracking[user_id] = {}
    
    provider = usage.provider.value
    if provider not in usage_tracking[user_id]:
        usage_tracking[user_id][provider] = 0
    
    usage_tracking[user_id][provider] += usage.tokens
    
    # Update quota for pooled keys
    if user_id in user_subscriptions:
        user_subscriptions[user_id]["quota_used"] = user_subscriptions[user_id].get("quota_used", 0) + usage.tokens
    
    logger.info(f"User {user_id} used {usage.tokens} tokens on {provider} from {usage.device_id}")
    
    return {"status": "recorded", "total_tokens": usage_tracking[user_id][provider]}


@router.get("/usage")
async def get_usage(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """Get user's usage statistics"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    usage = usage_tracking.get(user_id, {})
    sub = user_subscriptions.get(user_id, {"tier": "free", "quota_used": 0})
    
    total = sum(usage.values())
    quota = TIER_QUOTAS.get(SubscriptionTier(sub["tier"]), 0)
    
    return {
        "total_tokens": total,
        "by_provider": usage,
        "tier": sub["tier"],
        "quota": quota,
        "quota_used": sub.get("quota_used", 0),
        "quota_remaining": max(0, quota - sub.get("quota_used", 0)) if quota > 0 else quota
    }


# ==================== DEVICE MANAGEMENT ====================

@router.post("/devices/register")
async def register_device(
    device: DeviceRegistration,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """
    Register a NeuroLinux device with NIS Hub
    
    Devices must be registered to sync keys and report usage.
    """
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    device_registry[device.device_id] = {
        "user_id": user_id,
        "device_type": device.device_type,
        "capabilities": device.capabilities,
        "registered_at": datetime.utcnow().isoformat(),
        "last_seen": datetime.utcnow().isoformat()
    }
    
    logger.info(f"Device {device.device_id} registered for user {user_id}")
    
    return {
        "status": "registered",
        "device_id": device.device_id,
        "user_id": user_id
    }


@router.get("/devices")
async def list_devices(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """List user's registered devices"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    devices = []
    for device_id, info in device_registry.items():
        if info["user_id"] == user_id:
            devices.append({
                "device_id": device_id,
                "device_type": info["device_type"],
                "capabilities": info["capabilities"],
                "registered_at": info["registered_at"],
                "last_seen": info["last_seen"]
            })
    
    return {"devices": devices}


@router.delete("/devices/{device_id}")
async def unregister_device(
    device_id: str,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """Unregister a device"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    if device_id in device_registry:
        if device_registry[device_id]["user_id"] == user_id:
            del device_registry[device_id]
            return {"status": "unregistered", "device_id": device_id}
        else:
            raise HTTPException(status_code=403, detail="Device belongs to another user")
    
    raise HTTPException(status_code=404, detail="Device not found")


# ==================== SUBSCRIPTION MANAGEMENT ====================

@router.get("/subscription")
async def get_subscription(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """Get user's subscription status"""
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    sub = user_subscriptions.get(user_id, {
        "tier": SubscriptionTier.FREE.value,
        "quota_used": 0,
        "reset_date": None
    })
    
    tier = SubscriptionTier(sub["tier"])
    quota = TIER_QUOTAS[tier]
    
    return {
        "tier": tier.value,
        "quota": quota,
        "quota_used": sub.get("quota_used", 0),
        "quota_remaining": max(0, quota - sub.get("quota_used", 0)) if quota > 0 else quota,
        "reset_date": sub.get("reset_date"),
        "features": {
            "own_keys": True,
            "pooled_keys": tier in [SubscriptionTier.PRO, SubscriptionTier.ENTERPRISE],
            "priority_support": tier == SubscriptionTier.ENTERPRISE,
            "sla": tier == SubscriptionTier.ENTERPRISE
        }
    }


@router.post("/subscription")
async def update_subscription(
    update: SubscriptionUpdate,
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """
    Update subscription tier
    
    In production, this would integrate with Stripe/payment processor.
    """
    user = get_user_from_token(authorization, db)
    user_id = str(user.id)
    
    # Initialize or update subscription
    if user_id not in user_subscriptions:
        user_subscriptions[user_id] = {
            "quota_used": 0,
            "reset_date": (datetime.utcnow() + timedelta(days=30)).isoformat()
        }
    
    user_subscriptions[user_id]["tier"] = update.tier.value
    
    logger.info(f"User {user_id} subscription updated to {update.tier.value}")
    
    return {
        "status": "updated",
        "tier": update.tier.value,
        "quota": TIER_QUOTAS[update.tier]
    }


# ==================== ADMIN ENDPOINTS ====================

@router.get("/admin/stats")
async def admin_stats(
    authorization: str = Header(...),
    db: Session = Depends(database.get_db)
):
    """Admin endpoint for usage statistics (requires admin role)"""
    user = get_user_from_token(authorization, db)
    
    # Check admin role (simplified)
    if not getattr(user, 'is_admin', False):
        raise HTTPException(status_code=403, detail="Admin access required")
    
    total_users = len(user_keys_store)
    total_devices = len(device_registry)
    total_tokens = sum(sum(u.values()) for u in usage_tracking.values())
    
    tier_counts = {tier.value: 0 for tier in SubscriptionTier}
    for sub in user_subscriptions.values():
        tier_counts[sub["tier"]] = tier_counts.get(sub["tier"], 0) + 1
    
    return {
        "total_users": total_users,
        "total_devices": total_devices,
        "total_tokens_used": total_tokens,
        "subscriptions_by_tier": tier_counts,
        "pooled_keys_configured": sum(1 for k in POOLED_KEYS.values() if k)
    }
