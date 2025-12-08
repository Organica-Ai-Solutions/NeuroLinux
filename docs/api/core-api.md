# Core API Reference

The Core Gateway API routes requests to individual agents and provides system status.

**Base URL:** `http://localhost:8000`  
**File:** `src/main.py`

## Endpoints

### Health Check

Check if the core service is running.

```http
GET /health
```

**Response:**

```json
{
  "status": "healthy",
  "service": "core"
}
```

### System Status

Get aggregated status of all agents.

```http
GET /status
```

**Response:**

```json
{
  "core": "healthy",
  "agents": {
    "vision": {
      "status": "healthy",
      "url": "http://localhost:8001"
    },
    "voice": {
      "status": "healthy",
      "url": "http://localhost:8002"
    },
    "reasoning": {
      "status": "offline",
      "url": "http://localhost:8003"
    }
  },
  "infrastructure": {
    "redis": "connected",
    "kafka": "connected"
  }
}
```

### Agent Proxy

Route requests to specific agents.

```http
ANY /agent/{agent_name}/{path}
```

**Examples:**

```bash
# Vision detection
curl -X POST http://localhost:8000/agent/vision/detect \
  -F "file=@image.jpg"

# Voice transcription
curl -X POST http://localhost:8000/agent/voice/transcribe \
  -F "file=@audio.wav"

# Reasoning query
curl -X POST http://localhost:8000/agent/reasoning/generate \
  -H "Content-Type: application/json" \
  -d '{"prompt": "What is AI?"}'
```

**Agent Names:**

| Name | Port | Description |
|------|------|-------------|
| `vision` | 8001 | Object detection |
| `voice` | 8002 | Speech recognition |
| `reasoning` | 8003 | LLM inference |

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `VISION_AGENT_URL` | `http://localhost:8001` | Vision agent URL |
| `VOICE_AGENT_URL` | `http://localhost:8002` | Voice agent URL |
| `REASONING_AGENT_URL` | `http://localhost:8003` | Reasoning agent URL |
| `REDIS_HOST` | `localhost` | Redis host |
| `KAFKA_BOOTSTRAP_SERVERS` | `localhost:9092` | Kafka servers |

## Error Responses

### Agent Unavailable

```json
{
  "detail": "Agent 'vision' is not available",
  "status_code": 503
}
```

### Invalid Agent

```json
{
  "detail": "Unknown agent: invalid",
  "status_code": 404
}
```

## CORS

The API allows cross-origin requests:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

## Rate Limiting

No rate limiting by default. Add via reverse proxy:

```nginx
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;

server {
    location /api {
        limit_req zone=api burst=20;
        proxy_pass http://localhost:8000;
    }
}
```
