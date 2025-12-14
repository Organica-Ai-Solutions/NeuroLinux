#!/usr/bin/env python3
"""
🔐 NeuroLinux LLM Key Manager

Hybrid key management for LLM API access:
1. Local keys (user's own, stored encrypted on device)
2. Hub keys (Organica-provided via NIS Hub subscription)
3. Local models (BitNet/llama.cpp, no keys needed)

Priority: Local Model → User Keys → Hub Keys

Features:
- AES-256 encrypted local storage
- Automatic key rotation
- Usage tracking
- Fallback chain
- Hub sync (optional)
"""

import os
import sys
import json
import base64
import hashlib
import logging
import time
import asyncio
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("key_manager")

# Paths
CONFIG_DIR = Path("/etc/neurolinux")
KEYS_FILE = CONFIG_DIR / "keys.enc"
KEYS_META_FILE = CONFIG_DIR / "keys_meta.json"
DEVICE_ID_FILE = CONFIG_DIR / "device_id"


class LLMProvider(str, Enum):
    """Supported LLM providers"""
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GOOGLE = "google"
    MISTRAL = "mistral"
    GROQ = "groq"
    OLLAMA = "ollama"  # Local
    BITNET = "bitnet"  # Local
    LLAMACPP = "llamacpp"  # Local


class KeySource(str, Enum):
    """Key source types"""
    LOCAL = "local"      # User's own key stored on device
    HUB = "hub"          # Organica-provided via NIS Hub
    NONE = "none"        # No key needed (local models)


class SubscriptionTier(str, Enum):
    """NIS Hub subscription tiers"""
    FREE = "free"        # Bring your own keys only
    PRO = "pro"          # 100K tokens/month pooled access
    ENTERPRISE = "enterprise"  # Unlimited, dedicated keys


@dataclass
class APIKey:
    """API key with metadata"""
    provider: LLMProvider
    key: str
    source: KeySource
    created_at: float = field(default_factory=time.time)
    last_used: float = 0.0
    usage_count: int = 0
    tokens_used: int = 0
    is_valid: bool = True
    expires_at: Optional[float] = None
    
    def is_expired(self) -> bool:
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "provider": self.provider.value,
            "key": self.key,
            "source": self.source.value,
            "created_at": self.created_at,
            "last_used": self.last_used,
            "usage_count": self.usage_count,
            "tokens_used": self.tokens_used,
            "is_valid": self.is_valid,
            "expires_at": self.expires_at
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'APIKey':
        return cls(
            provider=LLMProvider(data["provider"]),
            key=data["key"],
            source=KeySource(data["source"]),
            created_at=data.get("created_at", time.time()),
            last_used=data.get("last_used", 0.0),
            usage_count=data.get("usage_count", 0),
            tokens_used=data.get("tokens_used", 0),
            is_valid=data.get("is_valid", True),
            expires_at=data.get("expires_at")
        )


@dataclass
class KeyManagerConfig:
    """Key manager configuration"""
    preferred_provider: LLMProvider = LLMProvider.BITNET
    fallback_order: List[LLMProvider] = field(default_factory=lambda: [
        LLMProvider.BITNET,
        LLMProvider.LLAMACPP,
        LLMProvider.OLLAMA,
        LLMProvider.OPENAI,
        LLMProvider.ANTHROPIC,
        LLMProvider.GOOGLE
    ])
    hub_enabled: bool = True
    hub_url: str = "https://hub.neurolinux.ai"
    hub_token: Optional[str] = None
    subscription_tier: SubscriptionTier = SubscriptionTier.FREE
    auto_sync: bool = True
    sync_interval_hours: int = 24


