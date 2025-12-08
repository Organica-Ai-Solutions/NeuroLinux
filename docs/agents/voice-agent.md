# Voice Agent Documentation

Speech-to-text using faster-whisper with lazy model loading.

## Overview

The Voice Agent provides speech recognition capabilities using OpenAI's Whisper model via the faster-whisper implementation (CTranslate2). Optimized for edge deployment with INT8 quantization.

**File:** `src/agents/voice_agent.py`  
**Port:** 8002  
**Docker Image:** `neurolinux/voice:latest`

## Features

- Whisper speech-to-text
- Multiple model sizes (tiny to large)
- Language detection
- Word-level timestamps
- VAD filtering for better accuracy
- INT8 quantization for edge devices

## API Endpoints

### Health Check

```http
GET /health
```

**Response:**

```json
{
  "status": "healthy",
  "agent": "voice",
  "model_loaded": true
}
```

### Status

```http
GET /status
```

**Response:**

```json
{
  "agent": "voice",
  "version": "0.5.0",
  "model_size": "base",
  "model_loaded": true,
  "compute_type": "int8"
}
```

### Transcribe Audio

```http
POST /transcribe
Content-Type: multipart/form-data
```

**Request:**

- `file`: Audio file (WAV, MP3, M4A, FLAC, OGG)
- `language` (optional): Language code (e.g., "en", "es")

**Response:**

```json
{
  "text": "Hello, this is a test of the speech recognition system.",
  "segments": [
    {
      "start": 0.0,
      "end": 2.5,
      "text": "Hello, this is a test"
    },
    {
      "start": 2.5,
      "end": 4.8,
      "text": "of the speech recognition system."
    }
  ],
  "language": "en",
  "inference_time_ms": 1250.5
}
```

### Detect Language

```http
POST /detect-language
Content-Type: multipart/form-data
```

**Request:**

- `file`: Audio file

**Response:**

```json
{
  "language": "en",
  "language_probability": 0.98,
  "inference_time_ms": 450.2
}
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `WHISPER_MODEL_SIZE` | `base` | Model size (tiny/base/small/medium/large) |
| `WHISPER_MODEL_PATH` | - | Custom model path |
| `PORT` | `8002` | Server port |

### Model Options

| Model | Size | Speed | Accuracy | RAM |
|-------|------|-------|----------|-----|
| `tiny` | 75MB | Fastest | Basic | ~400MB |
| `base` | 150MB | Fast | Good | ~600MB |
| `small` | 500MB | Medium | Better | ~1GB |
| `medium` | 1.5GB | Slow | Great | ~2.5GB |
| `large` | 3GB | Slowest | Best | ~5GB |

## Usage Examples

### Python

```python
import httpx

async def transcribe_audio(audio_path: str, language: str = None):
    async with httpx.AsyncClient(timeout=60.0) as client:
        with open(audio_path, "rb") as f:
            params = {"language": language} if language else {}
            response = await client.post(
                "http://localhost:8002/transcribe",
                files={"file": f},
                params=params
            )
        return response.json()

# Usage
result = await transcribe_audio("recording.wav")
print(result["text"])

# With specific language
result = await transcribe_audio("spanish.mp3", language="es")
```

### cURL

```bash
# Transcribe audio
curl -X POST http://localhost:8002/transcribe \
  -F "file=@recording.wav"

# With language hint
curl -X POST "http://localhost:8002/transcribe?language=en" \
  -F "file=@recording.wav"

# Detect language
curl -X POST http://localhost:8002/detect-language \
  -F "file=@recording.wav"
```

### JavaScript

```javascript
const formData = new FormData();
formData.append('file', audioFile);

const response = await fetch('http://localhost:8002/transcribe', {
  method: 'POST',
  body: formData
});

const result = await response.json();
console.log(result.text);
```

## Docker Deployment

### Build

```bash
./docker/build-modular.sh voice
```

### Download Models

```bash
# Tiny model (fastest, ~75MB)
./scripts/download-models.sh voice --small

# Base model (balanced, ~150MB)
./scripts/download-models.sh voice --medium
```

### Run

```bash
docker run -d \
  --name neurolinux-voice \
  -p 8002:8002 \
  -v ./models/whisper:/app/models/whisper:ro \
  -e WHISPER_MODEL_SIZE=base \
  neurolinux/voice:latest
```

### Docker Compose

```yaml
services:
  voice:
    image: neurolinux/voice:latest
    ports:
      - "8002:8002"
    volumes:
      - ./models/whisper:/app/models/whisper:ro
    environment:
      - WHISPER_MODEL_SIZE=base
    deploy:
      resources:
        limits:
          memory: 4G
```

## Performance

### Raspberry Pi 5 (2GB)

| Model | Real-time Factor | RAM Usage |
|-------|------------------|-----------|
| tiny | 0.3x | ~400MB |
| base | 0.5x | ~600MB |
| small | 1.2x | ~1GB |

*Real-time factor: 0.5x means 10s audio takes 5s to process*

### Jetson Orin Nano (GPU)

| Model | Real-time Factor | GPU Memory |
|-------|------------------|------------|
| tiny | 0.05x | ~200MB |
| base | 0.08x | ~400MB |
| small | 0.15x | ~700MB |
| medium | 0.3x | ~1.5GB |

## Integration with Voice Control

The Voice Agent integrates with the automotive voice control system:

```python
# Voice command flow
audio = record_audio()
result = await voice_agent.transcribe(audio)
command = parse_command(result["text"])
execute_command(command)
```

### Supported Commands (NIS Car)

- "Hey NIS, navigate to [destination]"
- "Hey NIS, play music"
- "Hey NIS, set temperature to [value]"
- "Hey NIS, start recording"

## Troubleshooting

### Model Not Loading

```bash
# Check model exists
ls -la models/whisper/

# Download model
./scripts/download-models.sh voice --small
```

### Poor Accuracy

```bash
# Use larger model
export WHISPER_MODEL_SIZE=small

# Or specify language
curl -X POST "http://localhost:8002/transcribe?language=en" \
  -F "file=@audio.wav"
```

### Slow Transcription

```bash
# Use smaller model
export WHISPER_MODEL_SIZE=tiny

# Check CPU usage
htop
```

### Audio Format Issues

```bash
# Convert to WAV
ffmpeg -i input.mp3 -ar 16000 -ac 1 output.wav
```

## Related

- [Voice Control Agent](voice-control-agent.md)
- [Reasoning Agent](reasoning-agent.md)
- [Modular Docker](../architecture/modular-docker.md)
