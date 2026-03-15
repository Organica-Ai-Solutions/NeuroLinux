import json
from pathlib import Path
d = Path('/data/organica-ai/NIS_Protocol/models/bitnet/models/bitnet')
for f in sorted(d.iterdir()):
    if f.is_file():
        print(f'{f.name}: {f.stat().st_size/1e6:.1f}MB')
cfg = json.load(open(d / 'config.json'))
for k in ['model_type','architectures','hidden_size','num_hidden_layers','vocab_size','num_attention_heads']:
    print(f'{k}: {cfg.get(k)}')
