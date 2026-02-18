---
name: camera-cosmos
description: >
  Capture frames from the Raspberry Pi Camera 3 (IMX708) and send them to the
  NVIDIA Cosmos visual AI for scene understanding and robot action planning.
  Use when the user asks what the camera sees, wants a snapshot, or needs
  Cosmos to plan robot actions based on visual input.
metadata:
  {
    "neurolinux": {
      "emoji": "👁️",
      "category": "vision",
      "requires": {
        "devices": ["video0", "video20"],
        "python": ["cv2"],
        "services": ["neurolinux-camera"]
      },
      "os": ["linux"],
      "port": 8009
    }
  }
---

# Camera + Cosmos Vision Skill

Streams the Pi Camera 3 (IMX708) and sends frames to the NVIDIA Cosmos
visual reasoning stack running on the NIS Protocol server.

## Hardware

- **Camera**: Raspberry Pi Camera Module 3 (IMX708), 12MP
- **Resolution**: 1280×720 default, up to 4608×2592
- **Interface**: CSI-2 ribbon cable, `/dev/video0` or `/dev/video20`
- **Stream port**: 8009 (MJPEG + WebSocket)

## Commands via `/agent/chat`

| Intent | Message | What happens |
|---|---|---|
| Snapshot only | `snapshot` or `photo` | Captures JPEG, returns base64 |
| Cosmos analysis | `what do you see` | Snapshot + Cosmos reasoning |
| Robot plan | `what should the arm do` | Snapshot + Cosmos + xArm recommendations |
| Continuous stream | Open `/camera/stream` in browser | MJPEG live feed |

## Direct API

```
POST /camera/cosmos
{ "query": "What objects do you see? What should the robot arm do?" }

→ Returns:
{
  "cosmos_reasoning": "...",
  "action_recommendations": ["move arm to object", ...],
  "confidence": 0.87,
  "image_captured": true
}
```

## Cosmos Pipeline

```
Pi Camera (IMX708)
    ↓ OpenCV capture
JPEG base64 encode
    ↓ HTTP POST
NIS Protocol /cookoff/robot-plan
    ↓ Cosmos Reason 2 / World Foundation Model
Scene description + action recommendations
    ↓
xArm Control Skill (if action needed)
```

## Camera Settings

Edit `/opt/neurolinux/.env`:
```
CAMERA_WIDTH=1280
CAMERA_HEIGHT=720
CAMERA_FPS=30
```