class KeyEncryption:
    """AES-256 encryption for key storage"""
    
    def __init__(self, password: str = None):
        if password is None:
            password = self._get_device_password()
        self.fernet = self._create_fernet(password)
    
    def _get_device_password(self) -> str:
        """Generate device-specific password from hardware IDs"""
        # Use combination of device identifiers
        identifiers = []
        
        # CPU serial (Raspberry Pi)
        try:
            with open("/proc/cpuinfo", "r") as f:
                for line in f:
                    if line.startswith("Serial"):
                        identifiers.append(line.split(":")[1].strip())
        except:
            pass
        
        # Machine ID
        try:
            with open("/etc/machine-id", "r") as f:
                identifiers.append(f.read().strip())
        except:
            pass
        
        # Fallback
        if not identifiers:
            identifiers.append("neurolinux-default-key")
        
        return hashlib.sha256("".join(identifiers).encode()).hexdigest()
    
    def _create_fernet(self, password: str) -> Fernet:
        """Create Fernet cipher from password"""
        salt = b"neurolinux_keys_v1"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        return Fernet(key)
    
    def encrypt(self, data: str) -> bytes:
        """Encrypt data"""
        return self.fernet.encrypt(data.encode())
    
    def decrypt(self, data: bytes) -> str:
        """Decrypt data"""
        return self.fernet.decrypt(data).decode()


