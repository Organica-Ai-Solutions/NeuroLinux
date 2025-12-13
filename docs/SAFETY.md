# NeuroLinux Safety & Security

> **Version**: 0.5.0 | **Last Updated**: December 2025

## Overview

NeuroLinux takes safety seriously. As an agentic AI system that can execute commands on real hardware, we implement multiple layers of protection to prevent unintended consequences.

**Core principle:** Engineers adopt tools they can debug at 3am. NeuroLinux is designed to be operable, inspectable, and trustworthy under failure.

## Command Safety Levels

All commands are classified into three safety levels:

| Level | Icon | Commands | Description |
|-------|------|----------|-------------|
| **Safe** | 🟢 | `system status`, `list services`, `help`, metrics | Read-only, no side effects |
| **Privileged** | 🟡 | `restart <service>`, `run command`, OTA | Mutates state, logged and auditable |
| **Hardware-Critical** | 🔴 | CAN send, robotics commands, actuator control | Direct hardware control, requires explicit confirmation |

### Safe Commands (🟢)

These commands are read-only and can be executed without confirmation:

```bash
# System information
GET /health
GET /v4/system/metrics
GET /v4/dashboard/complete
GET /v4/agents

# Hardware status (read-only)
GET /v4/can/status
GET /v4/camera/status

# AI queries
POST /v4/nis/chat?message=system%20status
POST /v4/nis/chat?message=help
POST /v4/nis/chat?message=list%20agents
```

### Privileged Commands (🟡)

These commands mutate system state and are logged:

```bash
# Service management
POST /v4/nis/chat?message=restart%20docker
POST /v4/nis/chat?message=restart%20neurolinux-core

# Shell execution
POST /v4/nis/chat?message=run%20command%20df%20-h

# OTA updates
POST /v4/ota/backup/{component}
POST /v4/ota/update
```

### Hardware-Critical Commands (🔴)

These commands directly control hardware and require explicit confirmation:

```bash
# CAN bus control
POST /v4/can/send
POST /v4/can/connect

# Robotics actuation
POST /v4/robotics/command
POST /v4/robotics/emergency_stop
```

## OTA Update Safety

Over-the-air updates are a critical attack surface. NeuroLinux implements multiple safeguards:

### Safety Guarantees

| Guarantee | Implementation |
|-----------|----------------|
| **Atomic Updates** | Components update as a unit or not at all |
| **Rollback Strategy** | Automatic rollback on health check failure |
| **Staged Deployment** | Backup → Update → Verify → Commit |
| **Health-Gated** | Updates blocked if system unhealthy |

### Update Flow

```text
1. PRE-CHECK
   ├── Verify system health
   ├── Check disk space
   └── Validate update signature

2. BACKUP
   ├── Snapshot current component
   ├── Store rollback point
   └── Verify backup integrity

3. UPDATE
   ├── Download update package
   ├── Verify checksum
   └── Apply update atomically

4. VERIFY
   ├── Run health checks
   ├── Test critical endpoints
   └── Validate agent status

5. COMMIT or ROLLBACK
   ├── If healthy → commit update
   └── If unhealthy → automatic rollback
```

### Rollback Triggers

Automatic rollback occurs if:

- Health endpoint returns non-200 within 60 seconds
- Any agent fails to start
- System temperature exceeds safe threshold
- Memory usage exceeds 90%
- Critical service crashes

## Threat Model

### Attack Surfaces

| Surface | Risk | Mitigation |
|---------|------|------------|
| **API Endpoints** | Unauthorized command execution | Authentication, rate limiting, command classification |
| **Natural Language** | Prompt injection | Intent validation, command whitelisting |
| **OTA Updates** | Malicious firmware | Signature verification, staged rollout |
| **CAN Bus** | Vehicle/robot hijacking | Message authentication, rate limiting |
| **Camera Stream** | Privacy violation | Local-only streaming, no cloud upload |

### Prompt Injection Defense

The agentic AI system validates all natural language commands:

1. **Intent Classification** - Commands are classified before execution
2. **Whitelist Matching** - Only known-safe patterns execute automatically
3. **Confirmation Required** - Privileged commands require explicit confirmation
4. **Audit Logging** - All commands are logged with timestamps

### Agent Isolation

Each agent operates in a bounded domain:

| Agent | Can Access | Cannot Access |
|-------|------------|---------------|
| CAN Bus | `/dev/ttyACM*`, CAN messages | Camera, filesystem |
| Camera | `/dev/video*`, image buffers | CAN bus, network |
| Vision | Camera frames, YOLO models | Actuators, CAN bus |
| Robotics | Actuator commands | Camera, CAN bus |
| Collector | Metrics, logs | Hardware directly |

**Design principle:** Agents report upward, never sideways. Cross-domain actions require Core mediation.

## Failure Modes

### Graceful Degradation

| Failure | System Response |
|---------|-----------------|
| NIS Protocol offline | Core continues with local commands |
| Camera I/O error | Test pattern displayed, no crash |
| CAN bus disconnected | Agent goes idle, reconnects on availability |
| Redis unavailable | In-memory fallback for session state |
| Kafka unavailable | Local queue with retry |

### Emergency Stop

Hardware-critical systems implement emergency stop:

```bash
# Immediate halt of all actuators
POST /v4/robotics/emergency_stop

# CAN bus emergency broadcast
POST /v4/can/emergency_stop
```

Emergency stop:
- Executes immediately (no confirmation)
- Logged with high priority
- Triggers system-wide alert
- Requires manual restart of affected agents

## Audit Logging

All commands are logged with:

```json
{
  "timestamp": "2025-12-13T18:00:00Z",
  "command": "restart docker",
  "source": "api",
  "user": "operator",
  "safety_level": "privileged",
  "result": "success",
  "duration_ms": 1250
}
```

Logs are:
- Stored locally in `/var/log/neurolinux/`
- Rotated daily, retained 30 days
- Optionally forwarded to external SIEM

## Security Recommendations

### For Operators

1. **Change default credentials** immediately after first boot
2. **Enable HTTPS** for production deployments
3. **Restrict network access** to trusted IPs
4. **Monitor audit logs** for unusual activity
5. **Keep system updated** via OTA

### For Developers

1. **Never hardcode credentials** in agents
2. **Validate all inputs** before execution
3. **Use safety levels** appropriately
4. **Log all actions** with context
5. **Test failure modes** explicitly

## Compliance Notes

NeuroLinux is designed with future certification in mind:

| Standard | Relevance | Status |
|----------|-----------|--------|
| ISO 26262 | Automotive functional safety | Architecture aligned |
| IEC 61508 | Industrial functional safety | Under review |
| DO-178C | Aerospace software | Future consideration |
| GDPR | Data privacy | Local-first design |

---

**Questions?** Open an issue or contact security@organica-ai.com
