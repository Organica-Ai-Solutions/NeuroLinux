#!/usr/bin/env python3
"""
🤖 NeuroLinux Unified LLM Client

Provides a unified interface to all LLM providers with automatic
key management and fallback.

Usage:
    from llm_client import LLMClient
    
    client = LLMClient()
    response = await client.generate("Hello, world!")
    
    # Or with specific provider
    response = await client.generate("Hello", provider="openai")
"""

import os
import sys
import json
import asyncio
import logging
from typing import Optional, Dict, Any, List, AsyncGenerator
from dataclasses import dataclass
from enum import Enum

# Add path for key_manager
sys.path.insert(0, "/opt/neurolinux")

try:
    from key_manager import LLMKeyManager, LLMProvider, KeySource
    KEY_MANAGER_AVAILABLE = True
except ImportError:
    KEY_MANAGER_AVAILABLE = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("llm_client")


@dataclass
class LLMResponse:
    """Response from LLM"""
    text: str
    provider: str
    model: str
    tokens_used: int
    finish_reason: str = "stop"
    raw_response: Optional[Dict] = None


class LLMClient:
    """
    Unified LLM Client with automatic key management
    
    Priority:
    1. Local models (BitNet, llama.cpp, Ollama)
    2. User's own API keys
    3. NIS Hub pooled keys
    """
    
    # Default models per provider
    DEFAULT_MODELS = {
        LLMProvider.OPENAI: "gpt-4o-mini",
        LLMProvider.ANTHROPIC: "claude-3-haiku-20240307",
        LLMProvider.GOOGLE: "gemini-1.5-flash",
        LLMProvider.MISTRAL: "mistral-small-latest",
        LLMProvider.GROQ: "llama-3.1-8b-instant",
        LLMProvider.OLLAMA: "llama3.2",
        LLMProvider.BITNET: "bitnet-3b",
        LLMProvider.LLAMACPP: "tinyllama",
    }
    
    # Local endpoints
    LOCAL_ENDPOINTS = {
        LLMProvider.BITNET: "http://localhost:8001",
        LLMProvider.LLAMACPP: "http://localhost:8080",
        LLMProvider.OLLAMA: "http://localhost:11434",
    }
    
    def __init__(self):
        if KEY_MANAGER_AVAILABLE:
            self.key_manager = LLMKeyManager()
        else:
            self.key_manager = None
            logger.warning("Key manager not available, using environment variables")
        
        self._http_client = None
    
    async def _get_http_client(self):
        """Get or create HTTP client"""
        if self._http_client is None:
            import httpx
            self._http_client = httpx.AsyncClient(timeout=120.0)
        return self._http_client
    
    async def close(self):
        """Close HTTP client"""
        if self._http_client:
            await self._http_client.aclose()
            self._http_client = None
    
    def _get_api_key(self, provider: LLMProvider) -> Optional[str]:
        """Get API key for provider - checks key manager first, then env vars"""
        # Environment variable mapping
        env_map = {
            LLMProvider.OPENAI: "OPENAI_API_KEY",
            LLMProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
            LLMProvider.GOOGLE: "GOOGLE_API_KEY",
            LLMProvider.MISTRAL: "MISTRAL_API_KEY",
            LLMProvider.GROQ: "GROQ_API_KEY",
        }
        
        # Try key manager first
        if self.key_manager:
            key = self.key_manager.get_key(provider)
            if key:
                return key
        
        # Always check environment variables as fallback
        env_key = os.environ.get(env_map.get(provider, ""))
        if env_key:
            logger.info(f"Using API key from environment for {provider.value}")
            return env_key
        
        return None
    
    def _record_usage(self, provider: LLMProvider, tokens: int):
        """Record token usage"""
        if self.key_manager:
            self.key_manager.record_usage(provider, tokens)
    
    async def generate(
        self,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 1000,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> LLMResponse:
        """
        Generate text from LLM
        
        Args:
            prompt: User prompt
            provider: Specific provider (optional, uses best available)
            model: Specific model (optional, uses default for provider)
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            system_prompt: System prompt (optional)
            
        Returns:
            LLMResponse with generated text
        """
        # Get provider
        if provider:
            llm_provider = LLMProvider(provider)
            api_key = self._get_api_key(llm_provider)
        else:
            # Use best available
            if self.key_manager:
                llm_provider, api_key = self.key_manager.get_best_provider()
            else:
                # Default to local
                llm_provider = LLMProvider.BITNET
                api_key = None
        
        # Get model
        if not model:
            model = self.DEFAULT_MODELS.get(llm_provider, "default")
        
        logger.info(f"Using provider: {llm_provider.value}, model: {model}")
        
        # Route to appropriate handler
        if llm_provider == LLMProvider.OPENAI:
            return await self._call_openai(prompt, model, api_key, max_tokens, temperature, system_prompt)
        elif llm_provider == LLMProvider.ANTHROPIC:
            return await self._call_anthropic(prompt, model, api_key, max_tokens, temperature, system_prompt)
        elif llm_provider == LLMProvider.GOOGLE:
            return await self._call_google(prompt, model, api_key, max_tokens, temperature, system_prompt)
        elif llm_provider == LLMProvider.MISTRAL:
            return await self._call_mistral(prompt, model, api_key, max_tokens, temperature, system_prompt)
        elif llm_provider == LLMProvider.GROQ:
            return await self._call_groq(prompt, model, api_key, max_tokens, temperature, system_prompt)
        elif llm_provider == LLMProvider.OLLAMA:
            return await self._call_ollama(prompt, model, max_tokens, temperature, system_prompt)
        elif llm_provider in [LLMProvider.BITNET, LLMProvider.LLAMACPP]:
            return await self._call_local(prompt, llm_provider, model, max_tokens, temperature, system_prompt)
        else:
            raise ValueError(f"Unsupported provider: {llm_provider}")
    
    async def _call_openai(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call OpenAI API"""
        client = await self._get_http_client()
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature
            }
        )
        response.raise_for_status()
        data = response.json()
        
        tokens = data.get("usage", {}).get("total_tokens", 0)
        self._record_usage(LLMProvider.OPENAI, tokens)
        
        return LLMResponse(
            text=data["choices"][0]["message"]["content"],
            provider="openai",
            model=model,
            tokens_used=tokens,
            finish_reason=data["choices"][0].get("finish_reason", "stop"),
            raw_response=data
        )
    
    async def _call_anthropic(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call Anthropic API"""
        client = await self._get_http_client()
        
        body = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]
        }
        if system_prompt:
            body["system"] = system_prompt
        
        response = await client.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json"
            },
            json=body
        )
        response.raise_for_status()
        data = response.json()
        
        tokens = data.get("usage", {}).get("input_tokens", 0) + data.get("usage", {}).get("output_tokens", 0)
        self._record_usage(LLMProvider.ANTHROPIC, tokens)
        
        return LLMResponse(
            text=data["content"][0]["text"],
            provider="anthropic",
            model=model,
            tokens_used=tokens,
            finish_reason=data.get("stop_reason", "stop"),
            raw_response=data
        )
    
    async def _call_google(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call Google AI API"""
        client = await self._get_http_client()
        
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        
        response = await client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            params={"key": api_key},
            json={
                "contents": [{"parts": [{"text": full_prompt}]}],
                "generationConfig": {
                    "maxOutputTokens": max_tokens,
                    "temperature": temperature
                }
            }
        )
        response.raise_for_status()
        data = response.json()
        
        tokens = data.get("usageMetadata", {}).get("totalTokenCount", 0)
        self._record_usage(LLMProvider.GOOGLE, tokens)
        
        return LLMResponse(
            text=data["candidates"][0]["content"]["parts"][0]["text"],
            provider="google",
            model=model,
            tokens_used=tokens,
            raw_response=data
        )
    
    async def _call_mistral(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call Mistral API"""
        client = await self._get_http_client()
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.post(
            "https://api.mistral.ai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature
            }
        )
        response.raise_for_status()
        data = response.json()
        
        tokens = data.get("usage", {}).get("total_tokens", 0)
        self._record_usage(LLMProvider.MISTRAL, tokens)
        
        return LLMResponse(
            text=data["choices"][0]["message"]["content"],
            provider="mistral",
            model=model,
            tokens_used=tokens,
            raw_response=data
        )
    
    async def _call_groq(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call Groq API"""
        client = await self._get_http_client()
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature
            }
        )
        response.raise_for_status()
        data = response.json()
        
        tokens = data.get("usage", {}).get("total_tokens", 0)
        self._record_usage(LLMProvider.GROQ, tokens)
        
        return LLMResponse(
            text=data["choices"][0]["message"]["content"],
            provider="groq",
            model=model,
            tokens_used=tokens,
            raw_response=data
        )
    
    async def _call_ollama(
        self, prompt: str, model: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call local Ollama"""
        client = await self._get_http_client()
        
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        
        response = await client.post(
            f"{self.LOCAL_ENDPOINTS[LLMProvider.OLLAMA]}/api/generate",
            json={
                "model": model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": temperature
                }
            }
        )
        response.raise_for_status()
        data = response.json()
        
        return LLMResponse(
            text=data.get("response", ""),
            provider="ollama",
            model=model,
            tokens_used=data.get("eval_count", 0),
            raw_response=data
        )
    
    async def _call_local(
        self, prompt: str, provider: LLMProvider, model: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> LLMResponse:
        """Call local BitNet or llama.cpp"""
        client = await self._get_http_client()
        
        endpoint = self.LOCAL_ENDPOINTS.get(provider, "http://localhost:8001")
        full_prompt = f"{system_prompt}\n\n{prompt}" if system_prompt else prompt
        
        try:
            response = await client.post(
                f"{endpoint}/generate",
                json={
                    "prompt": full_prompt,
                    "max_tokens": max_tokens,
                    "temperature": temperature
                }
            )
            response.raise_for_status()
            data = response.json()
            
            return LLMResponse(
                text=data.get("response", data.get("text", "")),
                provider=provider.value,
                model=model,
                tokens_used=data.get("tokens_used", 0),
                raw_response=data
            )
        except Exception as e:
            logger.error(f"Local LLM call failed: {e}")
            # Return error response
            return LLMResponse(
                text=f"[Local LLM unavailable: {e}]",
                provider=provider.value,
                model=model,
                tokens_used=0,
                finish_reason="error"
            )
    
    async def _stream_openai(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> AsyncGenerator[str, None]:
        """Stream from OpenAI using SSE."""
        client = await self._get_http_client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        async with client.stream(
            "POST",
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": messages,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "stream": True,
            },
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    if data.strip() == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                        delta = chunk["choices"][0]["delta"].get("content", "")
                        if delta:
                            yield delta
                    except (json.JSONDecodeError, KeyError, IndexError):
                        pass

    async def _stream_anthropic(
        self, prompt: str, model: str, api_key: str,
        max_tokens: int, temperature: float, system_prompt: Optional[str]
    ) -> AsyncGenerator[str, None]:
        """Stream from Anthropic using SSE."""
        client = await self._get_http_client()
        body: Dict[str, Any] = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
            "stream": True,
        }
        if system_prompt:
            body["system"] = system_prompt

        async with client.stream(
            "POST",
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json=body,
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if line.startswith("data: "):
                    data = line[6:]
                    try:
                        event = json.loads(data)
                        if event.get("type") == "content_block_delta":
                            delta = event.get("delta", {}).get("text", "")
                            if delta:
                                yield delta
                        elif event.get("type") == "message_stop":
                            break
                    except (json.JSONDecodeError, KeyError):
                        pass

    async def stream(
        self,
        prompt: str,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        max_tokens: int = 1000,
        temperature: float = 0.7,
        system_prompt: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Stream text from LLM (yields chunks). Supports true streaming for OpenAI and Anthropic."""
        if provider:
            llm_provider = LLMProvider(provider)
            api_key = self._get_api_key(llm_provider)
        else:
            if self.key_manager:
                llm_provider, api_key = self.key_manager.get_best_provider()
            else:
                llm_provider = LLMProvider.BITNET
                api_key = None

        if not model:
            model = self.DEFAULT_MODELS.get(llm_provider, "default")

        if llm_provider == LLMProvider.OPENAI and api_key:
            async for chunk in self._stream_openai(prompt, model, api_key, max_tokens, temperature, system_prompt):
                yield chunk
        elif llm_provider == LLMProvider.ANTHROPIC and api_key:
            async for chunk in self._stream_anthropic(prompt, model, api_key, max_tokens, temperature, system_prompt):
                yield chunk
        else:
            response = await self.generate(
                prompt=prompt, provider=provider, model=model,
                max_tokens=max_tokens, temperature=temperature, system_prompt=system_prompt
            )
            yield response.text
    
    def get_available_providers(self) -> List[str]:
        """Get list of available providers"""
        available = []
        
        # Check local providers
        for provider in [LLMProvider.BITNET, LLMProvider.LLAMACPP, LLMProvider.OLLAMA]:
            if self.key_manager and self.key_manager._is_local_provider_available(provider):
                available.append(provider.value)
        
        # Check cloud providers with keys
        for provider in [LLMProvider.OPENAI, LLMProvider.ANTHROPIC, LLMProvider.GOOGLE, 
                         LLMProvider.MISTRAL, LLMProvider.GROQ]:
            if self._get_api_key(provider):
                available.append(provider.value)
        
        return available
    
    def get_status(self) -> Dict[str, Any]:
        """Get client status"""
        return {
            "available_providers": self.get_available_providers(),
            "key_manager_available": KEY_MANAGER_AVAILABLE,
            "preferred_provider": self.key_manager.config.preferred_provider.value if self.key_manager else "bitnet"
        }


# Singleton instance
_client: Optional[LLMClient] = None

def get_llm_client() -> LLMClient:
    """Get singleton LLM client"""
    global _client
    if _client is None:
        _client = LLMClient()
    return _client


# CLI for testing
async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="NeuroLinux LLM Client")
    parser.add_argument("prompt", nargs="*", help="Prompt text")
    parser.add_argument("-p", "--provider", help="LLM provider")
    parser.add_argument("-m", "--model", help="Model name")
    parser.add_argument("-t", "--max-tokens", type=int, default=500)
    parser.add_argument("--status", action="store_true", help="Show status")
    
    args = parser.parse_args()
    
    client = get_llm_client()
    
    if args.status:
        status = client.get_status()
        print(json.dumps(status, indent=2))
        return
    
    if not args.prompt:
        print("Usage: llm_client.py <prompt>")
        print("       llm_client.py --status")
        return
    
    prompt = " ".join(args.prompt)
    
    try:
        response = await client.generate(
            prompt=prompt,
            provider=args.provider,
            model=args.model,
            max_tokens=args.max_tokens
        )
        
        print(f"\n🤖 [{response.provider}/{response.model}]")
        print("-" * 50)
        print(response.text)
        print("-" * 50)
        print(f"Tokens: {response.tokens_used}")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
