#!/usr/bin/env python3
"""
NVIDIA Cosmos Cookoff — Recording Day Script
=============================================
Definitive demo for the <3min video submission.

Pipeline:
  HUMAN COMMAND
      │
      ▼
  [1] PERCEPTION — Camera → Scene Graph (Cosmos Reason 2)
      │
      ▼
  [2] REASONING  — NL + Scene → Action Plan (Cosmos Reason 2 on H100)
      │
      ▼
  [3] SIMULATION — Sim-Before-Act (Cosmos Predict 2.5 on H100)
      │
      ▼
  [4] PHYSICS    — PINN Validation (NIS Protocol)
      │
      ▼
  [5] EXECUTION  — xArm 1S servo commands (NeuroLinux)
      │
      ▼
  ROBOT MOVES

Usage:
    # Pre-flight check (no hardware needed)
    python demos/cookoff_recording_day.py --preflight

    # Simulation demo (no xArm)
    python demos/cookoff_recording_day.py --sim

    # Live demo (xArm plugged in)
    python demos/cookoff_recording_day.py --live

    # Interactive mode (type commands)
    python demos/cookoff_recording_day.py --interactive

    # Single command
    python demos/cookoff_recording_day.py --command "Pick up the red cube"

Team: Organica AI Solutions
Challenge: NVIDIA Cosmos Cookoff (Jan 29 – Feb 26, 2026)
Prize: 1st Place — $3,000 + DGX Spark
"""

import argparse
import asyncio
import json
import logging
import os
import sys
import time
from typing import Any, Dict, List, Optional

import numpy as np

# ── Path setup ──────────────────────────────────────────────
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("cookoff")

# ── Constants ───────────────────────────────────────────────
NIS_PROTOCOL_URL = os.getenv("NIS_PROTOCOL_URL", "http://localhost:8000")
COSMOS_REASON_URL = os.getenv("COSMOS_REASON_URL", "http://localhost:8100")
COSMOS_PREDICT_URL = os.getenv("COSMOS_PREDICT_URL", "http://localhost:8200")
NEUROLINUX_URL = os.getenv("NEUROLINUX_URL", "http://localhost:8080")

BANNER = r"""
╔══════════════════════════════════════════════════════════╗
║   NVIDIA COSMOS COOKOFF — ORGANICA AI SOLUTIONS          ║
║                                                          ║
║   NL Command → Cosmos Reason 2 → Sim-Before-Act         ║
║   → NIS PINN Physics → NeuroLinux xArm 1S               ║
╚══════════════════════════════════════════════════════════╝
"""

DEMO_COMMANDS = [
    "Wave hello to the audience",
    "Pick up the red cube from the table",
    "Place the cube in the green target zone on the left",
    "Return to home position",
]

# Colors for terminal output
C_GREEN = "\033[92m"
C_BLUE = "\033[94m"
C_YELLOW = "\033[93m"
C_CYAN = "\033[96m"
C_RED = "\033[91m"
C_BOLD = "\033[1m"
C_RESET = "\033[0m"


# ── Helpers ─────────────────────────────────────────────────

def stage_header(num: int, name: str, detail: str = ""):
    colors = {1: C_CYAN, 2: C_GREEN, 3: C_BLUE, 4: C_YELLOW, 5: C_GREEN}
    c = colors.get(num, "")
    print(f"\n{c}{C_BOLD}▶ STAGE {num}: {name}{C_RESET}")
    if detail:
        print(f"  {detail}")


def banner(text: str):
    w = max(len(text) + 4, 60)
    print(f"\n{'═' * w}")
    print(f"  {C_BOLD}{text}{C_RESET}")
    print(f"{'═' * w}\n")


def check_icon(ok: bool) -> str:
    return f"{C_GREEN}✓{C_RESET}" if ok else f"{C_RED}✗{C_RESET}"


# ── Pre-flight Checks ──────────────────────────────────────

