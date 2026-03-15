#!/usr/bin/env python3
"""
Two-loop calibration launcher
==============================
Runs prop_calibrate.py (fast P-control) and cosmos_supervisor.py
(slow gain adjuster) in parallel as subprocesses.

Usage:
  python calibrate_with_cosmos.py               # all poses
  python calibrate_with_cosmos.py wave_up       # single pose
  python calibrate_with_cosmos.py --dry-run     # no arm movement
"""
import sys
import subprocess
import threading
import time
import os

_UTF8_ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

HERE  = os.path.dirname(os.path.abspath(__file__))
PROP  = os.path.join(HERE, "prop_calibrate.py")
SUPV  = os.path.join(HERE, "cosmos_supervisor.py")


def stream_output(proc, prefix, color_code):
    """Stream subprocess stdout with a colored prefix."""
    RESET = "\033[0m"
    COLOR = f"\033[{color_code}m"
    for line in proc.stdout:
        print(f"{COLOR}[{prefix}]{RESET} {line}", end="", flush=True)


def main():
    args = sys.argv[1:]
    dry  = "--dry-run" in args
    poses = [a for a in args if not a.startswith("--")]

    prop_cmd = [sys.executable, PROP] + (["--dry-run"] if dry else []) + poses
    supv_cmd = [sys.executable, SUPV]

    print("="*64)
    print("  TWO-LOOP CALIBRATION")
    print("  Fast loop  -> prop_calibrate.py   (P-control, ~5 Hz)")
    print("  Slow loop  -> cosmos_supervisor.py (Cosmos gain adjuster)")
    print("  Cosmos adjusts GAINS -- never servo positions directly")
    print("="*64)
    if dry:
        print("  *** DRY RUN — supervisor only, no arm movement ***\n")
    else:
        print()

    # Start Cosmos supervisor first so gains file exists before P-loop reads it
    supv_proc = subprocess.Popen(
        supv_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
        env=_UTF8_ENV,
    )
    supv_thread = threading.Thread(
        target=stream_output,
        args=(supv_proc, "COSMOS", "36"),   # cyan
        daemon=True,
    )
    supv_thread.start()
    time.sleep(2.5)   # let supervisor write initial gains file

    # Start P-control loop
    prop_proc = subprocess.Popen(
        prop_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
        env=_UTF8_ENV,
    )
    prop_thread = threading.Thread(
        target=stream_output,
        args=(prop_proc, "PCTRL ", "33"),   # yellow
        daemon=True,
    )
    prop_thread.start()

    # Wait for P-control to finish (it terminates after all poses)
    prop_proc.wait()
    print("\n" + "="*64)
    print("  P-control finished — killing supervisor")
    supv_proc.terminate()
    supv_thread.join(timeout=2)
    prop_thread.join(timeout=2)

    code = prop_proc.returncode
    if code == 0:
        print("  [OK] Calibration complete")
        print("  Run: python push_both.py")
    else:
        print(f"  [WARN]  P-control exited with code {code}")


if __name__ == "__main__":
    main()
