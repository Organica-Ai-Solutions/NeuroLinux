# NeuroLinux Droid/Robot Deployment

Deploy NIS Protocol AI agents on robots and droids.

## Supported Platforms

| Robot Type | Interface | Status |
|------------|-----------|--------|
| **Wheeled Robots** | GPIO/PWM | Ready |
| **Robotic Arms** | I2C/Serial | Ready |
| **Humanoid** | CAN Bus | Planned |
| **Quadruped** | Serial | Planned |

## Hardware Options

### Budget Build (~$150)
- Raspberry Pi 5 (4GB)
- L298N Motor Driver
- 2x DC Motors + Wheels
- Ultrasonic Sensor (HC-SR04)
- Pi Camera 2
- 2S LiPo Battery

### Standard Build (~$400)
- Raspberry Pi 5 (8GB)
- PCA9685 Servo Controller
- 6x MG996R Servos (arm)
- 2x DC Motors (base)
- LIDAR (RPLidar A1)
- Pi Camera 3
- 3S LiPo + BEC

### Advanced Build (~$1000+)
- Jetson Orin Nano
- ODrive Motor Controller
- Brushless Motors
- Intel RealSense D435
- 6-DOF Arm Kit
- 4S LiPo + Power Distribution

## Quick Start

```bash
# 1. Flash NeuroLinux
./build-neurolinux.sh --machine raspberrypi5 --profile robot

# 2. Deploy robot agents
neuroctl deploy robot-stack

# 3. Calibrate motors
neuroctl calibrate motors

# 4. Start robot
neuroctl robot start
```

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    NeuroLinux                            │
│                  (Raspberry Pi 5)                        │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐     │
│  │   Motor     │  │   Vision    │  │   Planning  │     │
│  │   Agent     │  │   Agent     │  │   Agent     │     │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘     │
│         │                │                │             │
│  ┌──────▼────────────────▼────────────────▼──────┐     │
│  │              NIS Protocol v4.0                │     │
│  └──────────────────────┬────────────────────────┘     │
│                         │                               │
│  ┌──────────────────────▼────────────────────────┐     │
│  │              NeuroKernel                       │     │
│  │         (Real-time Scheduler)                 │     │
│  └──────────────────────┬────────────────────────┘     │
└─────────────────────────┼───────────────────────────────┘
                          │
        ┌─────────────────┼─────────────────┐
        │                 │                 │
   ┌────▼────┐       ┌────▼────┐       ┌────▼────┐
   │  Motor  │       │ Sensors │       │ Camera  │
   │ Driver  │       │  IMU    │       │  LIDAR  │
   └─────────┘       └─────────┘       └─────────┘
```

## Included Agents

1. **motor_agent.py** - Motor control, kinematics
2. **sensor_agent.py** - Sensor fusion, state estimation
3. **navigation_agent.py** - Path planning, SLAM
4. **manipulation_agent.py** - Arm control, grasping
5. **behavior_agent.py** - High-level behaviors

## Wiring Guide

### Motor Control (L298N)

| Pi 5 GPIO | L298N | Function |
|-----------|-------|----------|
| GPIO 17 | IN1 | Motor A Direction |
| GPIO 27 | IN2 | Motor A Direction |
| GPIO 22 | IN3 | Motor B Direction |
| GPIO 23 | IN4 | Motor B Direction |
| GPIO 12 | ENA | Motor A Speed (PWM) |
| GPIO 13 | ENB | Motor B Speed (PWM) |
| GND | GND | Ground |

### Servo Control (PCA9685)

| Pi 5 | PCA9685 | Function |
|------|---------|----------|
| SDA (GPIO 2) | SDA | I2C Data |
| SCL (GPIO 3) | SCL | I2C Clock |
| 3.3V | VCC | Logic Power |
| GND | GND | Ground |
| - | V+ | Servo Power (5-6V) |

### Sensors

| Sensor | Interface | Pi 5 Pins |
|--------|-----------|-----------|
| HC-SR04 | GPIO | TRIG: GPIO 24, ECHO: GPIO 25 |
| MPU6050 | I2C | SDA, SCL |
| RPLidar | UART | TX: GPIO 14, RX: GPIO 15 |

## Configuration

Edit `/etc/neurolinux/robot.yaml`:

```yaml
robot:
  type: differential_drive  # or: mecanum, ackermann, arm
  
motors:
  driver: l298n  # or: pca9685, odrive
  left:
    pins: [17, 27]
    pwm: 12
    max_rpm: 200
  right:
    pins: [22, 23]
    pwm: 13
    max_rpm: 200
    
sensors:
  imu:
    type: mpu6050
    address: 0x68
  ultrasonic:
    trigger: 24
    echo: 25
  lidar:
    port: /dev/ttyUSB0
    baud: 115200
    
camera:
  device: /dev/video0
  resolution: 640x480
  fps: 30
  
navigation:
  max_speed: 0.5  # m/s
  max_angular: 1.0  # rad/s
  obstacle_distance: 0.3  # meters
```

## Example: Autonomous Navigation

```python
from neurolinux.robot import RobotAgent

async def navigate_to_goal():
    robot = RobotAgent()
    await robot.start()
    
    # Set goal
    goal = (2.0, 3.0)  # x, y in meters
    
    # Navigate with obstacle avoidance
    await robot.navigate_to(goal)
    
    # Perform action at goal
    await robot.speak("I have arrived!")
    
    await robot.stop()
```

## Example: Pick and Place

```python
from neurolinux.robot import ArmAgent

async def pick_and_place():
    arm = ArmAgent()
    await arm.start()
    
    # Move to object
    await arm.move_to(x=0.3, y=0.0, z=0.1)
    
    # Grasp
    await arm.gripper_close()
    
    # Lift
    await arm.move_to(x=0.3, y=0.0, z=0.3)
    
    # Move to destination
    await arm.move_to(x=0.0, y=0.3, z=0.3)
    
    # Place
    await arm.move_to(x=0.0, y=0.3, z=0.1)
    await arm.gripper_open()
    
    # Return home
    await arm.home()
```

## Safety Features

- **Emergency Stop** - GPIO button or software command
- **Collision Detection** - Ultrasonic/LIDAR based
- **Current Limiting** - Prevent motor damage
- **Watchdog Timer** - Auto-stop if agent crashes
- **Geofencing** - Stay within defined area

## Troubleshooting

| Issue | Cause | Solution |
|-------|-------|----------|
| Motors not moving | PWM not enabled | `sudo pigpiod` |
| I2C not detected | Wrong address | `i2cdetect -y 1` |
| Camera black | Wrong device | Check `/dev/video*` |
| Robot drifts | Motor calibration | Run `neuroctl calibrate` |
| Jerky movement | PID tuning | Adjust gains in config |
