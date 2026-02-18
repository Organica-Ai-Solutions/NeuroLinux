---
name: xarm-control
description: >
  Control the Hiwonder xArm 1S/1.6 robotic arm via USB serial. Use when the
  user wants to move servos, control the gripper, run arm sequences, wave, pick
  objects, or execute any physical robot arm action.
metadata:
  {
    "neurolinux": {
      "emoji": "🦾",
      "category": "hardware",
      "requires": {
        "devices": ["ttyUSB", "ttyACM", "ttyXARM"],
        "python": ["hiwonder_xarm"]
      },
      "os": ["linux"],
      "port": null,
      "hot_reload": true
    }
  }
---

# xArm Control Skill

Controls the Hiwonder xArm 1S/1.6 (6 DOF serial robotic arm) connected via USB.

## Hardware

- **Port auto-detection**: scans `/dev/ttyUSB*`, `/dev/ttyACM*`, `/dev/ttyXARM`
- **Protocol**: Serial at 115200 baud
- **Servos**: IDs 1–6 (Base Rotate, Shoulder, Elbow, Wrist Pitch, Wrist Roll, Gripper)
- **Angle range**: 0°–180° per servo
- **Speed**: 100ms (fast) to 1000ms (slow); default 500ms

## Commands via `/agent/chat`

| Intent | Message | Action |
|---|---|---|
| Home all servos | `xarm home` | All servos → 0° |
| Wave | `wave` | Servo 2 wave sequence |
| Open gripper | `open gripper` | Servo 6 → 90° |
| Close gripper | `close gripper` | Servo 6 → 0° |
| Lift arm | `lift` | Servo 3 → 90° |
| Lower arm | `lower` | Servo 3 → 0° |

## Direct API

```
POST /xarm/move
{ "servo_id": 1-6|"all", "angle": 0-180, "speed": 100-1000 }

POST /xarm/sequence
{ "steps": [{"servo": 2, "angle": 90, "speed": 500, "delay": 0.4}] }

POST /xarm/gripper
{ "action": "open"|"close" }
```

## Safety

- Always return to home before disconnecting power
- Do not exceed 180° on any servo
- Gripper: 0° = fully closed, 90° = fully open
- Speed below 200ms may stress servos — use 300ms+ for reliability
