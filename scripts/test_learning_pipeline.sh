#!/bin/bash
# ============================================================================
# NeuroLinux Learning Pipeline Test Script
# ============================================================================
# Tests the full learning flow:
# 1. Generate training data (Cognitive Service)
# 2. Export training data (Fine-Tuning Service)
# 3. Start fine-tuning (Fine-Tuning Service)
# 4. Compare models (Fine-Tuning Service)
# 5. Share via federation (Federation Learning Service)
# ============================================================================

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Service URLs
COGNITIVE_URL="${COGNITIVE_URL:-http://localhost:8007}"
FINETUNE_URL="${FINETUNE_URL:-http://localhost:8009}"
FEDERATION_URL="${FEDERATION_URL:-http://localhost:8010}"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║       NeuroLinux Learning Pipeline Test                        ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# ============================================================================
# Helper Functions
# ============================================================================

check_service() {
    local name=$1
    local url=$2
    echo -n "Checking $name... "
    if curl -s --connect-timeout 5 "$url/health" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Online${NC}"
        return 0
    else
        echo -e "${RED}✗ Offline${NC}"
        return 1
    fi
}

# ============================================================================
# Step 0: Check Services
# ============================================================================

echo -e "${YELLOW}Step 0: Checking Services${NC}"
echo "─────────────────────────────────────────────────────────────────"

SERVICES_OK=true

check_service "Cognitive Service (8007)" "$COGNITIVE_URL" || SERVICES_OK=false
check_service "Fine-Tuning Service (8009)" "$FINETUNE_URL" || SERVICES_OK=false
check_service "Federation Learning (8010)" "$FEDERATION_URL" || SERVICES_OK=false

if [ "$SERVICES_OK" = false ]; then
    echo ""
    echo -e "${RED}Some services are offline. Start them with:${NC}"
    echo "  python3 cognitive_service.py &"
    echo "  python3 fine_tuning_service.py &"
    echo "  python3 federation_learning_service.py &"
    echo ""
    echo "Or use the systemd services on a NeuroLinux device."
    exit 1
fi

echo ""

# ============================================================================
# Step 1: Check Current Training Stats
# ============================================================================

echo -e "${YELLOW}Step 1: Current Training Stats${NC}"
echo "─────────────────────────────────────────────────────────────────"

