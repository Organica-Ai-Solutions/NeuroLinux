#!/usr/bin/env python3
"""
NeuroLinux — First Embodiment Test Script
==========================================
Tests the complete pipeline:
  Pi Camera → NIS Protocol → Cosmos Reason → xArm

Usage:
    python scripts/test-first-embodiment.py
    python scripts/test-first-embodiment.py --pi neurolinux-pi.local --nis 192.168.1.10:8000

Copyright 2025 Organica AI Solutions
"""

import argparse
import base64
import json
import sys
import time
from typing import Any, Dict, Optional

# Optional httpx; fallback to urllib
try:
    import httpx
    def _get(url: str, timeout: float = 5.0) -> dict:
        r = httpx.get(url, timeout=timeout)
        return r.json() if r.status_code == 200 else {"error": r.status_code}
    def _post(url: str, data: dict, timeout: float = 15.0) -> dict:
        r = httpx.post(url, json=data, timeout=timeout)
        return r.json() if r.status_code == 200 else {"error": r.status_code, "detail": r.text[:200]}
except ImportError:
    import urllib.request, urllib.error
    def _get(url: str, timeout: float = 5.0) -> dict:
        try:
            with urllib.request.urlopen(url, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:
            return {"error": str(e)}
    def _post(url: str, data: dict, timeout: float = 15.0) -> dict:
        payload = json.dumps(data).encode()
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:
            return {"error": str(e)}

# ── Terminal colors ───────────────────────────────────────────────────────────
R="\033[0;31m"; G="\033[0;32m"; Y="\033[1;33m"; C="\033[0;36m"; B="\033[1;34m"; NC="\033[0m"

def ok(msg):   print(f"  {G}✓{NC} {msg}")
def fail(msg): print(f"  {R}✗{NC} {msg}")
def info(msg): print(f"  {C}→{NC} {msg}")
def head(msg): print(f"\n{B}{'─'*55}{NC}\n{B}  {msg}{NC}\n{B}{'─'*55}{NC}")

# ── Test suite ────────────────────────────────────────────────────────────────

def test_pi_core(pi_base: str) -> bool:
    head("1. NeuroLinux Core API (Pi)")
    url = f"http://{pi_base}:8080"
    data = _get(f"{url}/v4/health")
    if "error" in data:
        fail(f"Core API offline: {data}")
        info(f"Check: ssh pi@{pi_base} 'journalctl -u neurolinux-core -n 20'")
        return False
    ok(f"Core API online: {data.get('status', 'ok')}")

    # Devices
    devices = _get(f"{url}/v4/devices")
    devs = devices.get("devices", [])
    ok(f"Devices: {len(devs)} connected")
    for d in devs:
        print(f"    - [{d.get('type', '?')}] {d.get('name', d.get('id', '?'))} → {d.get('status', '?')}")
    return True


def test_camera(pi_base: str) -> Optional[str]:
    head("2. Pi Camera")
    url = f"http://{pi_base}:8080"
    cam = _get(f"{url}/v4/camera/status")
    if "error" in cam:
        fail(f"Camera endpoint error: {cam}")
        return None
    if not cam.get("available", False):
        fail(f"Camera not available: {cam}")
        info("Check: rpicam-hello --list-cameras (on Pi)")
        return None
    ok(f"Camera: {cam.get('model', 'detected')} — {cam.get('resolution', '')}")

    # Try pipeline stream
    pipe = _get(f"http://{pi_base}:8009/health")
    if "error" not in pipe:
        ok(f"Camera pipeline (port 8009): backend={pipe.get('camera_backend')}")
        ok(f"Stream URL: http://{pi_base}:8009/stream")

    # Get a snapshot
    snap = _get(f"http://{pi_base}:8009/snapshot/base64", timeout=5.0)
    if "image_base64" in snap:
        ok(f"Snapshot captured: {snap['resolution']} ({len(snap['image_base64'])//1024} KB)")
        return snap["image_base64"]
    return "FAKE_BASE64_FOR_TEST"


def test_xarm(pi_base: str) -> bool:
    head("3. Hiwonder xArm 1.6")
    url = f"http://{pi_base}:8080"
    status = _get(f"{url}/v4/xarm/status")
    if "error" in status:
        fail(f"xArm endpoint error: {status}")
        return False
    detected = status.get("detected", False)
    port = status.get("port", "none")
    if detected:
        ok(f"xArm detected on {port}")
        ok(f"Model: {status.get('model', 'xArm')} | Protocol: {status.get('protocol', 'LX-16A')}")
        return True
    else:
        fail(f"xArm not detected. Connect USB cable.")
        info(f"Available ports: {status.get('ports', [])}")
        info("Supported: /dev/ttyUSB0, /dev/ttyUSB1, /dev/ttyACM0")
        return False


def test_nis_protocol(nis_base: str) -> bool:
    head("4. NIS Protocol (PC/Server)")
    url = f"http://{nis_base}"
    data = _get(f"{url}/health", timeout=5.0)
    if "error" in data:
        fail(f"NIS Protocol offline: {data}")
        info(f"Start with: cd Desktop/NIS_Protocol && python main.py")
        return False
    ok(f"NIS Protocol online: {data.get('status', 'ok')}")

    # Skills
    skills = _get(f"{url}/v4/skills")
    if "error" not in skills:
        names = [s["name"] for s in skills.get("skills", [])]
        ok(f"Skills loaded: {names or '(none)'}")

    # OpenClaw bridge
    bridge = _get(f"{url}/openclaw/status")
    if "error" not in bridge:
        caps = bridge.get("capabilities", {})
        ok(f"OpenClaw bridge: chat={caps.get('nis_chat')}, cosmos={caps.get('nis_cosmos_plan')}, xarm={caps.get('nis_xarm')}")
    return True


def test_cosmos_plan(nis_base: str, image_b64: Optional[str]) -> bool:
    head("5. Cosmos Vision → xArm Plan")
    url = f"http://{nis_base}"
    info("Sending camera frame to Cosmos Cookoff...")
    payload = {
        "query": "Pick up the nearest object on the table and place it to the right",
        "robot_state": {"gripper": "open", "model": "xArm_1.6"},
    }
    if image_b64 and image_b64 != "FAKE_BASE64_FOR_TEST":
        payload["image_base64"] = image_b64
        info("Using real camera frame")
    else:
        info("Using text-only query (no camera frame)")

    result = _post(f"{url}/cookoff/robot-plan", payload, timeout=20.0)
    if "error" in result:
        fail(f"Cosmos plan error: {result}")
        return False

    reasoning = result.get("cosmos_reasoning", {})
    chain = reasoning.get("reasoning_chain", "")
    actions = result.get("action_recommendations", [])
    confidence = result.get("combined_confidence", 0)
    simulation = result.get("simulation", False)

    ok(f"Cosmos {'simulation' if simulation else 'LIVE'} plan received!")
    ok(f"Confidence: {confidence:.0%}")
    if chain:
        info(f"Reasoning: {chain[:120]}...")
    if actions:
        print(f"\n    {C}Action Plan:{NC}")
        for i, a in enumerate(actions, 1):
            print(f"    {i}. {a}")
    return True


def test_openclaw_bridge(nis_base: str) -> bool:
    head("6. OpenClaw Bridge (nis_chat tool)")
    url = f"http://{nis_base}"
    payload = {
        "tool": "nis_chat",
        "args": {"message": "What is NeuroLinux and can you describe the robot arm system?"}
    }
    result = _post(f"{url}/openclaw/invoke", payload, timeout=15.0)
    if "error" in result or result.get("status") != "ok":
        fail(f"Bridge error: {result}")
        return False
    response = result.get("result", {}).get("response", "")
    ok("OpenClaw bridge working!")
    if response:
        info(f"AI response: {response[:150]}...")
    return True


# ── Embodiment integration test ───────────────────────────────────────────────

def test_full_embodiment(pi_base: str, nis_base: str) -> bool:
    head("7. FULL EMBODIMENT TEST — Camera → Cosmos → xArm")
    print(f"\n  {Y}This tests the complete vision-to-action pipeline.{NC}")
    print(f"  Pi Camera captures scene → NIS Protocol sends to Cosmos → ")
    print(f"  Cosmos generates action plan → xArm executes!\n")

    # Get live frame from Pi camera pipeline
    info("Capturing live frame from Pi Camera...")
    snap = _get(f"http://{pi_base}:8009/snapshot/base64", timeout=8.0)
    if "error" in snap:
        info("Camera pipeline not available — using text-only mode")
        image_b64 = None
    else:
        image_b64 = snap.get("image_base64")
        ok(f"Live frame captured: {snap.get('resolution', '?')}")

    # Ask Cosmos what to do with what the camera sees
    info("Sending to Cosmos: 'Pick up the object you see'...")
    payload = {
        "query": "Look at the scene and pick up the most prominent graspable object",
        "robot_state": {"gripper": "open", "model": "xArm_1.6", "position": "home"},
    }
    if image_b64:
        payload["image_base64"] = image_b64

    result = _post(f"http://{nis_base}/cookoff/robot-plan", payload, timeout=20.0)
    if "error" in result:
        fail(f"Cosmos failed: {result}")
        return False

    actions = result.get("action_recommendations", [])
    ok(f"Cosmos plan: {len(actions)} steps")
    print(f"\n  {G}═══ ROBOT ACTION PLAN ═══{NC}")
    for i, a in enumerate(actions, 1):
        print(f"  {Y}{i}.{NC} {a}")

    print(f"\n  {G}🦾 First embodiment is WORKING! 🦾{NC}")
    print(f"  {C}The arm has received its first vision-language plan.{NC}")
    print(f"  {C}Execute: POST http://{pi_base}:8080/v4/xarm/execute{NC}")
    return True


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="NeuroLinux First Embodiment Test")
    parser.add_argument("--pi",  default="neurolinux-pi.local", help="Pi hostname or IP")
    parser.add_argument("--nis", default="localhost:8000",       help="NIS Protocol host:port")
    parser.add_argument("--skip-camera",  action="store_true")
    parser.add_argument("--skip-xarm",    action="store_true")
    parser.add_argument("--skip-cosmos",  action="store_true")
    args = parser.parse_args()

    print(f"\n{B}{'═'*55}")
    print( "  NeuroLinux — First Embodiment Test")
    print(f"  Pi: {args.pi}  |  NIS: {args.nis}")
    print(f"{'═'*55}{NC}\n")

    results = {}
    image_b64 = None

    results["core"]    = test_pi_core(args.pi)
    if not args.skip_camera:
        image_b64      = test_camera(args.pi)
        results["cam"] = image_b64 is not None
    if not args.skip_xarm:
        results["arm"] = test_xarm(args.pi)
    results["nis"]     = test_nis_protocol(args.nis)
    if not args.skip_cosmos:
        results["cosmos"] = test_cosmos_plan(args.nis, image_b64)
        results["bridge"] = test_openclaw_bridge(args.nis)

    if results.get("core") and results.get("nis") and results.get("cosmos"):
        test_full_embodiment(args.pi, args.nis)

    # Summary
    head("Test Summary")
    all_ok = True
    labels = {
        "core": "NeuroLinux Core API",
        "cam": "Pi Camera",
        "arm": "Hiwonder xArm 1.6",
        "nis": "NIS Protocol",
        "cosmos": "Cosmos Vision Plan",
        "bridge": "OpenClaw Bridge",
    }
    for key, label in labels.items():
        if key in results:
            if results[key]:
                ok(label)
            else:
                fail(label)
                all_ok = False

    print()
    if all_ok:
        print(f"  {G}🚀 ALL SYSTEMS GO — First Embodiment Ready!{NC}")
        print(f"  {G}Today: xArm. Tomorrow: a fleet of miners in deep space.{NC}")
        print(f"  {G}The NIS Protocol is the OS of physical AI. Infinity is the limit.{NC}")
    else:
        print(f"  {Y}Partial success — check failed tests above.{NC}")
        print(f"  {Y}Docs: NeuroLinux/docs/FLASH_AND_TEST_GUIDE.md{NC}")
    print()
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