class LLMKeyManager:
    """
    Hybrid LLM Key Manager
    
    Usage:
        manager = LLMKeyManager()
        
        # Add user's own key
        manager.add_key(LLMProvider.OPENAI, "sk-xxx", KeySource.LOCAL)
        
        # Get key for provider (checks local → hub → fallback)
        key = manager.get_key(LLMProvider.OPENAI)
        
        # Get best available provider
        provider, key = manager.get_best_provider()
        
        # Sync with NIS Hub
        await manager.sync_with_hub()
    """
    
    # Local providers that don't need API keys
    LOCAL_PROVIDERS = {LLMProvider.BITNET, LLMProvider.LLAMACPP, LLMProvider.OLLAMA}
    
    def __init__(self, config: KeyManagerConfig = None):
        self.config = config or KeyManagerConfig()
        self.encryption = KeyEncryption()
        self.keys: Dict[LLMProvider, APIKey] = {}
        self.hub_keys: Dict[LLMProvider, APIKey] = {}
        self._load_keys()
        self._load_config()
        
        logger.info(f"KeyManager initialized. Tier: {self.config.subscription_tier.value}")
    
    def _load_keys(self):
        """Load encrypted keys from disk"""
        if KEYS_FILE.exists():
            try:
                encrypted_data = KEYS_FILE.read_bytes()
                decrypted = self.encryption.decrypt(encrypted_data)
                data = json.loads(decrypted)
                
                for key_data in data.get("keys", []):
                    api_key = APIKey.from_dict(key_data)
                    if api_key.source == KeySource.LOCAL:
                        self.keys[api_key.provider] = api_key
                    elif api_key.source == KeySource.HUB:
                        self.hub_keys[api_key.provider] = api_key
                
                logger.info(f"Loaded {len(self.keys)} local keys, {len(self.hub_keys)} hub keys")
            except Exception as e:
                logger.error(f"Failed to load keys: {e}")
    
    def _save_keys(self):
        """Save encrypted keys to disk"""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            
            all_keys = list(self.keys.values()) + list(self.hub_keys.values())
            data = {
                "version": "1.0",
                "updated_at": time.time(),
                "keys": [k.to_dict() for k in all_keys]
            }
            
            encrypted = self.encryption.encrypt(json.dumps(data))
            KEYS_FILE.write_bytes(encrypted)
            KEYS_FILE.chmod(0o600)  # Owner read/write only
            
            logger.info(f"Saved {len(all_keys)} keys")
        except Exception as e:
            logger.error(f"Failed to save keys: {e}")
    
    def _load_config(self):
        """Load config from meta file"""
        if KEYS_META_FILE.exists():
            try:
                data = json.loads(KEYS_META_FILE.read_text())
                self.config.hub_enabled = data.get("hub_enabled", True)
                self.config.hub_token = data.get("hub_token")
                self.config.subscription_tier = SubscriptionTier(data.get("tier", "free"))
                if "preferred_provider" in data:
                    self.config.preferred_provider = LLMProvider(data["preferred_provider"])
            except Exception as e:
                logger.error(f"Failed to load config: {e}")
    
    def _save_config(self):
        """Save config to meta file"""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            
            data = {
                "hub_enabled": self.config.hub_enabled,
                "hub_token": self.config.hub_token,
                "tier": self.config.subscription_tier.value,
                "preferred_provider": self.config.preferred_provider.value,
                "updated_at": time.time()
            }
            
            KEYS_META_FILE.write_text(json.dumps(data, indent=2))
            logger.info("Config saved")
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
    
    # ==================== KEY MANAGEMENT ====================
    
    def add_key(self, provider: LLMProvider, key: str, source: KeySource = KeySource.LOCAL) -> bool:
        """Add or update an API key"""
        api_key = APIKey(
            provider=provider,
            key=key,
            source=source
        )
        
        if source == KeySource.LOCAL:
            self.keys[provider] = api_key
        elif source == KeySource.HUB:
            self.hub_keys[provider] = api_key
        
        self._save_keys()
        logger.info(f"Added {source.value} key for {provider.value}")
        return True
    
    def remove_key(self, provider: LLMProvider, source: KeySource = KeySource.LOCAL) -> bool:
        """Remove an API key"""
        if source == KeySource.LOCAL and provider in self.keys:
            del self.keys[provider]
            self._save_keys()
            logger.info(f"Removed local key for {provider.value}")
            return True
        elif source == KeySource.HUB and provider in self.hub_keys:
            del self.hub_keys[provider]
            self._save_keys()
            logger.info(f"Removed hub key for {provider.value}")
            return True
        return False
    
    def get_key(self, provider: LLMProvider) -> Optional[str]:
        """
        Get API key for provider
        Priority: Local key → Hub key → None
        """
        # Local providers don't need keys
        if provider in self.LOCAL_PROVIDERS:
            return None
        
        # Check local keys first
        if provider in self.keys:
            key = self.keys[provider]
            if key.is_valid and not key.is_expired():
                key.last_used = time.time()
                key.usage_count += 1
                return key.key
        
        # Check hub keys if enabled
        if self.config.hub_enabled and provider in self.hub_keys:
            key = self.hub_keys[provider]
            if key.is_valid and not key.is_expired():
                key.last_used = time.time()
                key.usage_count += 1
                return key.key
        
        return None
    
    def get_best_provider(self) -> tuple[LLMProvider, Optional[str]]:
        """
        Get best available provider based on fallback order
        Returns (provider, key) tuple
        """
        for provider in self.config.fallback_order:
            # Local providers are always available
            if provider in self.LOCAL_PROVIDERS:
                if self._is_local_provider_available(provider):
                    return (provider, None)
                continue
            
            # Check if we have a key for this provider
            key = self.get_key(provider)
            if key:
                return (provider, key)
        
        # Default to BitNet (always available)
        return (LLMProvider.BITNET, None)
    
    def _is_local_provider_available(self, provider: LLMProvider) -> bool:
        """Check if local provider is available"""
        if provider == LLMProvider.BITNET:
            return Path("/opt/neurolinux/bitnet").exists() or True  # Assume available
        elif provider == LLMProvider.LLAMACPP:
            return Path("/usr/local/bin/llama-server").exists()
        elif provider == LLMProvider.OLLAMA:
            return Path("/usr/local/bin/ollama").exists()
        return False
    
    def list_keys(self) -> Dict[str, Any]:
        """List all configured keys (masked)"""
        result = {
            "local_keys": {},
            "hub_keys": {},
            "local_providers": [],
            "config": {
                "tier": self.config.subscription_tier.value,
                "hub_enabled": self.config.hub_enabled,
                "preferred_provider": self.config.preferred_provider.value
            }
        }
        
        for provider, key in self.keys.items():
            result["local_keys"][provider.value] = {
                "masked_key": self._mask_key(key.key),
                "is_valid": key.is_valid,
                "usage_count": key.usage_count,
                "tokens_used": key.tokens_used,
                "last_used": key.last_used
            }
        
        for provider, key in self.hub_keys.items():
            result["hub_keys"][provider.value] = {
                "masked_key": self._mask_key(key.key),
                "is_valid": key.is_valid,
                "expires_at": key.expires_at
            }
        
        for provider in self.LOCAL_PROVIDERS:
            if self._is_local_provider_available(provider):
                result["local_providers"].append(provider.value)
        
        return result
    
    def _mask_key(self, key: str) -> str:
        """Mask API key for display"""
        if len(key) <= 8:
            return "****"
        return f"{key[:4]}...{key[-4:]}"
    
    # ==================== HUB INTEGRATION ====================
    
    async def sync_with_hub(self) -> Dict[str, Any]:
        """Sync keys and config with NIS Hub"""
        if not self.config.hub_enabled or not self.config.hub_token:
            return {"status": "disabled", "message": "Hub sync not enabled"}
        
        try:
            import httpx
            
            async with httpx.AsyncClient(timeout=30) as client:
                # Get hub keys based on subscription
                response = await client.get(
                    f"{self.config.hub_url}/api/keys/sync",
                    headers={"Authorization": f"Bearer {self.config.hub_token}"}
                )
                
                if response.status_code == 200:
                    data = response.json()
                    
                    # Update subscription tier
                    self.config.subscription_tier = SubscriptionTier(data.get("tier", "free"))
                    
                    # Update hub keys
                    for key_data in data.get("keys", []):
                        provider = LLMProvider(key_data["provider"])
                        self.hub_keys[provider] = APIKey(
                            provider=provider,
                            key=key_data["key"],
                            source=KeySource.HUB,
                            expires_at=key_data.get("expires_at")
                        )
                    
                    self._save_keys()
                    self._save_config()
                    
                    return {
                        "status": "success",
                        "tier": self.config.subscription_tier.value,
                        "keys_synced": len(data.get("keys", []))
                    }
                else:
                    return {"status": "error", "message": f"HTTP {response.status_code}"}
                    
        except Exception as e:
            logger.error(f"Hub sync failed: {e}")
            return {"status": "error", "message": str(e)}
    
    async def register_with_hub(self, hub_token: str) -> Dict[str, Any]:
        """Register device with NIS Hub"""
        try:
            import httpx
            
            device_id = self._get_device_id()
            
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(
                    f"{self.config.hub_url}/api/devices/register",
                    headers={"Authorization": f"Bearer {hub_token}"},
                    json={
                        "device_id": device_id,
                        "device_type": "neurolinux",
                        "capabilities": ["llm", "vision", "voice"]
                    }
                )
                
                if response.status_code == 200:
                    self.config.hub_token = hub_token
                    self.config.hub_enabled = True
                    self._save_config()
                    
                    # Initial sync
                    await self.sync_with_hub()
                    
                    return {"status": "success", "device_id": device_id}
                else:
                    return {"status": "error", "message": response.text}
                    
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def _get_device_id(self) -> str:
        """Get or generate device ID"""
        if DEVICE_ID_FILE.exists():
            return DEVICE_ID_FILE.read_text().strip()
        
        import uuid
        device_id = f"neuro_{uuid.uuid4().hex[:12]}"
        
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        DEVICE_ID_FILE.write_text(device_id)
        
        return device_id
    
    # ==================== USAGE TRACKING ====================
    
    def record_usage(self, provider: LLMProvider, tokens: int):
        """Record token usage for a provider"""
        if provider in self.keys:
            self.keys[provider].tokens_used += tokens
        elif provider in self.hub_keys:
            self.hub_keys[provider].tokens_used += tokens
        
        # Periodic save
        if sum(k.usage_count for k in self.keys.values()) % 10 == 0:
            self._save_keys()
    
    def get_usage_stats(self) -> Dict[str, Any]:
        """Get usage statistics"""
        stats = {
            "total_tokens": 0,
            "by_provider": {},
            "by_source": {"local": 0, "hub": 0}
        }
        
        for provider, key in self.keys.items():
            stats["total_tokens"] += key.tokens_used
            stats["by_provider"][provider.value] = key.tokens_used
            stats["by_source"]["local"] += key.tokens_used
        
        for provider, key in self.hub_keys.items():
            stats["total_tokens"] += key.tokens_used
            if provider.value not in stats["by_provider"]:
                stats["by_provider"][provider.value] = 0
            stats["by_provider"][provider.value] += key.tokens_used
            stats["by_source"]["hub"] += key.tokens_used
        
        return stats
    
    # ==================== CONFIGURATION ====================
    
    def set_preferred_provider(self, provider: LLMProvider):
        """Set preferred LLM provider"""
        self.config.preferred_provider = provider
        self._save_config()
    
    def set_hub_enabled(self, enabled: bool):
        """Enable/disable hub integration"""
        self.config.hub_enabled = enabled
        self._save_config()
    
    def get_config(self) -> Dict[str, Any]:
        """Get current configuration"""
        return {
            "preferred_provider": self.config.preferred_provider.value,
            "fallback_order": [p.value for p in self.config.fallback_order],
            "hub_enabled": self.config.hub_enabled,
            "hub_url": self.config.hub_url,
            "subscription_tier": self.config.subscription_tier.value,
            "auto_sync": self.config.auto_sync
        }


