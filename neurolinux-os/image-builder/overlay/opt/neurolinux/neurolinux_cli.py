#!/usr/bin/env python3
"""
NeuroLinux CLI - Command-line interface for robot control
Inspired by PyFluff's CLI design

Usage:
    neurolinux status              # Get robot status
    neurolinux sensors             # Get all sensor data
    neurolinux imu                 # Get IMU data
    neurolinux gps                 # Get GPS location
    neurolinux motor 100 100       # Set motor speeds (left, right)
    neurolinux stop                # Stop all motors
    neurolinux arm shoulder 90     # Move arm joint
    neurolinux gripper open        # Control gripper
    neurolinux action wave         # Execute predefined action
    neurolinux speak "Hello!"      # Text to speech
    neurolinux chat "What time?"   # Chat with AI
    neurolinux estop               # Emergency stop
    neurolinux monitor             # Real-time sensor monitor
    neurolinux run <script>        # Run saved script
"""

import sys
import json
import time
import argparse
import requests

CORE_URL = "http://localhost:8080"
MCP_URL = "http://localhost:8090"
RUNNER_URL = "http://localhost:8002"
VOICE_URL = "http://localhost:8003"

def api_get(url, timeout=5):
    try:
        return requests.get(url, timeout=timeout).json()
    except Exception as e:
        return {"error": str(e)}

def api_post(url, params=None, json_data=None, timeout=5):
    try:
        return requests.post(url, params=params, json=json_data, timeout=timeout).json()
    except Exception as e:
        return {"error": str(e)}

def print_json(data):
    print(json.dumps(data, indent=2))

def cmd_status(args):
    """Get robot status"""
    data = api_get(f"{CORE_URL}/health")
    print_json(data)

def cmd_sensors(args):
    """Get all sensor data"""
    data = api_get(f"{CORE_URL}/v4/sensors/all")
    print_json(data)

def cmd_imu(args):
    """Get IMU sensor data"""
    data = api_get(f"{CORE_URL}/v4/sensors/imu")
    print_json(data)

def cmd_gps(args):
    """Get GPS location"""
    data = api_get(f"{CORE_URL}/v4/sensors/gps")
    print_json(data)

def cmd_battery(args):
    """Get battery status"""
    data = api_get(f"{CORE_URL}/v4/sensors/battery")
    print_json(data)

def cmd_motor(args):
    """Control motors"""
    left = args.left
    right = args.right
    data = api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": left, "right": right})
    print(f"Motors set: left={left}, right={right}")
    print_json(data)

def cmd_stop(args):
    """Stop all motors"""
    data = api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0})
    print("Motors stopped")
    print_json(data)

def cmd_arm(args):
    """Move arm joint"""
    data = api_post(f"{CORE_URL}/v4/robotics/arm", params={"joint": args.joint, "angle": args.angle})
    print(f"Arm {args.joint} -> {args.angle}°")
    print_json(data)

def cmd_gripper(args):
    """Control gripper"""
    data = api_post(f"{CORE_URL}/v4/robotics/gripper", params={"action": args.action})
    print(f"Gripper: {args.action}")
    print_json(data)

def cmd_action(args):
    """Execute predefined action"""
    data = api_post(f"{MCP_URL}/mcp/tools/call", json_data={"tool": "execute_action", "arguments": {"action": args.name}})
    print(f"Action: {args.name}")
    print_json(data)

def cmd_speak(args):
    """Text to speech"""
    text = " ".join(args.text)
    data = api_post(f"{VOICE_URL}/speak", json_data={"text": text})
    print(f"Speaking: {text}")
    print_json(data)

def cmd_chat(args):
    """Chat with AI"""
    message = " ".join(args.message)
    data = api_post(f"{CORE_URL}/v4/nis/chat", params={"message": message}, timeout=30)
    print(f"You: {message}")
    if "response" in data:
        print(f"AI: {data['response']}")
    else:
        print_json(data)

def cmd_estop(args):
    """Emergency stop"""
    reason = args.reason if args.reason else "CLI triggered"
    data = api_post(f"{CORE_URL}/v4/safety/emergency_stop", params={"reason": reason})
    print(f"🛑 EMERGENCY STOP: {reason}")
    print_json(data)

