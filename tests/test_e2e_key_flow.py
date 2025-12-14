#!/usr/bin/env python3
"""
End-to-End Tests for Key Management Flow

Tests the complete flow:
1. Add API key locally
2. Sync with Hub
3. Use key for LLM call
4. Track usage
5. Verify across services

Run with: pytest tests/test_e2e_key_flow.py -v
"""

import pytest
import asyncio
import sys
import os
import tempfile
from unittest.mock import MagicMock, AsyncMock, patch

# Add paths
sys.path.insert(0, os.path.join(
    os.path.dirname(__file__), '..', 
    'neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux'
))


class TestEndToEndKeyFlow:
    """End-to-end tests for key management"""
    
    @pytest.fixture
    def temp_key_file(self):
        """Create temporary key file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        yield temp_path
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    @pytest.fixture
    def key_manager(self, temp_key_file):
        """Create key manager with temp storage"""
        from key_manager import LLMKeyManager
        
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager = LLMKeyManager()
            manager.KEY_FILE = temp_key_file
            return manager
    
    def test_e2e_add_key_and_use(self, key_manager):
        """Test adding a key and using it"""
        from key_manager import LLMProvider, KeySource
        
        # Step 1: Add key
        key_manager.add_key(LLMProvider.OPENAI, "sk-test-e2e-key", KeySource.LOCAL)
        
        # Step 2: Verify key is stored
        assert LLMProvider.OPENAI in key_manager.keys
        assert key_manager.get_key(LLMProvider.OPENAI) == "sk-test-e2e-key"
        
        # Step 3: Get best provider (should return our key)
        with patch.object(key_manager, '_is_local_provider_available', return_value=False):
            provider, key = key_manager.get_best_provider()
            assert provider == LLMProvider.OPENAI
            assert key == "sk-test-e2e-key"
        
        # Step 4: Record usage
        key_manager.record_usage(LLMProvider.OPENAI, tokens=100)
        
        # Step 5: Verify usage tracked
        stats = key_manager.get_usage_stats()
        assert stats["total_tokens"] == 100
        assert stats["by_provider"]["openai"] == 100
    
    def test_e2e_key_priority_order(self, key_manager):
        """Test key priority: local models > user keys > hub keys"""
        from key_manager import LLMProvider, KeySource
        
        # Add user key
        key_manager.add_key(LLMProvider.ANTHROPIC, "sk-ant-test", KeySource.LOCAL)
        
        # With local model available, should prefer local
        with patch.object(key_manager, '_is_local_provider_available', return_value=True):
            provider, key = key_manager.get_best_provider()
            assert provider in key_manager.LOCAL_PROVIDERS
        
        # Without local model, should use user key
        with patch.object(key_manager, '_is_local_provider_available', return_value=False):
            provider, key = key_manager.get_best_provider()
            assert provider == LLMProvider.ANTHROPIC
            assert key == "sk-ant-test"
    
    def test_e2e_multiple_providers(self, key_manager):
        """Test with multiple providers configured"""
        from key_manager import LLMProvider, KeySource
        
        # Add multiple keys
        key_manager.add_key(LLMProvider.OPENAI, "sk-openai", KeySource.LOCAL)
        key_manager.add_key(LLMProvider.ANTHROPIC, "sk-ant", KeySource.LOCAL)
        key_manager.add_key(LLMProvider.GOOGLE, "AIza-google", KeySource.LOCAL)
        
        # Verify all stored
        assert len(key_manager.keys) == 3
        
        # List keys
        keys_list = key_manager.list_keys()
        assert len(keys_list["local_keys"]) == 3
        
        # Keys should be masked
        for provider, info in keys_list["local_keys"].items():
            assert "..." in info["masked_key"] or "****" in info["masked_key"]
    
    def test_e2e_key_removal(self, key_manager):
        """Test key removal flow"""
        from key_manager import LLMProvider, KeySource
        
        # Add key
        key_manager.add_key(LLMProvider.OPENAI, "sk-to-remove", KeySource.LOCAL)
        assert LLMProvider.OPENAI in key_manager.keys
        
        # Remove key
        result = key_manager.remove_key(LLMProvider.OPENAI)
        assert result == True
        assert LLMProvider.OPENAI not in key_manager.keys
        
        # Verify can't get removed key
        assert key_manager.get_key(LLMProvider.OPENAI) is None
    
    @pytest.mark.asyncio
    async def test_e2e_hub_sync_disabled(self, key_manager):
        """Test hub sync when disabled"""
        # Hub should be disabled by default
        assert key_manager.config.hub_enabled == False
        
        # Sync should return disabled status
        result = await key_manager.sync_with_hub()
        assert result["status"] == "disabled"
    
    @pytest.mark.asyncio
    async def test_e2e_hub_registration(self, key_manager):
        """Test hub registration flow"""
        # Mock HTTP client
        with patch('httpx.AsyncClient') as mock_client:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "device_id": "test-device-123",
                "status": "registered"
            }
            
            mock_instance = AsyncMock()
            mock_instance.post.return_value = mock_response
            mock_instance.__aenter__.return_value = mock_instance
            mock_instance.__aexit__.return_value = None
            mock_client.return_value = mock_instance
            
            result = await key_manager.register_with_hub("test-hub-token")
            
            # Should attempt registration
            assert "status" in result
    
    def test_e2e_config_persistence(self, temp_key_file):
        """Test configuration persists across instances"""
        from key_manager import LLMKeyManager, LLMProvider, KeySource
        
        # Create first instance and add key
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager1 = LLMKeyManager()
            manager1.KEY_FILE = temp_key_file
            manager1.add_key(LLMProvider.OPENAI, "sk-persistent", KeySource.LOCAL)
            manager1.set_preferred_provider(LLMProvider.OPENAI)
        
        # Create second instance
        with patch.object(LLMKeyManager, 'KEY_FILE', temp_key_file):
            manager2 = LLMKeyManager()
            manager2.KEY_FILE = temp_key_file
            manager2._load_keys()
            
            # Config should persist
            assert manager2.config.preferred_provider == LLMProvider.OPENAI


class TestEndToEndLLMClient:
    """End-to-end tests for LLM client"""
    
    @pytest.fixture
    def llm_client(self):
        """Create LLM client"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            from llm_client import LLMClient
            return LLMClient()
    
    @pytest.mark.asyncio
    async def test_e2e_generate_local(self, llm_client):
        """Test generation with local model"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Hello from local LLM!",
            "tokens_used": 25
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(llm_client, '_get_http_client', return_value=mock_http):
            with patch.object(llm_client, '_call_local') as mock_call:
                from llm_client import LLMResponse
                mock_call.return_value = LLMResponse(
                    text="Hello from local!",
                    provider="bitnet",
                    model="bitnet-3b",
                    tokens_used=25
                )
                
                response = await llm_client.generate(
                    prompt="Hello",
                    provider="bitnet"
                )
                
                assert response.text == "Hello from local!"
                assert response.provider == "bitnet"
    
    @pytest.mark.asyncio
    async def test_e2e_generate_with_key(self, llm_client):
        """Test generation with API key"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello from OpenAI!"}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 50}
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(llm_client, '_get_http_client', return_value=mock_http):
            with patch.object(llm_client, '_get_api_key', return_value="sk-test"):
                response = await llm_client._call_openai(
                    prompt="Hello",
                    model="gpt-4o-mini",
                    api_key="sk-test",
                    max_tokens=100,
                    temperature=0.7,
                    system_prompt=None
                )
                
                assert response.text == "Hello from OpenAI!"
                assert response.provider == "openai"
                assert response.tokens_used == 50
    
    def test_e2e_get_available_providers(self, llm_client):
        """Test getting available providers"""
        providers = llm_client.get_available_providers()
        assert isinstance(providers, list)
    
    def test_e2e_client_status(self, llm_client):
        """Test client status"""
        status = llm_client.get_status()
        
        assert "available_providers" in status
        assert "key_manager_available" in status
        assert "preferred_provider" in status


