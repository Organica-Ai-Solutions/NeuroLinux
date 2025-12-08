# Vision Agent Documentation

Object detection using YOLO with lazy model loading.

## Overview

The Vision Agent provides real-time object detection capabilities using Ultralytics YOLO models. It's optimized for edge deployment with lazy loading and CPU-only inference.

**File:** `src/agents/vision_agent.py`  
**Port:** 8001  
**Docker Image:** `neurolinux/vision:latest`

## Features

- YOLO v8 object detection
- Lazy model loading (loads on first request)
- Batch detection support
- Configurable model path
- CPU-optimized for edge devices

## API Endpoints

### Health Check

```http
GET /health
```

**Response:**

```json
{
  "status": "healthy",
  "agent": "vision",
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
  "agent": "vision",
  "version": "0.5.0",
  "model_path": "/app/models/vision/yolov8n.pt",
  "model_loaded": true,
  "gpu_available": false
}
```

### Detect Objects

```http
POST /detect
Content-Type: multipart/form-data
```

**Request:**

- `file`: Image file (JPEG, PNG)

**Response:**

```json
{
  "detections": [
    {
      "class_name": "person",
      "confidence": 0.92,
      "bbox": [100, 150, 300, 450]
    },
    {
      "class_name": "car",
      "confidence": 0.87,
      "bbox": [400, 200, 600, 350]
    }
  ],
  "inference_time_ms": 45.2,
  "model": "yolov8n.pt"
}
```

### Batch Detection

```http
POST /detect/batch
Content-Type: multipart/form-data
```

**Request:**

- `files`: Multiple image files

**Response:**

```json
{
  "results": [
    {
      "filename": "image1.jpg",
      "detections": [...],
      "inference_time_ms": 42.1
    },
    {
      "filename": "image2.jpg",
      "detections": [...],
      "inference_time_ms": 38.5
    }
  ]
}
```

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `YOLO_MODEL_PATH` | `yolov8n.pt` | Path to YOLO model file |
| `PRELOAD_MODEL` | `false` | Load model at startup |
| `PORT` | `8001` | Server port |

### Model Options

| Model | Size | Speed | Accuracy |
|-------|------|-------|----------|
| `yolov8n.pt` | 6MB | Fastest | Good |
| `yolov8s.pt` | 22MB | Fast | Better |
| `yolov8m.pt` | 52MB | Medium | Best |

## Usage Examples

### Python

```python
import httpx

async def detect_objects(image_path: str):
    async with httpx.AsyncClient() as client:
        with open(image_path, "rb") as f:
            response = await client.post(
                "http://localhost:8001/detect",
                files={"file": f}
            )
        return response.json()

# Usage
result = await detect_objects("photo.jpg")
for det in result["detections"]:
    print(f"{det['class_name']}: {det['confidence']:.2f}")
```

### cURL

```bash
# Single image
curl -X POST http://localhost:8001/detect \
  -F "file=@photo.jpg"

# Check health
curl http://localhost:8001/health
```

### JavaScript

```javascript
const formData = new FormData();
formData.append('file', imageFile);

const response = await fetch('http://localhost:8001/detect', {
  method: 'POST',
  body: formData
});

const result = await response.json();
console.log(result.detections);
```

## Docker Deployment

### Build

```bash
./docker/build-modular.sh vision
```

### Run

```bash
docker run -d \
  --name neurolinux-vision \
  -p 8001:8001 \
  -v ./models/vision:/app/models/vision:ro \
  -e YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt \
  neurolinux/vision:latest
```

### Docker Compose

```yaml
services:
  vision:
    image: neurolinux/vision:latest
    ports:
      - "8001:8001"
    volumes:
      - ./models/vision:/app/models/vision:ro
    environment:
      - YOLO_MODEL_PATH=/app/models/vision/yolov8n.pt
    deploy:
      resources:
        limits:
          memory: 2G
```

## Performance

### Raspberry Pi 5 (2GB)

| Model | Inference Time | RAM Usage |
|-------|----------------|-----------|
| yolov8n | ~150ms | ~1.2GB |
| yolov8s | ~300ms | ~1.5GB |

### Jetson Orin Nano (GPU)

| Model | Inference Time | GPU Memory |
|-------|----------------|------------|
| yolov8n | ~15ms | ~500MB |
| yolov8s | ~25ms | ~800MB |
| yolov8m | ~40ms | ~1.2GB |

## Integration with ADAS

The Vision Agent feeds into the ADAS agent for driver assistance:

```python
# ADAS uses vision for:
# - Forward collision warning
# - Pedestrian detection
# - Lane departure warning

from adas_agent import ForwardCollisionWarning

fcw = ForwardCollisionWarning()
detections = await vision_agent.detect(frame)
alert = fcw.check(detections, speed)
```

## Troubleshooting

### Model Not Loading

```bash
# Check model exists
ls -la models/vision/

# Download model
./scripts/download-models.sh vision --small
```

### Out of Memory

```bash
# Use smaller model
export YOLO_MODEL_PATH=yolov8n.pt

# Or reduce image size before sending
```

### Slow Inference

```bash
# Check CPU usage
htop

# Ensure no other heavy processes
docker stats
```

## Related

- [ADAS Agent](adas-agent.md)
- [Camera Agent](camera-agent.md)
- [Modular Docker](../architecture/modular-docker.md)
