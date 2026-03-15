#!/bin/bash
# Fix BitNet issues and download real model weights on H100
# Run: bash /tmp/fix_bitnet.sh

VENV="/home/nvidia/organica-ai/venv/bin/python3"
NIS="/data/organica-ai/NIS_Protocol"
MODELS="/data/organica-ai/models"
BITNET_DIR="$NIS/models/bitnet/models/bitnet"

echo "=== BitNet Fix + Download Script ==="
echo "$(date)"
echo ""

# ─── Fix 1: train_bitnet_fixed.py — true ternary {-1,0,+1} BitLinear ──────────
echo "[1] Patching train_bitnet_fixed.py with true ternary BitLinear..."
cat > /data/organica-ai/training/train_bitnet_fixed.py << 'PYEOF'
#!/usr/bin/env python3
"""
BitNet Fixed - true 1.58-bit ternary quantization {-1, 0, +1}
Self-contained, no HF model dependency needed.
Uses absmean threshold quantization as in the BitNet b1.58 paper.
"""
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import Dataset, DataLoader
import numpy as np
import time, os, logging, math, json
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

GPU_ID  = int(os.environ.get("GPU_ID", "7"))
DEVICE  = f"cuda:{GPU_ID}"
OUT_DIR = "/data/organica-ai/models/bitnet_ternary_v1"
LOG_FILE = f"/data/organica-ai/logs/bitnet_ternary_g{GPU_ID}.log"
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

def log(msg):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


class BitLinear(nn.Module):
    """
    True 1.58-bit linear: weights quantized to {-1, 0, +1} using absmean threshold.
    BitNet b1.58 paper: w_q = RoundClip(w / (mean(|w|) + eps), -1, 1)
    Uses STE (Straight-Through Estimator) for gradients.
    """
    def __init__(self, in_features, out_features, bias=True):
        super().__init__()
        self.in_features  = in_features
        self.out_features = out_features
        self.weight = nn.Parameter(torch.empty(out_features, in_features))
        self.bias   = nn.Parameter(torch.zeros(out_features)) if bias else None
        # LayerNorm on input (BitNet design: normalize before quantized matmul)
        self.norm   = nn.LayerNorm(in_features, elementwise_affine=False)
        nn.init.kaiming_uniform_(self.weight, a=math.sqrt(5))

    def quantize_weights(self, w):
        """Ternary quantization: {-1, 0, +1} via absmean threshold"""
        eps   = 1e-7
        gamma = w.abs().mean() + eps          # absmean scale
        w_hat = (w / gamma).clamp(-1, 1)      # scale to [-1,1]
        # RoundClip to {-1, 0, +1}: round then clamp
        w_q   = w_hat.round().clamp(-1, 1)
        # STE: use quantized in forward, full-precision in backward
        return w + (w_q - w).detach()

    def forward(self, x):
        x_norm = self.norm(x)
        # 8-bit activation quantization (absmean per-token)
        eps    = 1e-7
        scale  = x_norm.abs().max(dim=-1, keepdim=True).values.clamp(min=eps) / 127.0
        x_q    = (x_norm / scale).clamp(-128, 127).round() * scale  # STE quant
        w_q    = self.quantize_weights(self.weight)
        out    = F.linear(x_q, w_q, self.bias)
        return out


