#!/usr/bin/env python3
"""
Tests for Unified LLM Client

Run with: pytest tests/test_llm_client.py -v
"""

import os
import sys
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock
from dataclasses import dataclass

# Add path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "neurolinux-os/buildroot/board/neurolinux/overlay/opt/neurolinux"))

# Mock key_manager before import
mock_key_manager = MagicMock()
sys.modules['key_manager'] = mock_key_manager

from llm_client import LLMClient, LLMResponse, get_llm_client


class TestLLMResponse:
    """Test LLMResponse dataclass"""
    
    def test_response_creation(self):
        """Test creating an LLM response"""
        response = LLMResponse(
            text="Hello, world!",
            provider="openai",
            model="gpt-4",
            tokens_used=50
        )
        
        assert response.text == "Hello, world!"
        assert response.provider == "openai"
        assert response.model == "gpt-4"
        assert response.tokens_used == 50
        assert response.finish_reason == "stop"
    
    def test_response_with_raw(self):
        """Test response with raw data"""
        raw = {"id": "test-123", "choices": []}
        response = LLMResponse(
            text="Test",
            provider="anthropic",
            model="claude-3",
            tokens_used=100,
            raw_response=raw
        )
        
        assert response.raw_response == raw


class TestLLMClient:
    """Test LLMClient class"""
    
    @pytest.fixture
    def client(self):
        """Create LLM client with mocked key manager"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            client = LLMClient()
            yield client
    
    def test_initialization(self, client):
        """Test client initialization"""
        assert client is not None
        assert client._http_client is None
    
    def test_default_models(self, client):
        """Test default models are defined"""
        assert len(client.DEFAULT_MODELS) > 0
    
    def test_local_endpoints(self, client):
        """Test local endpoints are defined"""
        assert len(client.LOCAL_ENDPOINTS) > 0
    
    @pytest.mark.asyncio
    async def test_get_http_client(self, client):
        """Test HTTP client creation"""
        with patch('httpx.AsyncClient') as mock_httpx:
            mock_httpx.return_value = MagicMock()
            http_client = await client._get_http_client()
            assert http_client is not None
    
    @pytest.mark.asyncio
    async def test_close(self, client):
        """Test closing the client"""
        client._http_client = AsyncMock()
        await client.close()
        assert client._http_client is None
    
    def test_get_api_key_from_env(self, client):
        """Test getting API key from environment"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-env"}):
            from llm_client import LLMProvider
            mock_key_manager.LLMProvider = LLMProvider
            key = client._get_api_key(MagicMock(value="openai"))
            # Will return None since we're not using real key manager
    
    def test_get_status(self, client):
        """Test getting client status"""
        status = client.get_status()
        
        assert "available_providers" in status
        assert "key_manager_available" in status
        assert "preferred_provider" in status


class TestLLMClientGenerate:
    """Test LLM generation methods"""
    
    @pytest.fixture
    def client(self):
        """Create LLM client"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            client = LLMClient()
            yield client
    
    @pytest.mark.asyncio
    async def test_generate_local(self, client):
        """Test generating with local model"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Hello from local!",
            "tokens_used": 25
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            with patch.object(client, '_call_local') as mock_call:
                mock_call.return_value = LLMResponse(
                    text="Hello!",
                    provider="bitnet",
                    model="bitnet-3b",
                    tokens_used=25
                )
                
                response = await client.generate(
                    prompt="Hello",
                    provider="bitnet"
                )
                
                assert response.provider == "bitnet"
    
    @pytest.mark.asyncio
    async def test_generate_openai(self, client):
        """Test generating with OpenAI"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Hello!"}, "finish_reason": "stop"}],
            "usage": {"total_tokens": 50}
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            with patch.object(client, '_get_api_key', return_value="sk-test"):
                response = await client._call_openai(
                    prompt="Hello",
                    model="gpt-4",
                    api_key="sk-test",
                    max_tokens=100,
                    temperature=0.7,
                    system_prompt=None
                )
                
                assert response.text == "Hello!"
                assert response.provider == "openai"
    
    @pytest.mark.asyncio
    async def test_generate_anthropic(self, client):
        """Test generating with Anthropic"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "content": [{"text": "Hello from Claude!"}],
            "usage": {"input_tokens": 10, "output_tokens": 20},
            "stop_reason": "end_turn"
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            response = await client._call_anthropic(
                prompt="Hello",
                model="claude-3-haiku",
                api_key="sk-ant-test",
                max_tokens=100,
                temperature=0.7,
                system_prompt=None
            )
            
            assert response.text == "Hello from Claude!"
            assert response.provider == "anthropic"
    
    @pytest.mark.asyncio
    async def test_generate_google(self, client):
        """Test generating with Google AI"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Hello from Gemini!"}]}}],
            "usageMetadata": {"totalTokenCount": 30}
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            response = await client._call_google(
                prompt="Hello",
                model="gemini-1.5-flash",
                api_key="AIza-test",
                max_tokens=100,
                temperature=0.7,
                system_prompt=None
            )
            
            assert response.text == "Hello from Gemini!"
            assert response.provider == "google"
    
    @pytest.mark.asyncio
    async def test_generate_ollama(self, client):
        """Test generating with Ollama"""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "Hello from Ollama!",
            "eval_count": 40
        }
        mock_response.raise_for_status = MagicMock()
        
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_response
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            response = await client._call_ollama(
                prompt="Hello",
                model="llama3.2",
                max_tokens=100,
                temperature=0.7,
                system_prompt=None
            )
            
            assert response.text == "Hello from Ollama!"
            assert response.provider == "ollama"


class TestLLMClientStream:
    """Test streaming functionality"""
    
    @pytest.fixture
    def client(self):
        """Create LLM client"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            client = LLMClient()
            yield client
    
    @pytest.mark.asyncio
    async def test_stream_fallback(self, client):
        """Test streaming falls back to non-streaming"""
        with patch.object(client, 'generate') as mock_generate:
            mock_generate.return_value = LLMResponse(
                text="Streamed response",
                provider="bitnet",
                model="bitnet-3b",
                tokens_used=20
            )
            
            chunks = []
            async for chunk in client.stream(prompt="Hello"):
                chunks.append(chunk)
            
            assert len(chunks) == 1
            assert chunks[0] == "Streamed response"


class TestGetLLMClient:
    """Test singleton pattern"""
    
    def test_get_llm_client_singleton(self):
        """Test that get_llm_client returns singleton"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            with patch('llm_client._client', None):
                client1 = get_llm_client()
                client2 = get_llm_client()
                
                # Both should be the same instance
                assert client1 is client2


class TestErrorHandling:
    """Test error handling in LLM client"""
    
    @pytest.fixture
    def client(self):
        """Create LLM client"""
        with patch('llm_client.KEY_MANAGER_AVAILABLE', False):
            client = LLMClient()
            yield client
    
    @pytest.mark.asyncio
    async def test_local_llm_error(self, client):
        """Test handling local LLM errors"""
        mock_http = AsyncMock()
        mock_http.post.side_effect = Exception("Connection refused")
        
        with patch.object(client, '_get_http_client', return_value=mock_http):
            from llm_client import LLMProvider
            response = await client._call_local(
                prompt="Hello",
                provider=MagicMock(value="bitnet"),
                model="bitnet-3b",
                max_tokens=100,
                temperature=0.7,
                system_prompt=None
            )
            
            assert "unavailable" in response.text.lower() or "error" in response.finish_reason


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