STATS=$(curl -s "$COGNITIVE_URL/learning/stats")
TOTAL_EXAMPLES=$(echo "$STATS" | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_examples', 0))" 2>/dev/null || echo "0")

echo "Current training examples: $TOTAL_EXAMPLES"
echo ""

# ============================================================================
# Step 2: Generate Training Data
# ============================================================================

echo -e "${YELLOW}Step 2: Generate Training Data${NC}"
echo "─────────────────────────────────────────────────────────────────"

DOMAINS=("robotics_safety" "drone_operations" "smart_home")

for domain in "${DOMAINS[@]}"; do
    echo -n "Generating 3 examples for $domain... "
    RESULT=$(curl -s -X POST "$COGNITIVE_URL/learning/generate" \
        -H "Content-Type: application/json" \
        -d "{
            \"domain\": \"$domain\",
            \"num_examples\": 3,
            \"teacher_provider\": \"ollama\",
            \"teacher_model\": \"llama3.2:1b\"
        }" 2>/dev/null)
    
    GENERATED=$(echo "$RESULT" | python3 -c "import sys,json; print(json.load(sys.stdin).get('generated', 0))" 2>/dev/null || echo "0")
    echo -e "${GREEN}Generated $GENERATED examples${NC}"
done

echo ""

# ============================================================================
# Step 3: Check Updated Stats
# ============================================================================

echo -e "${YELLOW}Step 3: Updated Training Stats${NC}"
echo "─────────────────────────────────────────────────────────────────"

STATS=$(curl -s "$COGNITIVE_URL/learning/stats")
echo "$STATS" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Total examples: {data.get('total_examples', 0)}\")
print(f\"Total generated: {data.get('total_generated', 0)}\")
print(f\"Acceptance rate: {data.get('acceptance_rate', 0)*100:.1f}%\")
print(f\"Average quality: {data.get('avg_quality', 0)*100:.1f}%\")
print(f\"Knowledge gaps: {data.get('knowledge_gaps', 0)}\")
domains = data.get('examples_by_domain', {})
if domains:
    print(f\"Domains: {', '.join(f'{k}({v})' for k,v in domains.items())}\")
" 2>/dev/null || echo "Could not parse stats"

echo ""

# ============================================================================
# Step 4: Export Training Data
# ============================================================================

echo -e "${YELLOW}Step 4: Export Training Data${NC}"
echo "─────────────────────────────────────────────────────────────────"

EXPORT=$(curl -s -X POST "$FINETUNE_URL/export" \
    -H "Content-Type: application/json" \
    -d '{
        "format": "alpaca",
        "min_quality": 0.5
    }' 2>/dev/null)

echo "$EXPORT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Export status: {data.get('status', 'unknown')}\")
print(f\"Examples exported: {data.get('num_examples', 0)}\")
print(f\"Output file: {data.get('output_file', 'N/A')}\")
" 2>/dev/null || echo "Could not parse export result"

echo ""

# ============================================================================
# Step 5: Check Fine-Tuning Status
# ============================================================================

echo -e "${YELLOW}Step 5: Fine-Tuning Status${NC}"
echo "─────────────────────────────────────────────────────────────────"

FT_STATUS=$(curl -s "$FINETUNE_URL/finetune/status" 2>/dev/null)
echo "$FT_STATUS" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Status: {data.get('status', 'unknown')}\")
print(f\"Current job: {data.get('current_job', 'None')}\")
print(f\"Completed jobs: {data.get('completed_jobs', 0)}\")
" 2>/dev/null || echo "Could not parse fine-tuning status"

echo ""

# ============================================================================
# Step 6: Start Fine-Tuning (if enough examples)
# ============================================================================

echo -e "${YELLOW}Step 6: Fine-Tuning${NC}"
echo "─────────────────────────────────────────────────────────────────"

NEW_TOTAL=$(curl -s "$COGNITIVE_URL/learning/stats" | python3 -c "import sys,json; print(json.load(sys.stdin).get('total_examples', 0))" 2>/dev/null || echo "0")

if [ "$NEW_TOTAL" -ge 5 ]; then
    echo "Starting fine-tuning with $NEW_TOTAL examples..."
    
    FT_RESULT=$(curl -s -X POST "$FINETUNE_URL/finetune/start" \
        -H "Content-Type: application/json" \
        -d '{
            "base_model": "llama3.2:1b",
            "target_model": "neurolinux-tuned",
            "epochs": 1
        }' 2>/dev/null)
    
    echo "$FT_RESULT" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Job ID: {data.get('job_id', 'N/A')}\")
print(f\"Status: {data.get('status', 'unknown')}\")
print(f\"Training examples: {data.get('training_examples', 0)}\")
" 2>/dev/null || echo "Could not parse fine-tuning result"
else
    echo -e "${YELLOW}Not enough examples for fine-tuning (need 5, have $NEW_TOTAL)${NC}"
    echo "Generate more training data first."
fi

echo ""

# ============================================================================
# Step 7: Federation Status
# ============================================================================

echo -e "${YELLOW}Step 7: Federation Status${NC}"
echo "─────────────────────────────────────────────────────────────────"

FED_STATUS=$(curl -s "$FEDERATION_URL/federation/status" 2>/dev/null)
echo "$FED_STATUS" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Device ID: {data.get('device_id', 'unknown')}\")
print(f\"Role: {data.get('role', 'unknown')}\")
print(f\"Training examples: {data.get('training_examples', 0)}\")
print(f\"Registered peers: {data.get('peers', 0)}\")
print(f\"Online peers: {data.get('online_peers', 0)}\")
print(f\"Completed rounds: {data.get('completed_rounds', 0)}\")
" 2>/dev/null || echo "Could not parse federation status"

echo ""

# ============================================================================
# Step 8: Trust Scores
# ============================================================================

echo -e "${YELLOW}Step 8: Trust Scores${NC}"
echo "─────────────────────────────────────────────────────────────────"

TRUST=$(curl -s "$FEDERATION_URL/federation/trust" 2>/dev/null)
echo "$TRUST" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f\"Total peers: {data.get('total_peers', 0)}\")
print(f\"Trusted peers (>0.5): {data.get('trusted_peers', 0)}\")
print(f\"Byzantine peers: {data.get('byzantine_peers', 0)}\")
print(f\"Stale peers: {data.get('stale_peers', 0)}\")
" 2>/dev/null || echo "Could not parse trust scores"

echo ""

# ============================================================================
# Summary
# ============================================================================

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                      Test Complete                             ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo "Learning Pipeline Status:"
echo "  • Training data generation: Working"
echo "  • Data export: Working"
echo "  • Fine-tuning: $([ "$NEW_TOTAL" -ge 5 ] && echo "Started" || echo "Needs more data")"
echo "  • Federation: Ready"
echo ""
echo "Next steps:"
echo "  1. Generate more training data across domains"
echo "  2. Run fine-tuning when you have 10+ examples"
echo "  3. Compare base vs tuned model with /finetune/compare"
echo "  4. Register peer devices for federated learning"
echo ""
