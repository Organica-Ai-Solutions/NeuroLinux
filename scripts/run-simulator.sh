#!/usr/bin/env bash
# Run NeuroLinux in simulator mode — no Pi, no xArm, no camera, no GPU required.
# Launches the hardware simulator (port 8085) + cosmos agent in sim mode (port 8009).
#
# Open the dashboard at http://localhost:8080 after starting.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export SIMULATOR_MODE=true
export COSMOS_REASON_URL=""        # disable H100 probes
export COSMOS_PREDICT_URL=""
export COSMOS_TRANSFER_URL=""
export NIS_PROTOCOL_URL="http://127.0.0.1:8000"  # will fall back if not running

echo "[sim] starting hardware simulator on :8085"
python -m uvicorn src.agents.simulator:app --host 0.0.0.0 --port 8085 &
SIM_PID=$!

echo "[sim] starting cosmos agent on :8009 (will fall back to ollama/simulation)"
python -m uvicorn src.agents.cosmos_agent:app --host 0.0.0.0 --port 8009 &
COSMOS_PID=$!

trap 'kill $SIM_PID $COSMOS_PID 2>/dev/null || true' EXIT INT TERM

echo "[sim] both services up. Dashboard: http://localhost:8080"
echo "[sim] Ctrl-C to stop."
wait
