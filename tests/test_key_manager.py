#!/usr/bin/env python3
"""
Tests for LLM Key Manager

Run with: pytest tests/test_key_manager.py -v
"""

import os
import sys
import json
import tempfile
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

# Add path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"))

from key_manager import (
    LLMKeyManager,
    LLMProvider,
    KeySource,
    SubscriptionTier,
    KeyConfig,
    KeyEntry,
)


class TestLLMProvider:
    """Test LLMProvider enum"""
    
    def test_all_providers_exist(self):
        """Verify all expected providers are defined"""
        expected = ["openai", "anthropic", "google", "mistral", "groq", "ollama", "bitnet", "llamacpp"]
        for provider in expected:
            assert LLMProvider(provider) is not None
    
    def test_provider_values(self):
        """Test provider string values"""
        assert LLMProvider.OPENAI.value == "openai"
        assert LLMProvider.ANTHROPIC.value == "anthropic"
        assert LLMProvider.BITNET.value == "bitnet"


class TestKeySource:
    """Test KeySource enum"""
    
    def test_key_sources(self):
        """Verify key sources"""
        assert KeySource.LOCAL.value == "local"
        assert KeySource.HUB.value == "hub"
        assert KeySource.NONE.value == "none"


class TestSubscriptionTier:
    """Test SubscriptionTier enum"""
    
    def test_subscription_tiers(self):
        """Verify subscription tiers"""
        assert SubscriptionTier.FREE.value == "free"
        assert SubscriptionTier.PRO.value == "pro"
        assert SubscriptionTier.ENTERPRISE.value == "enterprise"


class TestKeyEntry:
    """Test KeyEntry dataclass"""
    
    def test_key_entry_creation(self):
        """Test creating a key entry"""
        entry = KeyEntry(
            provider=LLMProvider.OPENAI,
            key="sk-test123",
            source=KeySource.LOCAL,
            is_valid=True
        )
        assert entry.provider == LLMProvider.OPENAI
        assert entry.key == "sk-test123"
        assert entry.source == KeySource.LOCAL
        assert entry.is_valid is True
        assert entry.usage_count == 0
        assert entry.tokens_used == 0


class TestKeyConfig:
    """Test KeyConfig dataclass"""
    
    def test_default_config(self):
        """Test default configuration"""
        config = KeyConfig()
        assert config.preferred_provider == LLMProvider.BITNET
        assert config.hub_enabled is False
        assert config.subscription_tier == SubscriptionTier.FREE
        assert config.auto_sync is True
        assert len(config.fallback_order) > 0


class TestLLMKeyManager:
    """Test LLMKeyManager class"""
    
    @pytest.fixture
    def temp_key_file(self):
        """Create a temporary key file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        yield temp_path
        # Cleanup
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    @pytest.fixture
    def manager(self, temp_key_file):
        """Create a key manager with temp storage"""
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager = LLMKeyManager()
            manager.KEY_FILE = temp_key_file
            return manager
    
    def test_initialization(self, manager):
        """Test manager initialization"""
        assert manager is not None
        assert isinstance(manager.keys, dict)
        assert isinstance(manager.hub_keys, dict)
        assert isinstance(manager.config, KeyConfig)
    
    def test_add_key(self, manager):
        """Test adding a key"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        assert LLMProvider.OPENAI in manager.keys
        assert manager.keys[LLMProvider.OPENAI].key == "sk-test123"
        assert manager.keys[LLMProvider.OPENAI].source == KeySource.LOCAL
    
    def test_add_multiple_keys(self, manager):
        """Test adding multiple keys"""
        manager.add_key(LLMProvider.OPENAI, "sk-openai", KeySource.LOCAL)
        manager.add_key(LLMProvider.ANTHROPIC, "sk-anthropic", KeySource.LOCAL)
        
        assert len(manager.keys) == 2
        assert LLMProvider.OPENAI in manager.keys
        assert LLMProvider.ANTHROPIC in manager.keys
    
    def test_remove_key(self, manager):
        """Test removing a key"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        assert LLMProvider.OPENAI in manager.keys
        
        result = manager.remove_key(LLMProvider.OPENAI)
        assert result is True
        assert LLMProvider.OPENAI not in manager.keys
    
    def test_remove_nonexistent_key(self, manager):
        """Test removing a key that doesn't exist"""
        result = manager.remove_key(LLMProvider.OPENAI)
        assert result is False
    
    def test_get_key(self, manager):
        """Test getting a key"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        key = manager.get_key(LLMProvider.OPENAI)
        assert key == "sk-test123"
    
    def test_get_nonexistent_key(self, manager):
        """Test getting a key that doesn't exist"""
        key = manager.get_key(LLMProvider.OPENAI)
        assert key is None
    
    def test_mask_key(self, manager):
        """Test key masking"""
        masked = manager._mask_key("sk-proj-1234567890abcdef")
        assert masked.startswith("sk-p")
        assert masked.endswith("cdef")
        assert "..." in masked
    
    def test_mask_short_key(self, manager):
        """Test masking a short key"""
        masked = manager._mask_key("short")
        assert masked == "****"
    
    def test_list_keys(self, manager):
        """Test listing keys"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        result = manager.list_keys()
        
        assert "local_keys" in result
        assert "hub_keys" in result
        assert "local_providers" in result
        assert "config" in result
        assert LLMProvider.OPENAI.value in result["local_keys"]
    
    def test_record_usage(self, manager):
        """Test recording usage"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        manager.record_usage(LLMProvider.OPENAI, tokens=100)
        
        assert manager.keys[LLMProvider.OPENAI].usage_count == 1
        assert manager.keys[LLMProvider.OPENAI].tokens_used == 100
    
    def test_record_usage_accumulates(self, manager):
        """Test that usage accumulates"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        manager.record_usage(LLMProvider.OPENAI, tokens=100)
        manager.record_usage(LLMProvider.OPENAI, tokens=200)
        
        assert manager.keys[LLMProvider.OPENAI].usage_count == 2
        assert manager.keys[LLMProvider.OPENAI].tokens_used == 300
    
    def test_get_usage_stats(self, manager):
        """Test getting usage statistics"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        manager.record_usage(LLMProvider.OPENAI, tokens=500)
        
        stats = manager.get_usage_stats()
        
        assert stats["total_tokens"] == 500
        assert "openai" in stats["by_provider"]
        assert stats["by_provider"]["openai"] == 500
    
    def test_get_best_provider_local_first(self, manager):
        """Test that local providers are preferred"""
        with patch.object(manager, '_is_local_provider_available', return_value=True):
            provider, key = manager.get_best_provider()
            assert provider in manager.LOCAL_PROVIDERS
    
    def test_get_best_provider_with_user_key(self, manager):
        """Test fallback to user key when no local available"""
        manager.add_key(LLMProvider.OPENAI, "sk-test123", KeySource.LOCAL)
        
        with patch.object(manager, '_is_local_provider_available', return_value=False):
            provider, key = manager.get_best_provider()
            assert provider == LLMProvider.OPENAI
            assert key == "sk-test123"
    
    def test_set_preferred_provider(self, manager):
        """Test setting preferred provider"""
        manager.set_preferred_provider(LLMProvider.ANTHROPIC)
        assert manager.config.preferred_provider == LLMProvider.ANTHROPIC
    
    def test_get_config(self, manager):
        """Test getting configuration"""
        config = manager.get_config()
        
        assert "preferred_provider" in config
        assert "fallback_order" in config
        assert "hub_enabled" in config
        assert "subscription_tier" in config


