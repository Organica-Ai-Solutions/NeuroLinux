#!/bin/bash

###############################################################################
# NIS Protocol Codebase Analysis Script
###############################################################################

NIS_DIR="$HOME/Desktop/NIS_Protocol"
OUTPUT_DIR="$HOME/Desktop/NeuroLinux/phase0-foundation"

echo "Analyzing NIS Protocol codebase..."
echo ""

# Count Python files
echo "=== Python Files ==="
find "$NIS_DIR" -name "*.py" -type f | wc -l

# List main modules
echo ""
echo "=== Main Modules ==="
find "$NIS_DIR" -maxdepth 2 -type d | grep -v "__pycache__" | grep -v ".git"

# Find configuration files
echo ""
echo "=== Configuration Files ==="
find "$NIS_DIR" -name "*.yml" -o -name "*.yaml" -o -name "*.toml" -o -name "*.json" | head -20

# Find API endpoints
echo ""
echo "=== FastAPI Endpoints ==="
grep -r "@app\." "$NIS_DIR" --include="*.py" | head -20

# Find Docker files
echo ""
echo "=== Docker Files ==="
find "$NIS_DIR" -name "Dockerfile" -o -name "docker-compose*"

echo ""
echo "Analysis complete. Check $OUTPUT_DIR/nis_analysis.txt for details."
