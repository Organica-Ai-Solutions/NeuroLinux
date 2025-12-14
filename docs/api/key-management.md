# LLM API Key Management

## Overview

NeuroLinux uses a **hybrid key management system** that supports:

1. **Local Keys** - Your own API keys stored encrypted on the device
2. **Hub Keys** - Organica-provided pooled keys via NIS Hub subscription
3. **Local Models** - BitNet/llama.cpp that don't require any keys

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      NIS Hub (AWS)                          │
│  • User authentication & subscriptions                      │
│  • Pooled API keys (Pro/Enterprise tiers)                   │
│  • Device registry & key sync                               │
│  • Usage tracking & quotas                                  │
└─────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ↓               ↓               ↓
        NeuroLinux #1   NeuroLinux #2   NeuroLinux #3
        ┌─────────────────────────────────────────┐
        │  Local Key Manager                      │
        │  • Encrypted storage (/etc/neurolinux/) │
        │  • User's own keys (never shared)       │
        │  • Hub keys (synced from cloud)         │
        │  • BitNet/llama.cpp (no keys needed)    │
        └─────────────────────────────────────────┘
```

## Priority Order

When requesting an LLM, the system checks providers in this order:

1. **Local Models** (BitNet, llama.cpp, Ollama) - Always available, no keys
2. **User's Own Keys** - Stored encrypted on device
3. **Hub Pooled Keys** - Requires Pro/Enterprise subscription

## Subscription Tiers

| Tier | Price | Features |
|------|-------|----------|
| **Free** | $0 | Bring your own keys, local models only |
| **Pro** | $9.99/mo | 100K tokens/month pooled access to all providers |
| **Enterprise** | Custom | Unlimited tokens, dedicated keys, SLA guarantee |

## Supported Providers

| Provider | Key Format | Local Alternative |
|----------|------------|-------------------|
| OpenAI | `sk-...` | BitNet, llama.cpp |
| Anthropic | `sk-ant-...` | BitNet, llama.cpp |
| Google AI | `AIza...` | - |
| Mistral | `...` | Ollama (mistral) |
| Groq | `gsk_...` | - |

## CLI Commands

### List Keys

```bash
neuroctl keys list
```

Output:
```
🔐 LLM Key Configuration
==================================================
  Subscription Tier: FREE
  Hub Integration: Disabled
  Preferred Provider: bitnet

  Local Keys (Your Own):
    ✓ openai       sk-...xxxx           (used 42x, 15,230 tokens)
    ✓ anthropic    sk-ant-...yyyy       (used 18x, 8,450 tokens)

  Hub Keys (Organica Pooled):
    (none - upgrade to Pro for pooled access)

  Local Providers (No Key Needed):
    ✓ bitnet
    ✓ llamacpp
```

### Add Key

```bash
neuroctl keys add <provider> <key>

# Examples:
neuroctl keys add openai sk-proj-xxxxxxxxxxxxx
neuroctl keys add anthropic sk-ant-xxxxxxxxxxxxx
neuroctl keys add google AIzaSyxxxxxxxxxxxxx
```

### Remove Key

```bash
neuroctl keys remove <provider>

# Example:
neuroctl keys remove openai
```

### Get Best Provider

```bash
neuroctl keys best
```

Output:
```
🎯 Best Available Provider:
  Provider: bitnet
  Key: (local model, no key needed)
```

### View Usage

```bash
neuroctl keys usage
```

Output:
```
📊 Token Usage Statistics
==================================================
  Total Tokens: 23,680

  By Provider:
    openai       15,230 tokens
    anthropic     8,450 tokens

  By Source:
    Local Keys: 23,680
    Hub Keys:   0
```

### Hub Integration

```bash
# Register device with NIS Hub
neuroctl keys hub --subaction register --token <hub_token>

# Sync keys from hub
neuroctl keys hub --subaction sync

# Check hub status
neuroctl keys hub --subaction status
```

### Configuration

```bash
# View configuration
neuroctl keys config