def cmd_reset(args):
    """Reset emergency stop"""
    data = api_post(f"{CORE_URL}/v4/safety/reset")
    print("Emergency stop reset")
    print_json(data)

def cmd_safety(args):
    """Get safety status"""
    data = api_get(f"{CORE_URL}/v4/safety/status")
    print_json(data)

def cmd_monitor(args):
    """Real-time sensor monitor"""
    print("Sensor Monitor (Ctrl+C to exit)")
    print("-" * 50)
    try:
        while True:
            imu = api_get(f"{CORE_URL}/v4/sensors/imu")
            gps = api_get(f"{CORE_URL}/v4/sensors/gps")
            
            if "accel" in imu:
                ax, ay, az = imu["accel"]["x"], imu["accel"]["y"], imu["accel"]["z"]
                gx, gy, gz = imu["gyro"]["x"], imu["gyro"]["y"], imu["gyro"]["z"]
                print(f"\rIMU: Accel({ax:6.2f},{ay:6.2f},{az:6.2f}) Gyro({gx:6.2f},{gy:6.2f},{gz:6.2f})", end="")
            
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nMonitor stopped")

def cmd_run(args):
    """Run saved script"""
    data = api_post(f"{RUNNER_URL}/scripts/{args.name}/run", timeout=30)
    print(f"Running script: {args.name}")
    print_json(data)

def cmd_exec(args):
    """Execute Python code"""
    code = " ".join(args.code)
    data = api_post(f"{RUNNER_URL}/execute", json_data={"code": code, "language": "python"})
    if data.get("success"):
        print(data.get("output", ""))
    else:
        print(f"Error: {data.get('error', 'Unknown')}")

def cmd_scripts(args):
    """List saved scripts"""
    data = api_get(f"{RUNNER_URL}/scripts")
    print_json(data)

def cmd_actions(args):
    """List predefined actions"""
    data = api_get(f"{MCP_URL}/actions")
    print("Available actions:")
    for action in data.get("actions", []):
        print(f"  - {action}")

def cmd_tools(args):
    """List MCP tools"""
    data = api_get(f"{MCP_URL}/mcp/tools")
    print("MCP Tools:")
    for tool in data.get("tools", []):
        print(f"  - {tool['name']}: {tool['description']}")

def cmd_detect(args):
    """Detect objects (vision)"""
    data = api_post("http://localhost:8004/detect", timeout=10)
    print_json(data)

def cmd_forward(args):
    """Move forward"""
    speed = args.speed
    duration = args.duration
    api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": speed, "right": speed})
    print(f"Moving forward at speed {speed}")
    if duration > 0:
        time.sleep(duration)
        api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0})
        print("Stopped")

def cmd_backward(args):
    """Move backward"""
    speed = args.speed
    duration = args.duration
    api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": -speed, "right": -speed})
    print(f"Moving backward at speed {speed}")
    if duration > 0:
        time.sleep(duration)
        api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0})
        print("Stopped")

def cmd_left(args):
    """Turn left"""
    speed = args.speed
    duration = args.duration
    api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": -speed, "right": speed})
    print(f"Turning left")
    if duration > 0:
        time.sleep(duration)
        api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0})
        print("Stopped")

def cmd_right(args):
    """Turn right"""
    speed = args.speed
    duration = args.duration
    api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": speed, "right": -speed})
    print(f"Turning right")
    if duration > 0:
        time.sleep(duration)
        api_post(f"{CORE_URL}/v4/robotics/motor", params={"left": 0, "right": 0})
        print("Stopped")