async def preflight() -> Dict[str, bool]:
    """Check all services before recording."""
    import httpx

    print(BANNER)
    banner("PRE-FLIGHT CHECKS")

    checks = {}

    # NIS Protocol
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{NIS_PROTOCOL_URL}/health")
            data = r.json()
            ok = r.status_code == 200
            checks["nis_protocol"] = ok
            print(f"  {check_icon(ok)} NIS Protocol — v{data.get('version', '?')} at {NIS_PROTOCOL_URL}")
    except Exception as e:
        checks["nis_protocol"] = False
        print(f"  {check_icon(False)} NIS Protocol — {e}")

    # Cosmos Reason 2
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{COSMOS_REASON_URL}/health")
            ok = r.status_code == 200
            checks["cosmos_reason"] = ok
            print(f"  {check_icon(ok)} Cosmos Reason 2 — {COSMOS_REASON_URL}")
    except Exception as e:
        checks["cosmos_reason"] = False
        print(f"  {check_icon(False)} Cosmos Reason 2 — {e}")

    # Cosmos Predict 2.5
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{COSMOS_PREDICT_URL}/health")
            ok = r.status_code == 200
            checks["cosmos_predict"] = ok
            print(f"  {check_icon(ok)} Cosmos Predict 2.5 — {COSMOS_PREDICT_URL}")
    except Exception as e:
        checks["cosmos_predict"] = False
        print(f"  {check_icon(False)} Cosmos Predict 2.5 — {e}")

    # NeuroLinux
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{NEUROLINUX_URL}/health")
            ok = r.status_code == 200
            checks["neurolinux"] = ok
            print(f"  {check_icon(ok)} NeuroLinux Core — {NEUROLINUX_URL}")
    except Exception as e:
        checks["neurolinux"] = False
        print(f"  {check_icon(False)} NeuroLinux Core — {e}")

    # NeuroLinux Embodiment
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{NEUROLINUX_URL}/v4/embodiment/status")
            ok = r.status_code == 200
            checks["embodiment"] = ok
            print(f"  {check_icon(ok)} Embodiment Engine — ready")
    except Exception as e:
        checks["embodiment"] = False
        print(f"  {check_icon(False)} Embodiment Engine — {e}")

    # xArm
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{NEUROLINUX_URL}/v4/xarm/status")
            data = r.json()
            ok = data.get("connected", False)
            checks["xarm"] = ok
            print(f"  {check_icon(ok)} xArm 1S — {'connected' if ok else 'not connected (sim mode)'}")
    except Exception as e:
        checks["xarm"] = False
        print(f"  {check_icon(False)} xArm 1S — {e}")

    # NIS Protocol Cookoff routes
    try:
        async with httpx.AsyncClient(timeout=5.0) as c:
            r = await c.get(f"{NIS_PROTOCOL_URL}/cookoff/health")
            ok = r.status_code == 200
            checks["cookoff_routes"] = ok
            print(f"  {check_icon(ok)} Cookoff API routes — /cookoff/*")
    except Exception as e:
        checks["cookoff_routes"] = False
        print(f"  {check_icon(False)} Cookoff API routes — {e}")

    passed = sum(1 for v in checks.values() if v)
    total = len(checks)
    all_ok = passed == total
    print(f"\n  {C_BOLD}Result: {passed}/{total} checks passed{C_RESET}")
    if not all_ok:
        print(f"  {C_YELLOW}Tip: Missing services will use simulation/fallback mode{C_RESET}")

    return checks


# ── Pipeline Runner ─────────────────────────────────────────