class TestEndToEndIntegrationService:
    """End-to-end tests for integration service"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        from fastapi.testclient import TestClient
        
        # Mock dependencies
        with patch('integration_service.LLMKeyManager'):
            with patch('integration_service.get_llm_client'):
                with patch('integration_service.COGNITIVE_AVAILABLE', False):
                    from integration_service import app
                    with TestClient(app) as client:
                        yield client
    
    def test_e2e_health_check(self, client):
        """Test health endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "components" in data
    
    def test_e2e_auth_flow(self, client):
        """Test authentication flow"""
        # Login
        response = client.post("/auth/login", json={
            "username": "demo",
            "password": "neurolinux"
        })
        
        # Should succeed or return auth unavailable
        assert response.status_code in [200, 503]
        
        if response.status_code == 200:
            data = response.json()
            assert "access_token" in data
            assert "refresh_token" in data
    
    def test_e2e_chat_flow(self, client):
        """Test chat flow"""
        from integration_service import app
        from llm_client import LLMResponse
        
        # Mock LLM client
        mock_response = LLMResponse(
            text="Hello! I'm doing well.",
            provider="bitnet",
            model="bitnet-3b",
            tokens_used=30
        )
        
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(return_value=mock_response)
        app.state.cognitive = None
        
        response = client.post("/chat", json={
            "message": "Hello, how are you?",
            "max_tokens": 100
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "provider" in data
    
    def test_e2e_keys_list(self, client):
        """Test keys listing"""
        from integration_service import app
        
        app.state.key_manager = MagicMock()
        app.state.key_manager.list_keys.return_value = {
            "local_keys": {},
            "hub_keys": {},
            "local_providers": ["bitnet"],
            "config": {"tier": "free"}
        }
        
        response = client.get("/keys")
        assert response.status_code == 200
        
        data = response.json()
        assert "local_keys" in data


class TestEndToEndSubscriptionTiers:
    """Test subscription tier functionality"""
    
    def test_free_tier_limits(self):
        """Test free tier has no pooled access"""
        from key_manager import LLMKeyManager, SubscriptionTier
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        
        try:
            with patch.object(LLMKeyManager, 'KEY_FILE', temp_path):
                manager = LLMKeyManager()
                
                # Free tier by default
                assert manager.config.subscription_tier == SubscriptionTier.FREE
                
                # Hub should be disabled
                assert manager.config.hub_enabled == False
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
    
    def test_tier_upgrade_flow(self):
        """Test tier upgrade simulation"""
        from key_manager import LLMKeyManager, SubscriptionTier
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.enc', delete=False) as f:
            temp_path = f.name
        
        try:
            with patch.object(LLMKeyManager, 'KEY_FILE', temp_path):
                manager = LLMKeyManager()
                
                # Simulate upgrade to Pro
                manager.config.subscription_tier = SubscriptionTier.PRO
                manager.config.hub_enabled = True
                manager.config.quota = 100000
                
                assert manager.config.subscription_tier == SubscriptionTier.PRO
                assert manager.config.hub_enabled == True
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