def main():
    parser = argparse.ArgumentParser(description="NeuroLinux CLI - Robot Control")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # Status commands
    subparsers.add_parser("status", help="Get robot status").set_defaults(func=cmd_status)
    subparsers.add_parser("sensors", help="Get all sensors").set_defaults(func=cmd_sensors)
    subparsers.add_parser("imu", help="Get IMU data").set_defaults(func=cmd_imu)
    subparsers.add_parser("gps", help="Get GPS location").set_defaults(func=cmd_gps)
    subparsers.add_parser("battery", help="Get battery status").set_defaults(func=cmd_battery)
    subparsers.add_parser("safety", help="Get safety status").set_defaults(func=cmd_safety)
    
    # Motor commands
    motor_p = subparsers.add_parser("motor", help="Control motors")
    motor_p.add_argument("left", type=int, help="Left motor speed (-255 to 255)")
    motor_p.add_argument("right", type=int, help="Right motor speed (-255 to 255)")
    motor_p.set_defaults(func=cmd_motor)
    
    subparsers.add_parser("stop", help="Stop all motors").set_defaults(func=cmd_stop)
    
    fwd_p = subparsers.add_parser("forward", help="Move forward")
    fwd_p.add_argument("--speed", type=int, default=100, help="Speed (0-255)")
    fwd_p.add_argument("--duration", type=float, default=0, help="Duration in seconds")
    fwd_p.set_defaults(func=cmd_forward)
    
    bwd_p = subparsers.add_parser("backward", help="Move backward")
    bwd_p.add_argument("--speed", type=int, default=100, help="Speed (0-255)")
    bwd_p.add_argument("--duration", type=float, default=0, help="Duration in seconds")
    bwd_p.set_defaults(func=cmd_backward)
    
    left_p = subparsers.add_parser("left", help="Turn left")
    left_p.add_argument("--speed", type=int, default=100, help="Speed (0-255)")
    left_p.add_argument("--duration", type=float, default=0.5, help="Duration in seconds")
    left_p.set_defaults(func=cmd_left)
    
    right_p = subparsers.add_parser("right", help="Turn right")
    right_p.add_argument("--speed", type=int, default=100, help="Speed (0-255)")
    right_p.add_argument("--duration", type=float, default=0.5, help="Duration in seconds")
    right_p.set_defaults(func=cmd_right)
    
    # Arm commands
    arm_p = subparsers.add_parser("arm", help="Move arm joint")
    arm_p.add_argument("joint", choices=["base", "shoulder", "elbow", "wrist"], help="Joint name")
    arm_p.add_argument("angle", type=float, help="Angle (0-180)")
    arm_p.set_defaults(func=cmd_arm)
    
    grip_p = subparsers.add_parser("gripper", help="Control gripper")
    grip_p.add_argument("action", choices=["open", "close"], help="Action")
    grip_p.set_defaults(func=cmd_gripper)
    
    # Action commands
    action_p = subparsers.add_parser("action", help="Execute predefined action")
    action_p.add_argument("name", help="Action name (wave, nod, dance)")
    action_p.set_defaults(func=cmd_action)
    
    subparsers.add_parser("actions", help="List available actions").set_defaults(func=cmd_actions)
    
    # AI commands
    speak_p = subparsers.add_parser("speak", help="Text to speech")
    speak_p.add_argument("text", nargs="+", help="Text to speak")
    speak_p.set_defaults(func=cmd_speak)
    
    chat_p = subparsers.add_parser("chat", help="Chat with AI")
    chat_p.add_argument("message", nargs="+", help="Message")
    chat_p.set_defaults(func=cmd_chat)
    
    subparsers.add_parser("detect", help="Detect objects").set_defaults(func=cmd_detect)
    
    # Safety commands
    estop_p = subparsers.add_parser("estop", help="Emergency stop")
    estop_p.add_argument("--reason", help="Reason for stop")
    estop_p.set_defaults(func=cmd_estop)
    
    subparsers.add_parser("reset", help="Reset emergency stop").set_defaults(func=cmd_reset)
    
    # Script commands
    run_p = subparsers.add_parser("run", help="Run saved script")
    run_p.add_argument("name", help="Script name")
    run_p.set_defaults(func=cmd_run)
    
    exec_p = subparsers.add_parser("exec", help="Execute Python code")
    exec_p.add_argument("code", nargs="+", help="Python code")
    exec_p.set_defaults(func=cmd_exec)
    
    subparsers.add_parser("scripts", help="List saved scripts").set_defaults(func=cmd_scripts)
    
    # Utility commands
    subparsers.add_parser("monitor", help="Real-time sensor monitor").set_defaults(func=cmd_monitor)
    subparsers.add_parser("tools", help="List MCP tools").set_defaults(func=cmd_tools)
    
    args = parser.parse_args()
    
    if args.command is None:
        parser.print_help()
        sys.exit(1)
    
    args.func(args)

if __name__ == "__main__":
    main()