async def run_pipeline_via_neurolinux(command: str, use_embodiment: bool = True) -> Dict:
    """
    Run the full 5-stage pipeline via NeuroLinux API.
    If embodiment is enabled, uses the perception + sim-before-act loop.
    Otherwise falls back to the direct pipeline.
    """
    import httpx

    if use_embodiment:
        async with httpx.AsyncClient(timeout=60.0) as c:
            r = await c.post(
                f"{NEUROLINUX_URL}/v4/embodiment/execute",
                json={"command": command, "autonomy": "SEMI_AUTO"},
            )
            return r.json()
    else:
        async with httpx.AsyncClient(timeout=60.0) as c:
            r = await c.post(
                f"{NEUROLINUX_URL}/v4/pipeline/run",
                json={"message": command, "mode": "chat"},
            )
            return r.json()


async def run_pipeline_via_nis(command: str, simulation: bool = True) -> Dict:
    """
    Run via NIS Protocol's /cookoff/xarm/execute endpoint.
    This uses the CosmosXArmBridge directly.
    """
    import httpx

    async with httpx.AsyncClient(timeout=60.0) as c:
        r = await c.post(
            f"{NIS_PROTOCOL_URL}/cookoff/xarm/execute",
            json={
                "command": command,
                "simulation": simulation,
                "speed_factor": 0.8,
            },
        )
        return r.json()


async def run_single_command(
    command: str,
    index: int,
    total: int,
    use_embodiment: bool = True,
    use_nis: bool = False,
    simulation: bool = True,
) -> Dict:
    """Execute one command through the full pipeline with pretty output."""
    banner(f"COMMAND {index + 1}/{total}: \"{command}\"")
    t0 = time.time()

    # ── Stage 1: Perception ──────────────────────────────────
    stage_header(1, "PERCEPTION", "Camera → Cosmos Reason 2 → Scene Graph")
    if use_embodiment:
        import httpx
        try:
            async with httpx.AsyncClient(timeout=5.0) as c:
                r = await c.get(f"{NEUROLINUX_URL}/v4/embodiment/scene")
                scene = r.json()
                n_obj = len(scene.get("objects", []))
                desc = scene.get("description", "")[:80]
                print(f"  Objects detected: {n_obj}")
                print(f"  Scene: {desc}")
        except Exception:
            print(f"  Scene: (perception loop not active — using snapshot)")
    else:
        print(f"  Scene: (direct pipeline mode — no perception loop)")

    # ── Stage 2-5: Execute ───────────────────────────────────
    stage_header(2, "REASONING", "NL + Scene → Cosmos Reason 2 → Action Plan")

    if use_nis:
        result = await run_pipeline_via_nis(command, simulation)
        cosmos = result.get("cosmos_reasoning", {})
        physics = result.get("physics_validation", {})
        execution = result.get("execution", {})

        if cosmos:
            chain = cosmos.get("reasoning_chain", cosmos.get("reasoning", ""))
            if chain:
                for line in str(chain).split(". ")[:4]:
                    if line.strip():
                        print(f"    > {line.strip()}.")
            plan = cosmos.get("action_plan", [])
            print(f"  Plan: {len(plan)} steps — {plan[:5]}")
            print(f"  Confidence: {cosmos.get('confidence', 'N/A')}")

        stage_header(3, "SIM-BEFORE-ACT", "Cosmos Predict 2.5 → Predicted State")
        print(f"  (Integrated in embodiment engine)")

        stage_header(4, "PINN PHYSICS", "NIS Protocol → Energy/Momentum/Collision checks")
        if physics:
            valid = physics.get("is_valid", physics.get("valid", True))
            conf = physics.get("confidence", physics.get("combined_confidence", "N/A"))
            print(f"  Valid: {valid}")
            print(f"  Confidence: {conf}")
            print(f"  Verdict: {C_GREEN}SAFE TO EXECUTE{C_RESET}" if valid else f"  {C_RED}BLOCKED{C_RESET}")

        stage_header(5, "XARM EXECUTION", "NeuroLinux → Servo commands → Robot moves")
        if execution:
            steps = execution.get("steps_executed", execution.get("completed", []))
            print(f"  Steps: {steps}")
            print(f"  Success: {execution.get('success', 'N/A')}")

    else:
        result = await run_pipeline_via_neurolinux(command, use_embodiment)

        if use_embodiment:
            reasoning = result.get("reasoning", "")
            if reasoning:
                for line in str(reasoning).split(". ")[:4]:
                    if line.strip():
                        print(f"    > {line.strip()}.")
            steps_total = result.get("steps_total", 0)
            steps_done = result.get("steps_completed", 0)
            print(f"  Plan: {steps_total} steps")

            stage_header(3, "SIM-BEFORE-ACT", "Cosmos Predict 2.5 → Predicted State")
            step_results = result.get("results", [])
            for sr in step_results[:5]:
                approved = sr.get("sim_approved", True)
                conf = sr.get("sim_confidence", 0)
                icon = f"{C_GREEN}✓{C_RESET}" if approved else f"{C_RED}✗{C_RESET}"
                print(f"  {icon} Step {sr.get('step', '?')}: {sr.get('action', '?')} — conf={conf:.2f}")

            stage_header(4, "PINN PHYSICS", "NIS Protocol → Energy/Momentum/Collision checks")
            aborted = result.get("steps_aborted", 0)
            if aborted == 0:
                print(f"  {C_GREEN}All {steps_total} steps validated — SAFE TO EXECUTE{C_RESET}")
            else:
                print(f"  {C_YELLOW}{aborted} steps rejected by physics{C_RESET}")

            stage_header(5, "XARM EXECUTION", "NeuroLinux → Servo commands → Robot moves")
            print(f"  Completed: {steps_done}/{steps_total}")
            print(f"  Autonomy: {result.get('autonomy', 'SEMI_AUTO')}")
            print(f"  Perception FPS: {result.get('perception_fps', 0)}")
        else:
            # Direct pipeline result
            pipeline_result = result.get("result", result)
            response = pipeline_result.get("response", "")[:200]
            print(f"  Response: {response}")

    elapsed = (time.time() - t0) * 1000
    success = result.get("steps_completed", result.get("success", 0))
    status_text = f"{C_GREEN}SUCCESS{C_RESET}" if success else f"{C_YELLOW}PARTIAL{C_RESET}"
    print(f"\n  {C_BOLD}{status_text} — {elapsed:.0f}ms total{C_RESET}")

    return result


