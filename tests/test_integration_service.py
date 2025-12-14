#!/usr/bin/env python3
"""
Tests for Integration Service

Run with: pytest tests/test_integration_service.py -v
"""

import os
import sys
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

# Add path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"))

# Mock the cognitive service before importing
sys.modules['cognitive_service'] = MagicMock()

from integration_service import app, ChatRequest, KeyAddRequest


class TestHealthEndpoints:
    """Test health and status endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with patch('integration_service.LLMKeyManager'):
            with patch('integration_service.get_llm_client'):
                with TestClient(app) as client:
                    yield client
    
    def test_health_endpoint(self, client):
        """Test /health endpoint"""
        response = client.get("/health")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data
        assert "components" in data
    
    def test_status_endpoint(self, client):
        """Test /status endpoint"""
        # Mock the app state
        app.state.key_manager = MagicMock()
        app.state.key_manager.config.subscription_tier.value = "free"
        app.state.key_manager.config.hub_enabled = False
        app.state.key_manager.keys = {}
        app.state.key_manager.hub_keys = {}
        app.state.key_manager.config.preferred_provider.value = "bitnet"
        
        app.state.llm_client = MagicMock()
        app.state.llm_client.get_status.return_value = {"available_providers": ["bitnet"]}
        
        app.state.cognitive = None
        
        response = client.get("/status")
        assert response.status_code == 200
        
        data = response.json()
        assert "key_manager" in data
        assert "llm_client" in data
        assert "cognitive" in data


class TestChatEndpoint:
    """Test chat endpoint"""
    
    @pytest.fixture
    def client(self):
        """Create test client with mocked dependencies"""
        with TestClient(app) as client:
            yield client
    
    @pytest.fixture
    def mock_llm_response(self):
        """Mock LLM response"""
        response = MagicMock()
        response.text = "Hello! I'm doing well."
        response.provider = "bitnet"
        response.model = "bitnet-3b"
        response.tokens_used = 50
        return response
    
    def test_chat_basic(self, client, mock_llm_response):
        """Test basic chat request"""
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(return_value=mock_llm_response)
        app.state.cognitive = None
        
        response = client.post("/chat", json={
            "message": "Hello, how are you?",
            "max_tokens": 100
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "provider" in data
        assert "model" in data
        assert "tokens_used" in data
    
    def test_chat_with_provider(self, client, mock_llm_response):
        """Test chat with specific provider"""
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(return_value=mock_llm_response)
        app.state.cognitive = None
        
        response = client.post("/chat", json={
            "message": "Hello",
            "provider": "openai",
            "max_tokens": 100
        })
        
        assert response.status_code == 200
    
    def test_chat_with_cognitive(self, client, mock_llm_response):
        """Test chat with cognitive processing enabled"""
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(return_value=mock_llm_response)
        
        # Mock cognitive service
        mock_cognitive = MagicMock()
        mock_cognitive.consciousness.evaluate_consciousness.return_value = {
            "level": "adaptive"
        }
        mock_cognitive.safety.assess_safety.return_value = {
            "safety_level": "safe",
            "proceed": True
        }
        app.state.cognitive = mock_cognitive
        
        response = client.post("/chat", json={
            "message": "What should I do?",
            "use_cognitive": True,
            "max_tokens": 100
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "cognitive_analysis" in data


class TestKeyManagementEndpoints:
    """Test key management endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with TestClient(app) as client:
            yield client
    
    @pytest.fixture
    def mock_key_manager(self):
        """Mock key manager"""
        km = MagicMock()
        km.list_keys.return_value = {
            "local_keys": {},
            "hub_keys": {},
            "local_providers": ["bitnet"],
            "config": {"tier": "free", "hub_enabled": False}
        }
        km.get_usage_stats.return_value = {
            "total_tokens": 0,
            "by_provider": {},
            "by_source": {"local": 0, "hub": 0}
        }
        km.get_config.return_value = {
            "preferred_provider": "bitnet",
            "fallback_order": ["bitnet", "openai"],
            "hub_enabled": False,
            "subscription_tier": "free"
        }
        return km
    
    def test_list_keys(self, client, mock_key_manager):
        """Test listing keys"""
        app.state.key_manager = mock_key_manager
        
        response = client.get("/keys")
        assert response.status_code == 200
        
        data = response.json()
        assert "local_keys" in data
        assert "hub_keys" in data
    
    def test_add_key(self, client, mock_key_manager):
        """Test adding a key"""
        app.state.key_manager = mock_key_manager
        
        response = client.post("/keys/add", json={
            "provider": "openai",
            "key": "sk-test123"
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "success"
        assert data["provider"] == "openai"
    
    def test_add_key_invalid_provider(self, client, mock_key_manager):
        """Test adding key with invalid provider"""
        app.state.key_manager = mock_key_manager
        
        response = client.post("/keys/add", json={
            "provider": "invalid_provider",
            "key": "sk-test123"
        })
        
        assert response.status_code == 400
    
    def test_remove_key(self, client, mock_key_manager):
        """Test removing a key"""
        mock_key_manager.remove_key.return_value = True
        app.state.key_manager = mock_key_manager
        
        response = client.delete("/keys/openai")
        assert response.status_code == 200
    
    def test_remove_key_not_found(self, client, mock_key_manager):
        """Test removing non-existent key"""
        mock_key_manager.remove_key.return_value = False
        app.state.key_manager = mock_key_manager
        
        response = client.delete("/keys/openai")
        assert response.status_code == 404
    
    def test_get_best_provider(self, client, mock_key_manager):
        """Test getting best provider"""
        from key_manager import LLMProvider
        mock_key_manager.get_best_provider.return_value = (LLMProvider.BITNET, None)
        mock_key_manager.LOCAL_PROVIDERS = {LLMProvider.BITNET}
        app.state.key_manager = mock_key_manager
        
        response = client.get("/keys/best")
        assert response.status_code == 200
        
        data = response.json()
        assert "provider" in data
        assert "has_key" in data
    
    def test_get_usage(self, client, mock_key_manager):
        """Test getting usage stats"""
        app.state.key_manager = mock_key_manager
        
        response = client.get("/keys/usage")
        assert response.status_code == 200
        
        data = response.json()
        assert "total_tokens" in data
    
    def test_get_config(self, client, mock_key_manager):
        """Test getting config"""
        app.state.key_manager = mock_key_manager
        
        response = client.get("/keys/config")
        assert response.status_code == 200
        
        data = response.json()
        assert "preferred_provider" in data


class TestLLMProviderEndpoints:
    """Test LLM provider endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with TestClient(app) as client:
            yield client
    
    def test_list_providers(self, client):
        """Test listing available providers"""
        app.state.llm_client = MagicMock()
        app.state.llm_client.get_available_providers.return_value = ["bitnet", "openai"]
        
        response = client.get("/llm/providers")
        assert response.status_code == 200
        
        data = response.json()
        assert "providers" in data
        assert isinstance(data["providers"], list)


class TestCognitiveEndpoints:
    """Test cognitive service endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with TestClient(app) as client:
            yield client
    
    def test_cognitive_capabilities_unavailable(self, client):
        """Test cognitive capabilities when service unavailable"""
        with patch('integration_service.COGNITIVE_AVAILABLE', False):
            response = client.get("/cognitive/capabilities")
            assert response.status_code == 503
    
    def test_cognitive_process_unavailable(self, client):
        """Test cognitive process when service unavailable"""
        with patch('integration_service.COGNITIVE_AVAILABLE', False):
            response = client.post("/cognitive/process", json={
                "capability": "consciousness",
                "params": {}
            })
            assert response.status_code == 503


class TestSystemEndpoints:
    """Test system endpoints"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with TestClient(app) as client:
            yield client
    
    def test_list_services(self, client):
        """Test listing services"""
        with patch('httpx.AsyncClient') as mock_client:
            mock_instance = AsyncMock()
            mock_instance.__aenter__.return_value = mock_instance
            mock_instance.__aexit__.return_value = None
            mock_instance.get.side_effect = Exception("Connection refused")
            mock_client.return_value = mock_instance
            
            response = client.get("/system/services")
            assert response.status_code == 200
            
            data = response.json()
            assert "services" in data
    
    def test_system_command(self, client):
        """Test system command interpretation"""
        app.state.cognitive = None
        
        mock_response = MagicMock()
        mock_response.text = "This command would list files"
        mock_response.provider = "bitnet"
        
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(return_value=mock_response)
        
        response = client.post("/system/command", params={
            "command": "ls -la",
            "use_llm": True
        })
        
        assert response.status_code == 200
        data = response.json()
        assert "command" in data


class TestRequestModels:
    """Test Pydantic request models"""
    
    def test_chat_request_defaults(self):
        """Test ChatRequest default values"""
        request = ChatRequest(message="Hello")
        
        assert request.message == "Hello"
        assert request.provider is None
        assert request.model is None
        assert request.max_tokens == 1000
        assert request.temperature == 0.7
        assert request.system_prompt is None
        assert request.use_cognitive is False
    
    def test_chat_request_custom(self):
        """Test ChatRequest with custom values"""
        request = ChatRequest(
            message="Hello",
            provider="openai",
            model="gpt-4",
            max_tokens=500,
            temperature=0.5,
            use_cognitive=True
        )
        
        assert request.provider == "openai"
        assert request.model == "gpt-4"
        assert request.max_tokens == 500
        assert request.temperature == 0.5
        assert request.use_cognitive is True
    
    def test_key_add_request(self):
        """Test KeyAddRequest"""
        request = KeyAddRequest(provider="openai", key="sk-test")
        
        assert request.provider == "openai"
        assert request.key == "sk-test"


class TestErrorHandling:
    """Test error handling"""
    
    @pytest.fixture
    def client(self):
        """Create test client"""
        with TestClient(app) as client:
            yield client
    
    def test_chat_error_handling(self, client):
        """Test chat error handling"""
        app.state.llm_client = MagicMock()
        app.state.llm_client.generate = AsyncMock(side_effect=Exception("LLM Error"))
        app.state.cognitive = None
        
        response = client.post("/chat", json={
            "message": "Hello"
        })
        
        assert response.status_code == 500


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