# Set preferred provider
neuroctl keys config --subaction prefer --provider openai
```

## NIS Hub API

Base URL: `https://hub.neurolinux.ai/api/keys`

### Add User Key

```http
POST /api/keys/add
Authorization: Bearer <token>
Content-Type: application/json

{
  "provider": "openai",
  "key": "sk-..."
}
```

### List Keys

```http
GET /api/keys/list
Authorization: Bearer <token>
```

Response:
```json
[
  {
    "provider": "openai",
    "source": "user",
    "masked_key": "sk-...xxxx",
    "is_valid": true
  }
]
```

### Sync Keys to Device

```http
GET /api/keys/sync
Authorization: Bearer <token>
```

Response:
```json
{
  "tier": "pro",
  "quota_remaining": 85000,
  "keys": [
    {
      "provider": "openai",
      "key": "sk-...",
      "source": "user",
      "expires_at": null
    },
    {
      "provider": "anthropic",
      "key": "sk-ant-...",
      "source": "pooled",
      "expires_at": 1702656000
    }
  ]
}
```

### Record Usage

```http
POST /api/keys/usage
Authorization: Bearer <token>
Content-Type: application/json

{
  "provider": "openai",
  "tokens": 1500,
  "device_id": "neuro_abc123"
}
```

### Get Subscription

```http
GET /api/keys/subscription
Authorization: Bearer <token>
```

Response:
```json
{
  "tier": "pro",
  "quota": 100000,
  "quota_used": 15000,
  "quota_remaining": 85000,
  "features": {
    "own_keys": true,
    "pooled_keys": true,
    "priority_support": false,
    "sla": false
  }
}
```

### Register Device

```http
POST /api/keys/devices/register
Authorization: Bearer <token>
Content-Type: application/json

{
  "device_id": "neuro_abc123",
  "device_type": "neurolinux",
  "capabilities": ["llm", "vision", "voice"]
}
```

## Security

### Local Storage

- Keys stored in `/etc/neurolinux/keys.enc`
- AES-256 encryption using device-specific key
- Key derived from hardware identifiers (CPU serial, machine-id)
- File permissions: `600` (owner read/write only)

### Hub Communication

- All API calls over HTTPS
- Bearer token authentication
- Pooled keys have 24-hour expiry
- Usage tracked per-device for quota enforcement

### Best Practices

1. **Use local models first** - BitNet/llama.cpp for privacy
2. **Store your own keys** - Never share with hub if privacy-critical
3. **Monitor usage** - Check `neuroctl keys usage` regularly
4. **Rotate keys** - Remove and re-add keys periodically

## Troubleshooting

### "No key available"

```bash
# Check what's configured
neuroctl keys list

# Add a key
neuroctl keys add openai sk-xxx

# Or use local model
neuroctl keys config --subaction prefer --provider bitnet
```

### "Hub sync failed"

```bash
# Check hub status
neuroctl keys hub --subaction status

# Re-register if needed
neuroctl keys hub --subaction register --token <new_token>
```

### "Quota exceeded"

- Upgrade to Pro/Enterprise tier
- Use your own keys (no quota)
- Switch to local models

## Environment Variables

For Docker/CI environments:

```bash
# Direct key injection (not recommended for production)
export OPENAI_API_KEY=sk-xxx
export ANTHROPIC_API_KEY=sk-ant-xxx

# Hub token for automated sync
export NIS_HUB_TOKEN=nishub_xxx
```

## Python API

```python
from key_manager import LLMKeyManager, LLMProvider, KeySource

# Initialize
manager = LLMKeyManager()

# Add key
manager.add_key(LLMProvider.OPENAI, "sk-xxx", KeySource.LOCAL)

# Get best provider
provider, key = manager.get_best_provider()

# Record usage
manager.record_usage(LLMProvider.OPENAI, tokens=1500)

# Sync with hub
import asyncio
result = asyncio.run(manager.sync_with_hub())
```
