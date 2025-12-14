#!/bin/bash
# ============================================
# BitNet Setup Script for NeuroLinux
# Downloads and builds Microsoft's BitNet b1.58
# ============================================

set -e

BITNET_DIR="${HOME}/bitnet"
MODEL_DIR="${HOME}/NeuroLinux/models/bitnet"

echo "🧠 BitNet Setup for NeuroLinux"
echo "=============================="
echo ""

# Check system
echo "📊 System Info:"
echo "  RAM: $(free -h | awk '/^Mem:/ {print $2}')"
echo "  Disk: $(df -h / | awk 'NR==2 {print $4}') free"
echo ""

# Step 1: Install dependencies
echo "📦 Step 1: Installing dependencies..."
sudo apt-get update
sudo apt-get install -y \
    cmake \
    git \
    python3-pip \
    python3-venv \
    wget \
    build-essential

# Install clang-18 (required for bitnet.cpp)
if ! command -v clang-18 &> /dev/null; then
    echo "📦 Installing clang-18..."
    wget https://apt.llvm.org/llvm.sh
    chmod +x llvm.sh
    sudo ./llvm.sh 18
    rm llvm.sh
fi

# Step 2: Clone BitNet repo
echo ""
echo "📥 Step 2: Cloning BitNet repository..."
if [ -d "$BITNET_DIR" ]; then
    echo "  BitNet directory exists, pulling latest..."
    cd "$BITNET_DIR"
    git pull
else
    git clone --recursive https://github.com/microsoft/BitNet.git "$BITNET_DIR"
    cd "$BITNET_DIR"
fi

# Step 3: Create virtual environment
echo ""
echo "🐍 Step 3: Setting up Python environment..."
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pip install huggingface_hub

# Step 4: Download the model
echo ""
echo "📥 Step 4: Downloading BitNet b1.58 2B model..."
mkdir -p "$MODEL_DIR"

# Download using huggingface-cli
huggingface-cli download microsoft/BitNet-b1.58-2B-4T-gguf \
    --local-dir "$MODEL_DIR" \
    --include "*.gguf" "*.json"

# Step 5: Build bitnet.cpp
echo ""
echo "🔨 Step 5: Building bitnet.cpp..."
cd "$BITNET_DIR"

# Set clang as compiler
export CC=clang-18
export CXX=clang++-18

python setup_env.py -md "$MODEL_DIR" -q i2_s

echo ""
echo "✅ BitNet Setup Complete!"
echo ""
echo "Model location: $MODEL_DIR"
echo "BitNet binary: $BITNET_DIR/build/bin/llama-cli"
echo ""
echo "To run inference:"
echo "  cd $BITNET_DIR"
echo "  source venv/bin/activate"
echo "  python run_inference.py -m $MODEL_DIR -p 'Hello, I am BitNet'"
echo ""
