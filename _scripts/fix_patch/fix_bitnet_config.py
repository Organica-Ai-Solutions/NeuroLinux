#!/usr/bin/env python3
"""
Fix BitNet config.json to use native transformers BitNetForCausalLM
(transformers 4.46+ has built-in BitNet support — no custom code needed)
"""
import json, os, torch
from pathlib import Path

BITNET_DIR = "/data/organica-ai/NIS_Protocol/models/bitnet/models/bitnet"
cfg_path = Path(BITNET_DIR) / "config.json"

cfg = json.load(open(cfg_path))
print("Before:", {k: cfg.get(k) for k in ['model_type','architectures','auto_map']})

# Remove auto_map — use native transformers BitNet
cfg.pop("auto_map", None)
cfg["architectures"] = ["BitNetForCausalLM"]
cfg["model_type"] = "bitnet"

# Write back
with open(cfg_path, "w") as f:
    json.dump(cfg, f, indent=2)
print("After: removed auto_map, set architectures=['BitNetForCausalLM']")

# Verify transformers has native BitNet support
from transformers import AutoConfig, AutoModelForCausalLM, AutoTokenizer
import transformers
print(f"\ntransformers version: {transformers.__version__}")

# Test config loads
try:
    config = AutoConfig.from_pretrained(BITNET_DIR, trust_remote_code=False, local_files_only=True)
    print(f"Config loaded: {config.__class__.__name__}")
except Exception as e:
    print(f"Config load error: {e}")
    # Try with trust_remote_code
    try:
        config = AutoConfig.from_pretrained(BITNET_DIR, trust_remote_code=True)
        print(f"Config loaded (remote_code): {config.__class__.__name__}")
    except Exception as e2:
        print(f"Still failed: {e2}")

# Load tokenizer
print("\nLoading tokenizer...")
tok = AutoTokenizer.from_pretrained(
    BITNET_DIR, local_files_only=True, use_fast=True,
    trust_remote_code=False
)
if tok.pad_token is None:
    tok.pad_token = tok.eos_token
print(f"Tokenizer OK: vocab={tok.vocab_size}")

# Load model
print("\nLoading BitNetForCausalLM (this may take 30-60s for 4.8GB)...")
import time
t0 = time.time()
model = AutoModelForCausalLM.from_pretrained(
    BITNET_DIR,
    torch_dtype=torch.bfloat16,
    device_map="auto",
    trust_remote_code=False,
    local_files_only=True,
    low_cpu_mem_usage=True,
)
model.eval()
elapsed = time.time() - t0
n_params = sum(p.numel() for p in model.parameters()) / 1e9
print(f"Model loaded in {elapsed:.1f}s | {n_params:.2f}B params")
print(f"Architecture: {model.__class__.__name__}")
device_map = getattr(model, 'hf_device_map', 'N/A')
print(f"Device map: {device_map}")

# Inference test
print("\nRunning inference test...")
prompt = "The xArm pick-and-place servo positions:"
inputs = tok(prompt, return_tensors="pt").to(next(model.parameters()).device)
with torch.no_grad():
    out = model.generate(
        **inputs, max_new_tokens=50, do_sample=False,
        pad_token_id=tok.eos_token_id, temperature=1.0
    )
response = tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
print(f"Prompt:   {prompt}")
print(f"Response: {response}")
print("\nSUCCESS — microsoft/bitnet-b1.58-2B-4T fully operational on H100")
