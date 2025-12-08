#!/bin/bash
# Test NeuroLinux agents locally without Docker
# Usage: ./scripts/test-agents-local.sh [agent]
#   agent: core, vision, voice, reasoning, all

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log() { echo -e "${BLUE}[TEST]${NC} $1"; }
success() { echo -e "${GREEN}[OK]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; }

cd "$PROJECT_ROOT"
export PYTHONPATH="$PROJECT_ROOT"

# Check Python
if ! command -v python3 &> /dev/null; then
    error "Python3 not found"
    exit 1
fi

test_core() {
    log "Testing Core API Gateway..."
    
    # Check imports
    python3 -c "
from src.main import app
print('✓ Core imports OK')
print(f'  Routes: {len(app.routes)}')
" || { error "Core import failed"; return 1; }
    
    success "Core agent OK"
}

test_vision() {
    log "Testing Vision Agent..."
    
    # Check imports (without loading model)
    python3 -c "
from src.agents.vision_agent import app, DetectionResponse
print('✓ Vision imports OK')

# Check YOLO availability
try:
    from ultralytics import YOLO
    print('✓ YOLO available')
except ImportError:
    print('⚠ YOLO not installed (pip install ultralytics)')
" || { error "Vision import failed"; return 1; }
    
    success "Vision agent OK"
}

test_voice() {
    log "Testing Voice Agent..."
    
    python3 -c "
from src.agents.voice_agent import app, TranscriptionResponse
print('✓ Voice imports OK')

# Check Whisper availability
try:
    from faster_whisper import WhisperModel
    print('✓ faster-whisper available')
except ImportError:
    print('⚠ faster-whisper not installed (pip install faster-whisper)')
" || { error "Voice import failed"; return 1; }
    
    success "Voice agent OK"
}

test_reasoning() {
    log "Testing Reasoning Agent..."
    
    python3 -c "
from src.agents.reasoning_agent import app, ChatResponse, EmbeddingResponse
print('✓ Reasoning imports OK')

# Check dependencies
try:
    from sentence_transformers import SentenceTransformer
    print('✓ sentence-transformers available')
except ImportError:
    print('⚠ sentence-transformers not installed')

try:
    from transformers import pipeline
    print('✓ transformers available')
except ImportError:
    print('⚠ transformers not installed')

try:
    from openai import OpenAI
    print('✓ openai available')
except ImportError:
    print('⚠ openai not installed')
" || { error "Reasoning import failed"; return 1; }
    
    success "Reasoning agent OK"
}

run_agent() {
    local agent=$1
    local port=$2
    
    log "Starting $agent agent on port $port..."
    log "Press Ctrl+C to stop"
    
    case $agent in
        core)
            python3 -m uvicorn src.main:app --host 0.0.0.0 --port $port --reload
            ;;
        vision)
            PORT=$port python3 -c "from src.agents.vision_agent import main; main()"
            ;;
        voice)
            PORT=$port python3 -c "from src.agents.voice_agent import main; main()"
            ;;
        reasoning)
            PORT=$port python3 -c "from src.agents.reasoning_agent import main; main()"
            ;;
    esac
}

usage() {
    cat << EOF
NeuroLinux Local Agent Tester

Usage: $0 [command] [agent]

Commands:
  test [agent]    Test agent imports (default)
  run [agent]     Run agent locally
  
Agents:
  core            API Gateway (port 8000)
  vision          Object detection (port 8001)
  voice           Speech recognition (port 8002)
  reasoning       LLM inference (port 8003)
  all             Test all agents

Examples:
  $0 test all           # Test all agent imports
  $0 run core           # Run core API locally
  $0 run vision         # Run vision agent locally
EOF
}

# Parse args
COMMAND="${1:-test}"
AGENT="${2:-all}"

case $COMMAND in
    test)
        case $AGENT in
            core) test_core ;;
            vision) test_vision ;;
            voice) test_voice ;;
            reasoning) test_reasoning ;;
            all)
                test_core
                test_vision
                test_voice
                test_reasoning
                echo ""
                success "All agent tests passed!"
                ;;
            *) usage; exit 1 ;;
        esac
        ;;
    run)
        case $AGENT in
            core) run_agent core 8000 ;;
            vision) run_agent vision 8001 ;;
            voice) run_agent voice 8002 ;;
            reasoning) run_agent reasoning 8003 ;;
            *) usage; exit 1 ;;
        esac
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        usage
        exit 1
        ;;
esac
