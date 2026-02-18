# OpenClaw Integration with NeuroLinux & NIS Protocol

Analysis and integration plan for OpenClaw (personal AI assistant) with NeuroLinux and NIS Protocol.

## OpenClaw Overview

**OpenClaw** is a personal AI assistant you run on your own devices:
- **Multi-channel gateway**: WhatsApp, Telegram, Slack, Discord, Google Chat, Signal, iMessage, BlueBubbles, Microsoft Teams, Matrix, Zalo, WebChat
- **Gateway**: WebSocket control plane (ws://127.0.0.1:18789)
- **Pi agent runtime**: RPC mode with tool streaming
- **Skills platform**: SKILL.md format, bundled/managed/workspace skills
- **A2UI**: Agent-to-UI JSONL format for Canvas
- **Nodes**: macOS/iOS/Android for camera, screen record, Canvas

## Key Subsystems to Integrate

### 1. Skills Format (SKILL.md)

OpenClaw skills use:
```
skill-name/
├── SKILL.md (required)
│   ├── YAML frontmatter: name, description
│   └── Markdown body (instructions)
├── scripts/     (optional) - Executable code
├── references/  (optional) - Documentation
└── assets/      (optional) - Templates, images
```

**Frontmatter**:
```yaml
---
name: skill-name
description: When to use this skill (triggering)
metadata:
  openclaw: { emoji: "🎯", requires: { anyBins: ["codex"] } }
---
```

**Progressive disclosure**: Metadata (always in context) → SKILL.md body (when triggered) → Bundled resources (as needed)

### 2. A2UI Format

- **OpenClaw**: JSONL format, `canvas.a2ui.push`, `canvas.a2ui.pushJSONL`, `canvas.a2ui.reset`
- **NIS Protocol**: Already has `A2UIFormatter`, `format_text_as_a2ui`, GenUI A2A protocol
- **Alignment**: NIS Protocol A2UI should be compatible with OpenClaw's v0.8 format

### 3. Gateway Protocol

- WebSocket at `ws://127.0.0.1:18789`
- Methods: `sessions.*`, `node.invoke`, `canvas.a2ui.*`, etc.
- NIS Protocol can act as a **bridge** or **agent** that OpenClaw calls

## Integration Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    OpenClaw Gateway                          │
│              (ws://127.0.0.1:18789)                          │
└─────────────────────┬───────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
┌───────────┐  ┌─────────────┐  ┌─────────────────┐
│ WhatsApp  │  │   WebChat   │  │ NIS Protocol    │
│ Telegram  │  │   Canvas    │  │ Bridge (new)    │
│ etc.      │  │   A2UI      │  │                 │
└───────────┘  └─────────────┘  └────────┬────────┘
                                        │
                                        ▼
                              ┌─────────────────┐
                              │ NIS Protocol    │
                              │ (port 8000)     │
                              │ - Cosmos        │
                              │ - Chat          │
                              │ - Robotics      │
                              └────────┬────────┘
                                        │
                                        ▼
                              ┌─────────────────┐
                              │ NeuroLinux      │
                              │ (port 8080)     │
                              │ - xArm          │
                              │ - Camera        │
                              │ - Cosmos Agent  │
                              └─────────────────┘
```

## Implementation Plan

### Phase 1: Skill Format Support (NIS Protocol) ✅ DONE

1. **Skill loader** (`src/skills/openclaw_skill_loader.py`):
   - Parse SKILL.md frontmatter (name, description)
   - Load scripts/, references/, assets/ paths
   - Expose skill metadata for agent routing

2. **Skill registry**:
   - `GET /v4/skills` — list available skills
   - `GET /v4/skills/{name}` — get skill content
   - `GET /v4/skills/prompt/snapshot` — build agent prompt from metadata
   - Skills directory: `NIS_Protocol/skills/`, `~/.openclaw/workspace/skills`, or `NIS_SKILLS_DIR`

### Phase 2: OpenClaw Bridge (NIS Protocol) ✅ DONE

1. **Bridge endpoint**:
   - `POST /openclaw/invoke` — receive tool invocations from OpenClaw
   - `GET /openclaw/tools` — list NIS Protocol tools for OpenClaw config
   - Map OpenClaw tools → NIS Protocol (chat, cosmos, robotics, skills)

2. **Supported tools**: `nis_chat`, `nis_cosmos_plan`, `nis_skills`

### Phase 3: NeuroLinux Integration

1. **OpenClaw service** (optional):
   - Run OpenClaw gateway on Pi
   - Or: bridge from remote OpenClaw to local NeuroLinux

2. **Skill sync**:
   - NeuroLinux-specific skills (xArm, Cosmos Cookoff) in OpenClaw format
   - Sync to `~/.openclaw/workspace/skills/neurolinux`

### Phase 4: A2UI Alignment

1. **Format compatibility**:
   - Ensure NIS Protocol A2UI output matches OpenClaw v0.8
   - Add JSONL push if needed

## File Mapping

| OpenClaw | NIS Protocol / NeuroLinux |
|----------|---------------------------|
| `~/.openclaw/workspace/skills/` | `./skills/` or overlay |
| `SKILL.md` | Same format |
| `canvas.a2ui.push` | `format_text_as_a2ui` |
| Gateway WS | NIS Protocol bridge |

## Skills to Create (NeuroLinux)

1. **neurolinux-cosmos** — Cosmos Cookoff, natural language → xArm
2. **neurolinux-xarm** — Hiwonder xArm 1.6 control
3. **neurolinux-devices** — Device discovery, status

## References

- [OpenClaw Docs](https://docs.openclaw.ai)
- [OpenClaw Skills](https://docs.openclaw.ai/tools/skills)
- [OpenClaw Canvas A2UI](https://docs.openclaw.ai/platforms/mac/canvas#canvas-a2ui)
- [OpenClaw Gateway](https://docs.openclaw.ai/gateway)