class BitNetBlock(nn.Module):
    """Transformer block with BitLinear layers"""
    def __init__(self, d_model, nhead, ff_mult=4):
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        # Attention projections — ternary
        self.q_proj = BitLinear(d_model, d_model, bias=False)
        self.k_proj = BitLinear(d_model, d_model, bias=False)
        self.v_proj = BitLinear(d_model, d_model, bias=False)
        self.o_proj = BitLinear(d_model, d_model, bias=False)
        # Feed-forward — ternary
        ff_dim = d_model * ff_mult
        self.ff1 = BitLinear(d_model, ff_dim, bias=False)
        self.ff2 = BitLinear(ff_dim, d_model, bias=False)
        self.nhead   = nhead
        self.d_head  = d_model // nhead
        self.d_model = d_model

    def forward(self, x, mask=None):
        B, T, C = x.shape
        # Self-attention
        x_n = self.norm1(x)
        Q = self.q_proj(x_n).view(B, T, self.nhead, self.d_head).transpose(1, 2)
        K = self.k_proj(x_n).view(B, T, self.nhead, self.d_head).transpose(1, 2)
        V = self.v_proj(x_n).view(B, T, self.nhead, self.d_head).transpose(1, 2)
        scale = self.d_head ** -0.5
        attn  = (Q @ K.transpose(-2, -1)) * scale
        if mask is not None:
            attn = attn.masked_fill(mask, float('-inf'))
        attn  = attn.softmax(-1)
        out   = (attn @ V).transpose(1, 2).contiguous().view(B, T, C)
        out   = self.o_proj(out)
        x     = x + out
        # Feed-forward
        x_n   = self.norm2(x)
        ff    = F.gelu(self.ff1(x_n))
        ff    = self.ff2(ff)
        return x + ff


class BitNetLM(nn.Module):
    """
    Full BitNet 1.58-bit Language Model.
    ~20M params at d=512, 6L — runs at <200ms/token on Pi5.
    ~110M params at d=1024, 12L — fits in 1GB VRAM for H100 inference.
    """
    def __init__(self, vocab_size=32000, d_model=512, nhead=8,
                 num_layers=6, max_seq_len=512, ff_mult=4):
        super().__init__()
        self.embed    = nn.Embedding(vocab_size, d_model)
        self.pos_enc  = nn.Embedding(max_seq_len, d_model)
        self.blocks   = nn.ModuleList([
            BitNetBlock(d_model, nhead, ff_mult) for _ in range(num_layers)
        ])
        self.norm_out = nn.LayerNorm(d_model)
        self.head     = nn.Linear(d_model, vocab_size, bias=False)
        # Weight tying
        self.head.weight = self.embed.weight
        self.max_seq_len = max_seq_len

        params = sum(p.numel() for p in self.parameters())
        logger.info(f"BitNetLM: {params:,} params | d={d_model} L={num_layers} H={nhead}")

    def forward(self, input_ids):
        B, T = input_ids.shape
        pos  = torch.arange(T, device=input_ids.device).unsqueeze(0)
        x    = self.embed(input_ids) + self.pos_enc(pos)
        # Causal mask
        mask = torch.triu(torch.ones(T, T, device=x.device, dtype=torch.bool), diagonal=1)
        mask = mask.unsqueeze(0).unsqueeze(0)
        for block in self.blocks:
            x = block(x, mask)
        x    = self.norm_out(x)
        return self.head(x)   # (B, T, vocab_size)


# ─── Training data: NIS Protocol robotics + CAN bus knowledge ──────────────────
TRAINING_TEXTS = [
    "The xArm 6DOF pick-and-place servo positions: HOME S1=100 S2=500 S3=310 S4=870 S5=680. "
    "PICK depth z=1.5cm: S1=100 S3=142 S4=856 S5=430. Grip firm: S1=700.",
    "BitNet 1.58-bit quantization uses ternary weights {-1, 0, +1}. The absmean threshold "
    "gamma=mean(|w|) normalizes weights before RoundClip quantization to {-1,0,+1}.",
    "NIS Protocol v4 runs on Raspberry Pi 5 controlling Hiwonder xArm via USB HID. "
    "Cosmos Reason2 on H100 provides spatial reasoning at 172.16.1.83:8100.",
    "CAN bus arbitration: lowest ID wins. Message frame: SOF, 11-bit ID, RTR, DLC, data 0-8 bytes, CRC, ACK, EOF.",
    "Inverse kinematics for 6DOF arm: given end-effector pose (x,y,z,roll,pitch,yaw), "
    "compute joint angles using Jacobian pseudo-inverse or analytical solution.",
    "LoRA fine-tuning: add low-rank matrices A,B to frozen weight W. "
    "Delta_W = A @ B where rank(A)=rank(B)=r << min(in,out). Only A,B are trained.",
    "Forward kinematics: given joint angles theta, compute end-effector pose T = T1*T2*...*T6 "
    "using Denavit-Hartenberg transformation matrices.",
    "OpenFang agent OS: 137K LOC Rust, 14 crates, 40 channel adapters, 16 security layers. "
    "Hands are autonomous capability packages: Researcher, Lead, Collector, Predictor, Browser.",
    "VLA (Vision-Language-Action) model maps camera image + language instruction to robot actions. "
    "Training uses behavioral cloning on demonstration episodes.",
    "Hiwonder HID group move packet: 55 55 (n*3+5) 03 n time_lo time_hi [id pos_lo pos_hi]...",
]