# ── Demo Sequence ───────────────────────────────────────────

async def run_demo(
    commands: List[str],
    use_embodiment: bool = True,
    use_nis: bool = False,
    simulation: bool = True,
):
    """Run the full Cookoff demo sequence."""
    print(BANNER)
    mode = "EMBODIMENT" if use_embodiment else ("NIS PROTOCOL" if use_nis else "DIRECT")
    hw = "SIMULATION" if simulation else "LIVE HARDWARE"
    print(f"  Mode:     {C_BOLD}{mode}{C_RESET}")
    print(f"  Hardware: {C_BOLD}{hw}{C_RESET}")
    print(f"  Commands: {len(commands)}")
    print()

    # Start perception loop if using embodiment
    if use_embodiment:
        import httpx
        try:
            async with httpx.AsyncClient(timeout=10.0) as c:
                await c.post(f"{NEUROLINUX_URL}/v4/embodiment/start")
                print(f"  {C_CYAN}Perception loop started{C_RESET}")
                await asyncio.sleep(1.0)  # Let it capture a few frames
        except Exception as e:
            print(f"  {C_YELLOW}Perception loop: {e} (continuing without){C_RESET}")

    results = []
    for i, cmd in enumerate(commands):
        result = await run_single_command(
            cmd, i, len(commands),
            use_embodiment=use_embodiment,
            use_nis=use_nis,
            simulation=simulation,
        )
        results.append({"command": cmd, "result": result})
        if i < len(commands) - 1:
            await asyncio.sleep(1.0)

    # Stop perception loop
    if use_embodiment:
        import httpx
        try:
            async with httpx.AsyncClient(timeout=5.0) as c:
                await c.post(f"{NEUROLINUX_URL}/v4/embodiment/stop")
        except Exception:
            pass

    # ── Summary ──────────────────────────────────────────────
    banner("DEMO SUMMARY")
    for i, entry in enumerate(results):
        cmd = entry["command"]
        r = entry["result"]
        steps = r.get("steps_completed", 1 if r.get("success") else 0)
        total = r.get("steps_total", 1)
        ms = r.get("total_ms", 0)
        icon = f"{C_GREEN}✓{C_RESET}" if steps > 0 else f"{C_RED}✗{C_RESET}"
        print(f"  {icon} #{i+1} \"{cmd}\" — {steps}/{total} steps, {ms:.0f}ms")

    passed = sum(1 for e in results if e["result"].get("steps_completed", 0) > 0)
    print(f"\n  {C_BOLD}Result: {passed}/{len(results)} commands succeeded{C_RESET}")
    print(f"  Pipeline: NL → Cosmos Reason 2 → Sim-Before-Act → NIS PINN → xArm 1S")
    print(f"  {C_BOLD}Built for NVIDIA Cosmos Cookoff 2026{C_RESET}")
    print(f"  Organica AI Solutions — github.com/Organica-Ai-Solutions/NIS_Protocol")

    return results


