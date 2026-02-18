---
name: docker-sandbox
description: >
  Run agent tasks in isolated Docker containers (OpenClaw sandbox pattern).
  Use when the user wants to run code safely, test scripts, or execute
  tasks without affecting the host system. Requires Docker.
metadata:
  {
    "neurolinux": {
      "emoji": "🐳",
      "category": "sandbox",
      "requires": {
        "bins": ["docker"],
        "services": ["docker"]
      },
      "os": ["linux"]
    }
  }
---

# Docker Sandbox Skill

Runs agent tasks in isolated Docker containers following the OpenClaw
sandbox pattern. Each task gets its own container with limited resources.

## Container Defaults

```yaml
image: python:3.11-slim
network: none          # No internet by default
mem_limit: 512m
cpu_quota: 50000       # 50% of one core
pids_limit: 64
read_only: false
user: "1000:1000"      # Non-root
```

## Commands via `/agent/chat`

| Intent | Message |
|---|---|
| Run Python snippet | `run python: print("hello")` |
| Test script | `docker run script.py` |
| List containers | `docker ps` |
| Container status | `docker status` |

## Direct API

```
POST /sandbox/run
{
  "code": "print('Hello from sandbox')",
  "language": "python",
  "timeout": 30,
  "network": false
}

→ {
  "stdout": "Hello from sandbox\n",
  "stderr": "",
  "exit_code": 0,
  "runtime_ms": 245
}
```

## Security

- Containers run as non-root (uid 1000)
- Network disabled by default (opt-in with `"network": true`)
- Auto-removed after completion
- Resource limits enforced by cgroups
- Host filesystem not mounted
