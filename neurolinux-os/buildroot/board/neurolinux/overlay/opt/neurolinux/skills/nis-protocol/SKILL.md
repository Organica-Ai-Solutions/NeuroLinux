---
name: nis-protocol
description: >
  Bridge to the NIS Protocol AI server (running on the PC/H100). Routes
  complex AI queries, consciousness processing, multi-model inference,
  and agent orchestration to the full NIS Protocol stack. Use when the
  user asks complex questions, needs AI reasoning, or wants to invoke
  NIS Protocol agents directly.
metadata:
  {
    "neurolinux": {
      "emoji": "🧠",
      "category": "ai",
      "requires": {
        "env": ["NIS_PROTOCOL_URL"],
        "network": true
      },
      "os": ["linux"],
      "primaryEnv": "NIS_PROTOCOL_URL"
    }
  }
---

# NIS Protocol Bridge Skill

Routes AI requests from NeuroLinux Pi to the NIS Protocol server running
on the PC or H100.

## Architecture

```
NeuroLinux Pi (edge)          NIS Protocol (PC/H100)
    neurolinux-agent   ──────→  /v4/agents/chat
    camera-cosmos      ──────→  /cookoff/robot-plan
    nis-protocol skill ──────→  /openclaw/invoke
                       ──────→  /v4/consciousness/*
                       ──────→  /cosmos/*
```

## Configuration

Set in `/opt/neurolinux/.env`:
```
NIS_PROTOCOL_URL=http://192.168.1.160:8000
```

## NIS Protocol Endpoints Used

| Endpoint | Purpose |
|---|---|
| `POST /v4/agents/chat` | Multi-agent AI chat |
| `POST /cookoff/robot-plan` | Cosmos vision → robot action |
| `POST /openclaw/invoke` | OpenClaw-compatible skill invocation |
| `GET /v4/agents` | List available agents |
| `POST /v4/consciousness/process` | Consciousness processing |
| `POST /cosmos/reason` | NVIDIA Cosmos reasoning |

## Skill Invocation Format

```json
POST /skill/invoke
{
  "skill": "nis-protocol",
  "action": "chat",
  "params": {
    "message": "What is the optimal trajectory for the robot arm?",
    "context": {"device": "neurolinux-pi", "camera": true}
  }
}
```

## Failover

If NIS Protocol is unreachable:
1. Falls back to local responses for hardware commands
2. Queues AI requests for when connection restores
3. Uses cached responses for repeated queries