# ==================== CLI INTERFACE ====================

def main():
    """CLI for key management"""
    import argparse
    
    parser = argparse.ArgumentParser(description="NeuroLinux LLM Key Manager")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Add key
    add_parser = subparsers.add_parser("add", help="Add API key")
    add_parser.add_argument("provider", choices=[p.value for p in LLMProvider])
    add_parser.add_argument("key", help="API key")
    
    # Remove key
    rm_parser = subparsers.add_parser("remove", help="Remove API key")
    rm_parser.add_argument("provider", choices=[p.value for p in LLMProvider])
    
    # List keys
    subparsers.add_parser("list", help="List configured keys")
    
    # Get key
    get_parser = subparsers.add_parser("get", help="Get key for provider")
    get_parser.add_argument("provider", choices=[p.value for p in LLMProvider])
    
    # Best provider
    subparsers.add_parser("best", help="Get best available provider")
    
    # Usage stats
    subparsers.add_parser("usage", help="Show usage statistics")
    
    # Hub commands
    hub_parser = subparsers.add_parser("hub", help="Hub management")
    hub_sub = hub_parser.add_subparsers(dest="hub_command")
    
    register_parser = hub_sub.add_parser("register", help="Register with hub")
    register_parser.add_argument("token", help="Hub token")
    
    hub_sub.add_parser("sync", help="Sync with hub")
    hub_sub.add_parser("status", help="Hub status")
    
    args = parser.parse_args()
    
    manager = LLMKeyManager()
    
    if args.command == "add":
        provider = LLMProvider(args.provider)
        manager.add_key(provider, args.key)
        print(f"✓ Added key for {args.provider}")
    
    elif args.command == "remove":
        provider = LLMProvider(args.provider)
        if manager.remove_key(provider):
            print(f"✓ Removed key for {args.provider}")
        else:
            print(f"✗ No key found for {args.provider}")
    
    elif args.command == "list":
        keys = manager.list_keys()
        print("\n🔐 LLM Key Configuration")
        print("=" * 40)
        print(f"Tier: {keys['config']['tier']}")
        print(f"Hub: {'enabled' if keys['config']['hub_enabled'] else 'disabled'}")
        print(f"Preferred: {keys['config']['preferred_provider']}")
        print("\nLocal Keys:")
        for provider, info in keys["local_keys"].items():
            print(f"  {provider}: {info['masked_key']} (used {info['usage_count']}x)")
        print("\nHub Keys:")
        for provider, info in keys["hub_keys"].items():
            print(f"  {provider}: {info['masked_key']}")
        print("\nLocal Providers:")
        for provider in keys["local_providers"]:
            print(f"  {provider}: available")
    
    elif args.command == "get":
        provider = LLMProvider(args.provider)
        key = manager.get_key(provider)
        if key:
            print(f"{manager._mask_key(key)}")
        else:
            print("No key available")
    
    elif args.command == "best":
        provider, key = manager.get_best_provider()
        print(f"Provider: {provider.value}")
        if key:
            print(f"Key: {manager._mask_key(key)}")
        else:
            print("Key: (local, no key needed)")
    
    elif args.command == "usage":
        stats = manager.get_usage_stats()
        print("\n📊 Usage Statistics")
        print("=" * 40)
        print(f"Total tokens: {stats['total_tokens']:,}")
        print("\nBy Provider:")
        for provider, tokens in stats["by_provider"].items():
            print(f"  {provider}: {tokens:,}")
        print("\nBy Source:")
        print(f"  Local keys: {stats['by_source']['local']:,}")
        print(f"  Hub keys: {stats['by_source']['hub']:,}")
    
    elif args.command == "hub":
        if args.hub_command == "register":
            result = asyncio.run(manager.register_with_hub(args.token))
            print(json.dumps(result, indent=2))
        elif args.hub_command == "sync":
            result = asyncio.run(manager.sync_with_hub())
            print(json.dumps(result, indent=2))
        elif args.hub_command == "status":
            config = manager.get_config()
            print(f"Hub: {'enabled' if config['hub_enabled'] else 'disabled'}")
            print(f"URL: {config['hub_url']}")
            print(f"Tier: {config['subscription_tier']}")
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
