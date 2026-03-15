#!/usr/bin/env python3
"""Patch train_bitnet_fixed.py on H100 to fix NaN loss (lower LR + init fix + eps guard)"""
import re

path = "/data/organica-ai/training/train_bitnet_fixed.py"
with open(path) as f:
    src = f.read()

# Fix 1: lower LR from 3e-4 to 1e-4
src = src.replace("lr=3e-4,", "lr=1e-4,")

# Fix 2: better weight init (smaller scale prevents NaN from sign() on large weights)
src = src.replace(
    "nn.init.kaiming_uniform_(self.weight, a=math.sqrt(5))",
    "nn.init.normal_(self.weight, mean=0.0, std=0.02)  # small init prevents NaN"
)

# Fix 3: add eps guard in quantize_weights to prevent NaN when gamma~0
old_quant = '''    def quantize_weights(self, w):
        """Ternary quantization: {-1, 0, +1} via absmean threshold"""
        eps   = 1e-7
        gamma = w.abs().mean() + eps          # absmean scale
        w_hat = (w / gamma).clamp(-1, 1)      # scale to [-1,1]
        # RoundClip to {-1, 0, +1}: round then clamp
        w_q   = w_hat.round().clamp(-1, 1)
        # STE: use quantized in forward, full-precision in backward
        return w + (w_q - w).detach()'''

new_quant = '''    def quantize_weights(self, w):
        """Ternary quantization: {-1, 0, +1} via absmean threshold"""
        # Clamp weights to prevent NaN from exploding activations
        w     = w.clamp(-10, 10)
        eps   = 1e-5
        gamma = w.abs().mean().clamp(min=eps)  # absmean scale, guarded
        w_hat = (w / gamma).clamp(-1, 1)       # scale to [-1,1]
        # RoundClip to {-1, 0, +1}: round then clamp
        w_q   = w_hat.round().clamp(-1, 1)
        # STE: use quantized in forward, full-precision in backward
        return w + (w_q - w).detach()'''

src = src.replace(old_quant, new_quant)

# Fix 4: skip NaN batches in training loop
old_train = "            optimizer.zero_grad()\n            scaler.scale(loss).backward()"
new_train = """            if not torch.isfinite(loss):
                optimizer.zero_grad()
                continue
            optimizer.zero_grad()
            scaler.scale(loss).backward()"""
src = src.replace(old_train, new_train)

with open(path, "w") as f:
    f.write(src)

print("Patched train_bitnet_fixed.py:")
print("  - LR: 3e-4 -> 1e-4")
print("  - Weight init: kaiming -> normal(0, 0.02)")
print("  - Quantize: added weight clamp + eps guard")
print("  - Training loop: skip NaN batches")
