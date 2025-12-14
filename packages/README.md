# NeuroStore Packages

This directory contains the package registry and community packages for NeuroStore.

## Registry Structure

```
packages/
├── registry.json          # Main package registry (synced by NeuroStore)
├── agents/                # Agent packages
│   ├── vision-advanced/
│   └── home-assistant/
├── extensions/            # Extension packages
│   └── mqtt-bridge/
└── README.md
```

## Package Types

| Type | Description | Storage |
|------|-------------|---------|
| `model` | LLMs, vision, voice models | HuggingFace |
| `agent` | NIS Protocol cognitive agents | GitHub |
| `tool` | Runtime dependencies | PyPI |
| `extension` | Custom functionality | GitHub |

## Registry Format

Each package in `registry.json` has:

```json
{
  "id": "unique-package-id",
  "name": "Human Readable Name",
  "type": "agent|model|tool|extension",
  "version": "1.0.0",
  "description": "What this package does",
  "size_mb": 10,
  "download_url": "github:org/repo/path or huggingface:model or pip:package",
  "registry": "github|huggingface|pypi|url",
  "dependencies": ["other-package-id"],
  "tags": ["tag1", "tag2"],
  "min_ram_gb": 1.0,
  "recommended_for": ["pi5", "jetson"],
  "license": "MIT",
  "author": "Author Name",
  "repo": "org/repo",
  "files": ["file1.py", "file2.py"]
}
```

## Download URL Formats

| Registry | Format | Example |
|----------|--------|---------|
| GitHub | `github:org/repo/path` | `github:Organica-Ai-Solutions/NeuroLinux/packages/agents/vision` |
| HuggingFace | `huggingface:model-id` | `huggingface:TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF` |
| PyPI | `pip:package-name` | `pip:ultralytics` |
| Direct URL | `https://...` | `https://example.com/file.zip` |

## Contributing a Package

1. Fork the NeuroLinux repository
2. Add your package to `packages/registry.json`
3. If it's a GitHub-hosted package, add files to `packages/<type>/<package-name>/`
4. Submit a pull request

### Package Guidelines

- **Models**: Use HuggingFace for hosting (free, CDN, versioning)
- **Agents**: Include all Python files and a `requirements.txt`
- **Tools**: Prefer PyPI packages when available
- **Extensions**: Keep dependencies minimal

## Syncing Registry

NeuroStore automatically syncs with this registry:

```bash
# Manual sync
neuroctl store sync

# Or via API
curl -X POST http://localhost:8006/registry/sync
```

## Adding Custom Packages Locally

You can add packages without contributing to the main registry:

```bash
curl -X POST http://localhost:8006/registry/add \
  -H "Content-Type: application/json" \
  -d '{
    "id": "my-custom-agent",
    "name": "My Custom Agent",
    "type": "agent",
    "version": "1.0.0",
    "description": "My custom agent",
    "size_mb": 1,
    "download_url": "https://my-server.com/agent.py",
    "tags": ["custom"]
  }'
```

## License

All packages in this registry are subject to their individual licenses.
The registry itself is MIT licensed.
