#!/usr/bin/env python3
"""
NIS Protocol → NeuroLinux Sync Script
=====================================
Syncs latest NIS Protocol components to NeuroLinux overlay and tracks version.

Usage:
    python scripts/sync_nis_protocol.py [--dry-run]
    
    From repo root:
    python scripts/sync_nis_protocol.py

Requires: NIS_Protocol repo sibling to NeuroLinux (or set NIS_PROTOCOL_PATH)
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Paths
SCRIPT_DIR = Path(__file__).resolve().parent
NEUROLINUX_ROOT = SCRIPT_DIR.parent
OVERLAY_DIR = NEUROLINUX_ROOT / "neurolinux-os" / "buildroot" / "board" / "neurolinux" / "overlay" / "opt" / "neurolinux"
SRC_AGENTS_DIR = NEUROLINUX_ROOT / "src" / "agents"

# Default: sibling NIS_Protocol
NIS_PROTOCOL_DEFAULT = NEUROLINUX_ROOT.parent / "NIS_Protocol"

# Files to sync: (source_path, dest_path relative to overlay or dest dir)
# Source is relative to NIS_Protocol root
SYNC_MAP = [
    # Cosmos / NVIDIA Stack
    ("src/agents/cosmos/cosmos_reasoner.py", OVERLAY_DIR / "agents" / "cosmos_reasoner.py"),
    ("src/agents/cosmos/cosmos_data_generator.py", OVERLAY_DIR / "agents" / "cosmos_data_generator.py"),
    ("src/agents/cosmos/__init__.py", OVERLAY_DIR / "agents" / "__init__.py"),
    # Core integration (if exist in NIS Protocol)
    ("src/core/nvidia_integration.py", OVERLAY_DIR / "nvidia_integration.py"),
    # Hiwonder xArm 1S / 1.6 driver
    ("src/neurolinux/drivers/hiwonder_xarm.py", OVERLAY_DIR / "drivers" / "hiwonder_xarm.py"),
]

# NIS Protocol neurolinux package → NeuroLinux overlay (when files exist in NIS)
NEUROLINUX_SYNC = [
    ("src/neurolinux/agentic_control.py", "agentic_control.py"),
    ("src/neurolinux/vla_controller.py", "vla_controller.py"),
    ("src/neurolinux/hardware_adapters.py", "hardware_adapters.py"),
    ("src/neurolinux/nis_integration.py", "nis_integration.py"),
    ("src/neurolinux/robot_drivers.py", "robot_drivers.py"),
    ("src/neurolinux/edge_deployment.py", "edge_deployment.py"),
    ("src/neurolinux/pc_bridge.py", "pc_bridge.py"),
]

VERSION_FILE = OVERLAY_DIR / "nis_protocol_version.json"


def get_nis_version(nis_root: Path) -> str:
    """Get NIS Protocol version from main.py or package"""
    main_py = nis_root / "main.py"
    if main_py.exists():
        text = main_py.read_text(encoding="utf-8")
        for line in text.splitlines():
            if "version=" in line and "4." in line:
                # Extract version string
                import re
                m = re.search(r'version="([^"]+)"', line)
                if m:
                    return m.group(1)
    return "unknown"


def sync_file(src: Path, dst: Path, dry_run: bool) -> bool:
    """Copy src to dst if src exists"""
    if not src.exists():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dry_run:
        print(f"  [DRY-RUN] would copy {src} -> {dst}")
        return True
    shutil.copy2(src, dst)
    print(f"  copied {src.name} -> {dst.relative_to(OVERLAY_DIR)}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Sync NIS Protocol to NeuroLinux")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be copied")
    parser.add_argument("--nis-path", type=str, default=None, help="Path to NIS_Protocol repo")
    args = parser.parse_args()

    nis_root = Path(args.nis_path) if args.nis_path else NIS_PROTOCOL_DEFAULT
    if not nis_root.exists():
        print(f"Error: NIS Protocol not found at {nis_root}")
        print("  Set NIS_PROTOCOL_PATH or place NIS_Protocol next to NeuroLinux")
        sys.exit(1)

    version = get_nis_version(nis_root)
    print(f"NIS Protocol: {nis_root}")
    print(f"Version: {version}")
    print(f"NeuroLinux overlay: {OVERLAY_DIR}")
    print()

    copied = 0

    # Sync SYNC_MAP
    for rel_src, dst in SYNC_MAP:
        src = nis_root / rel_src
        if sync_file(src, dst, args.dry_run):
            copied += 1

    # Sync NEUROLINUX_SYNC (src/neurolinux/* -> overlay)
    for rel_src, dest_name in NEUROLINUX_SYNC:
        src = nis_root / rel_src
        dst = OVERLAY_DIR / dest_name
        if sync_file(src, dst, args.dry_run):
            copied += 1

    # Write version file
    version_data = {
        "nis_protocol_version": version,
        "synced_at": subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=nis_root,
            capture_output=True,
            text=True,
        ).stdout.strip() if (nis_root / ".git").exists() else "unknown",
        "files_synced": copied,
    }
    if not args.dry_run and OVERLAY_DIR.exists():
        OVERLAY_DIR.mkdir(parents=True, exist_ok=True)
        VERSION_FILE.write_text(json.dumps(version_data, indent=2), encoding="utf-8")
        print(f"  wrote {VERSION_FILE.name}")

    print()
    print(f"Done. Synced {copied} files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