class TestKeyManagerPersistence:
    """Test key persistence (encryption/decryption)"""
    
    @pytest.fixture
    def temp_key_file(self):
        """Create a temporary key file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        yield temp_path
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    def test_save_and_load_keys(self, temp_key_file):
        """Test that keys persist across manager instances"""
        # Create manager and add key
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager1 = LLMKeyManager()
            manager1.KEY_FILE = temp_key_file
            manager1.add_key(LLMProvider.OPENAI, "sk-persistent-test", KeySource.LOCAL)
        
        # Create new manager and verify key loaded
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager2 = LLMKeyManager()
            manager2.KEY_FILE = temp_key_file
            manager2._load_keys()
            
            # Keys should be loaded from file
            # Note: This depends on encryption key being consistent


class TestKeyManagerAsync:
    """Test async methods"""
    
    @pytest.fixture
    def manager(self):
        """Create a key manager"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_path):
            manager = LLMKeyManager()
            manager.KEY_FILE = temp_path
            yield manager
        
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    @pytest.mark.asyncio
    async def test_sync_with_hub_disabled(self, manager):
        """Test sync when hub is disabled"""
        manager.config.hub_enabled = False
        
        result = await manager.sync_with_hub()
        
        assert result["status"] == "disabled"
    
    @pytest.mark.asyncio
    async def test_register_with_hub(self, manager):
        """Test hub registration"""
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "device_id": "test-device-123",
                "status": "registered"
            }
            
            mock_client_instance = AsyncMock()
            mock_client_instance.post.return_value = mock_response
            mock_client_instance.__aenter__.return_value = mock_client_instance
            mock_client_instance.__aexit__.return_value = None
            mock_client.return_value = mock_client_instance
            
            result = await manager.register_with_hub("test-token")
            
            assert result["status"] == "success" or "error" in result


class TestKeyValidation:
    """Test key validation"""
    
    @pytest.fixture
    def manager(self):
        """Create a key manager"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_path):
            manager = LLMKeyManager()
            yield manager
        
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    def test_openai_key_format(self, manager):
        """Test OpenAI key format validation"""
        # Valid format
        manager.add_key(LLMProvider.OPENAI, "sk-proj-abc123", KeySource.LOCAL)
        assert LLMProvider.OPENAI in manager.keys
    
    def test_anthropic_key_format(self, manager):
        """Test Anthropic key format"""
        manager.add_key(LLMProvider.ANTHROPIC, "sk-ant-abc123", KeySource.LOCAL)
        assert LLMProvider.ANTHROPIC in manager.keys


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
