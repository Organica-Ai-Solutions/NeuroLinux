#!/usr/bin/env python3
"""Remove orphaned old detect_tip code fragment from neurolinux_agent_read.py."""
AGENT = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"

lines = open(AGENT, encoding="utf-8", errors="replace").read().splitlines(keepends=True)

# Find the orphan block: lines 1213-1246 (0-indexed: 1212-1245)
# Pattern: starts with 8-space indented "# Pass 1: bright blue"
# and ends before blank line + "class DetectTipRequest"

out = []
skip = False
i = 0
while i < len(lines):
    line = lines[i]
    # Detect start of orphan: indented code with no enclosing function
    # It sits right after the "# This is what NIS Protocol calls at /agent/chat" comment
    if (line.strip().startswith("# Pass 1: bright blue") and
            line.startswith("        ")):
        # Skip until we hit a top-level statement (class/def/@app or blank x2)
        skip = True

    if skip:
        stripped = line.strip()
        # Stop skipping at a blank line followed by top-level class/def
        if (stripped == "" and i + 1 < len(lines) and
                (lines[i+1].startswith("class ") or
                 lines[i+1].startswith("@app.") or
                 lines[i+1].startswith("def ") or
                 lines[i+1].strip().startswith("class ") or
                 lines[i+1].strip() == "")):
            skip = False
            # Don't emit the blank line that started the skip end either
            i += 1
            continue
        i += 1
        continue

    out.append(line)
    i += 1

result = "".join(out)
open(AGENT, "w", encoding="utf-8").write(result)
print(f"Done. Removed orphan block. Lines: {len(lines)} -> {len(out)}")
