#!/bin/bash
# NeuroLinux Model Downloader
# Downloads AI models to local cache (mounted as volumes)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
MODELS_DIR="${PROJECT_ROOT}/models"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

log() { echo -e "${BLUE}[MODELS]${NC} $1"; }
success() { echo -e "${GREEN}[SUCCESS]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }

usage() {
    cat << EOF
NeuroLinux Model Downloader

Usage: $0 [MODEL_TYPE...]

Model Types:
  vision      YOLO models for object detection (~50MB)
  voice       Whisper models for STT (~500MB-3GB)
  llm         LLM models for reasoning (~varies)
  embeddings  Sentence transformer models (~500MB)
  all         Download all models

Options:
  --small     Download smallest model variants
  --medium    Download medium model variants (default)
  --large     Download largest model variants
  -h, --help  Show this help

Examples:
  $0 vision                    # Download YOLO models
  $0 voice --small             # Download tiny Whisper
  $0 all --medium              # Download all medium models
EOF
}

# Parse arguments
MODEL_TYPES=()
SIZE="medium"

while [[ $# -gt 0 ]]; do
    case $1 in
        --small) SIZE="small"; shift ;;
        --medium) SIZE="medium"; shift ;;
        --large) SIZE="large"; shift ;;
        -h|--help) usage; exit 0 ;;
        all) MODEL_TYPES=(vision voice embeddings); shift ;;
        vision|voice|llm|embeddings) MODEL_TYPES+=("$1"); shift ;;
        *) echo "Unknown option: $1"; usage; exit 1 ;;
    esac
done

[[ ${#MODEL_TYPES[@]} -eq 0 ]] && { usage; exit 1; }

# Create directories
mkdir -p "${MODELS_DIR}"/{vision,whisper,llm,embeddings,huggingface}

download_vision() {
    log "Downloading YOLO models..."
    cd "${MODELS_DIR}/vision"
    
    case $SIZE in
        small)  MODEL="yolov8n.pt" ;;  # 6MB
        medium) MODEL="yolov8s.pt" ;;  # 22MB
        large)  MODEL="yolov8m.pt" ;;  # 52MB
    esac
    
    if [[ ! -f "$MODEL" ]]; then
        python3 -c "from ultralytics import YOLO; YOLO('${MODEL}')"
        success "Downloaded ${MODEL}"
    else
        warn "${MODEL} already exists"
    fi
    
    # Also download WALDO drone detection model if available
    log "Checking for WALDO drone detection model..."
    if command -v huggingface-cli &> /dev/null; then
        huggingface-cli download StephanST/WALDO30 --local-dir waldo || warn "WALDO model not available"
    fi
}

download_voice() {
    log "Downloading Whisper models..."
    cd "${MODELS_DIR}/whisper"
    
    case $SIZE in
        small)  MODEL="tiny" ;;    # ~75MB
        medium) MODEL="base" ;;    # ~150MB
        large)  MODEL="small" ;;   # ~500MB
    esac
    
    # faster-whisper uses CTranslate2 format
    if [[ ! -d "${MODEL}" ]]; then
        python3 -c "
from faster_whisper import WhisperModel
model = WhisperModel('${MODEL}', device='cpu', compute_type='int8')
print('Model downloaded')
"
        success "Downloaded Whisper ${MODEL}"
    else
        warn "Whisper ${MODEL} already exists"
    fi
}

download_embeddings() {
    log "Downloading embedding models..."
    
    case $SIZE in
        small)  MODEL="all-MiniLM-L6-v2" ;;      # ~90MB
        medium) MODEL="all-mpnet-base-v2" ;;     # ~420MB
        large)  MODEL="all-mpnet-base-v2" ;;     # Same as medium
    esac
    
    python3 -c "
from sentence_transformers import SentenceTransformer
import os
os.environ['SENTENCE_TRANSFORMERS_HOME'] = '${MODELS_DIR}/embeddings'
model = SentenceTransformer('${MODEL}')
print('Model downloaded')
"
    success "Downloaded ${MODEL}"
}

download_llm() {
    log "LLM models are large and deployment-specific."
    log "Recommended options:"
    echo ""
    echo "  For Raspberry Pi (2GB RAM):"
    echo "    - Use NVIDIA NIM API (cloud)"
    echo "    - TinyLlama-1.1B (quantized)"
    echo ""
    echo "  For Jetson/x86 (8GB+ RAM):"
    echo "    - Phi-3-mini-4k-instruct"
    echo "    - Mistral-7B-Instruct (quantized)"
    echo ""
    echo "  Download manually with:"
    echo "    huggingface-cli download <model-name> --local-dir ${MODELS_DIR}/llm/<model>"
    echo ""
}

# Execute downloads
for type in "${MODEL_TYPES[@]}"; do
    case $type in
        vision) download_vision ;;
        voice) download_voice ;;
        embeddings) download_embeddings ;;
        llm) download_llm ;;
    esac
done

echo ""
success "Model download complete!"
log "Models stored in: ${MODELS_DIR}"
du -sh "${MODELS_DIR}"/* 2>/dev/null || true