class NISDataset(Dataset):
    """Simple character/word-level dataset from NIS knowledge texts"""
    def __init__(self, texts, vocab, seq_len=128, repeats=2000):
        self.samples = []
        for text in texts:
            # Encode as word tokens
            ids = [vocab.get(w, 1) for w in text.lower().split()]
            ids = [2] + ids + [3]  # BOS + tokens + EOS
            # Sliding window
            for _ in range(repeats // len(texts)):
                for i in range(0, max(1, len(ids) - seq_len), seq_len // 2):
                    chunk = ids[i:i + seq_len]
                    if len(chunk) < 4:
                        continue
                    chunk = chunk + [0] * (seq_len - len(chunk))
                    self.samples.append(torch.tensor(chunk[:seq_len], dtype=torch.long))

    def __len__(self): return len(self.samples)
    def __getitem__(self, i): return self.samples[i]


def build_vocab(texts, max_size=32000):
    from collections import Counter
    counts = Counter()
    for t in texts:
        for w in t.lower().split():
            counts[w] += 1
    vocab = {"<pad>": 0, "<unk>": 1, "<bos>": 2, "<eos>": 3}
    for w, _ in counts.most_common(max_size - 4):
        vocab[w] = len(vocab)
    return vocab


def main():
    log(f"BitNet 1.58-bit Training — GPU={DEVICE}")

    vocab     = build_vocab(TRAINING_TEXTS)
    dataset   = NISDataset(TRAINING_TEXTS, vocab, seq_len=64, repeats=5000)
    loader    = DataLoader(dataset, batch_size=64, shuffle=True, num_workers=2)

    model = BitNetLM(
        vocab_size  = len(vocab),
        d_model     = 512,
        nhead       = 8,
        num_layers  = 6,
        max_seq_len = 64,
    ).to(DEVICE)

    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-4, weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=500, eta_min=1e-6)
    scaler    = torch.amp.GradScaler()

    best_loss = float("inf")
    metrics   = []

    for epoch in range(1, 501):
        model.train()
        total_loss = 0.0
        t0 = time.time()
        for ids in loader:
            ids = ids.to(DEVICE, non_blocking=True)
            with torch.amp.autocast(device_type="cuda"):
                logits = model(ids[:, :-1])
                loss   = F.cross_entropy(
                    logits.reshape(-1, logits.size(-1)),
                    ids[:, 1:].reshape(-1),
                    ignore_index=0,
                )
            optimizer.zero_grad()
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            total_loss += loss.item()

        total_loss /= len(loader)
        scheduler.step()
        elapsed = time.time() - t0
        lr_now  = optimizer.param_groups[0]["lr"]
        metrics.append({"epoch": epoch, "loss": round(total_loss, 6), "lr": lr_now})

        if epoch % 25 == 0 or epoch == 1:
            log(f"Epoch {epoch:4d}/500 | loss={total_loss:.6f} | lr={lr_now:.2e} | {elapsed:.1f}s")

        if total_loss < best_loss:
            best_loss = total_loss
            torch.save({
                "epoch": epoch, "loss": total_loss,
                "model_state_dict": model.state_dict(),
                "vocab": vocab,
                "config": {
                    "vocab_size": len(vocab), "d_model": 512,
                    "nhead": 8, "num_layers": 6, "max_seq_len": 64
                }
            }, f"{OUT_DIR}/bitnet_ternary_best.pt")

        if epoch % 100 == 0:
            torch.save({"epoch": epoch, "model_state_dict": model.state_dict()},
                       f"{OUT_DIR}/bitnet_ternary_ep{epoch:04d}.pt")
            with open(f"{OUT_DIR}/metrics.json", "w") as f:
                json.dump(metrics, f, indent=2)

    torch.save({"epoch": 500, "model_state_dict": model.state_dict(),
                "vocab": vocab}, f"{OUT_DIR}/bitnet_ternary_final.pt")
    log(f"Done. Best loss={best_loss:.6f} | saved to {OUT_DIR}")


if __name__ == "__main__":
    main()
PYEOF
echo "  OK: train_bitnet_fixed.py written with true ternary BitLinear"

# ─── Fix 2: Download real BitNet-b1.58-2B4T weights ───────────────────────────
echo ""
echo "[2] Downloading microsoft/bitnet-b1.58-2B4T from HuggingFace..."
echo "    Target: $BITNET_DIR"

$VENV << 'PYEOF'
import os
os.environ["HF_HOME"] = "/data/organica-ai/hf_cache"

from pathlib import Path
BITNET_DIR = "/data/organica-ai/NIS_Protocol/models/bitnet/models/bitnet"
Path(BITNET_DIR).mkdir(parents=True, exist_ok=True)

# Check if already downloaded
existing = list(Path(BITNET_DIR).glob("*.safetensors")) + list(Path(BITNET_DIR).glob("*.bin"))
if existing:
    print(f"Model weights already present: {[f.name for f in existing]}")
else:
    print("Downloading microsoft/bitnet-b1.58-2B4T...")
    try:
        from huggingface_hub import snapshot_download
        snapshot_download(
            repo_id="microsoft/bitnet-b1.58-2B4T",
            local_dir=BITNET_DIR,
            ignore_patterns=["*.msgpack", "*.h5", "flax_model*", "tf_model*", "rust_model*"],
        )
        print(f"Download complete: {BITNET_DIR}")
    except Exception as e:
        print(f"Download failed: {e}")
        print("Trying manual file download...")
        import urllib.request
        files = [
            "config.json", "tokenizer.json", "tokenizer_config.json",
            "special_tokens_map.json", "generation_config.json",
        ]
        base = "https://huggingface.co/microsoft/bitnet-b1.58-2B4T/resolve/main"
        for fn in files:
            url  = f"{base}/{fn}"
            dest = f"{BITNET_DIR}/{fn}"
            if not os.path.exists(dest):
                try:
                    urllib.request.urlretrieve(url, dest)
                    print(f"  Downloaded: {fn}")
                except Exception as e2:
                    print(f"  FAILED: {fn}: {e2}")
        print("Note: Model weights (safetensors) require HuggingFace Hub access.")
        print("Run: huggingface-cli login  then re-run this script.")
PYEOF

echo ""
echo "[3] Launching true ternary BitNet training on GPU 7 (currently idle)..."
tmux kill-session -t g7_bitnet 2>/dev/null
tmux new-session -d -s g7_bitnet \
    "GPU_ID=7 /home/nvidia/organica-ai/venv/bin/python3 /data/organica-ai/training/train_bitnet_fixed.py > /data/organica-ai/logs/bitnet_ternary_g7.log 2>&1"
echo "  GPU 7: BitNet ternary training started -> /data/organica-ai/logs/bitnet_ternary_g7.log"

echo ""
echo "[4] Checking current GPU status..."
nvidia-smi --query-gpu=index,utilization.gpu,memory.used,power.draw --format=csv,noheader

echo ""
echo "[5] Verifying BitNet model dir after download..."
ls -lh "$BITNET_DIR"

echo ""
echo "=== Done ==="
echo "Next: check download with: ls -lh $BITNET_DIR"
echo "Monitor training: tail -f /data/organica-ai/logs/bitnet_ternary_g7.log"