# ── CLI ─────────────────────────────────────────────────────

async def main():
    parser = argparse.ArgumentParser(
        description="NVIDIA Cosmos Cookoff — Recording Day Demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python demos/cookoff_recording_day.py --preflight
  python demos/cookoff_recording_day.py --sim
  python demos/cookoff_recording_day.py --live
  python demos/cookoff_recording_day.py --command "Pick up the red cube"
  python demos/cookoff_recording_day.py --interactive
        """,
    )
    parser.add_argument("--preflight", action="store_true",
                        help="Run pre-flight checks only")
    parser.add_argument("--sim", action="store_true",
                        help="Run demo in simulation mode (default)")
    parser.add_argument("--live", action="store_true",
                        help="Run demo with live xArm hardware")
    parser.add_argument("--interactive", action="store_true",
                        help="Interactive mode — type commands live")
    parser.add_argument("--command", type=str, default=None,
                        help="Execute a single command")
    parser.add_argument("--no-embodiment", action="store_true",
                        help="Skip embodiment engine, use direct pipeline")
    parser.add_argument("--nis", action="store_true",
                        help="Use NIS Protocol /cookoff/xarm/* routes instead of NeuroLinux")
    parser.add_argument("--cosmos-url", type=str, default=None,
                        help="Override Cosmos Reason 2 URL")
    args = parser.parse_args()

    if args.cosmos_url:
        global COSMOS_REASON_URL
        COSMOS_REASON_URL = args.cosmos_url

    if args.preflight:
        await preflight()
        return

    use_embodiment = not args.no_embodiment
    simulation = not args.live

    if args.interactive:
        print(BANNER)
        banner("INTERACTIVE MODE — Type commands (q to quit)")
        idx = 0
        while True:
            try:
                cmd = input(f"\n{C_CYAN}Command>{C_RESET} ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not cmd or cmd.lower() in ("q", "quit", "exit"):
                break
            await run_single_command(
                cmd, idx, idx + 1,
                use_embodiment=use_embodiment,
                use_nis=args.nis,
                simulation=simulation,
            )
            idx += 1

    elif args.command:
        print(BANNER)
        await run_single_command(
            args.command, 0, 1,
            use_embodiment=use_embodiment,
            use_nis=args.nis,
            simulation=simulation,
        )

    else:
        await run_demo(
            DEMO_COMMANDS,
            use_embodiment=use_embodiment,
            use_nis=args.nis,
            simulation=simulation,
        )


if __name__ == "__main__":
    asyncio.run(main())
