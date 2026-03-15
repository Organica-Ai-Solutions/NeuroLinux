"""Fix missing YOLO deps: pyyaml, ultralytics-thop, then download yolov8n.pt."""
import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=20, allow_agent=False, look_for_keys=False)

def run(cmd, t=120):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

PIP = "/opt/neurolinux/venv/bin/pip"
PY  = "/opt/neurolinux/venv/bin/python3"

print("[1] Installing missing deps...")
out = run(f"{PIP} install pyyaml ultralytics-thop 2>&1 | tail -4")
print(f"  {out}")

print("\n[2] Verify ultralytics imports...")
out = run(f'{PY} -c "import ultralytics; print(ultralytics.__version__)" 2>&1')
print(f"  {out}")

print("\n[3] Download yolov8n.pt...")
out = run(f'{PY} -c "from ultralytics import YOLO; m=YOLO(\'yolov8n.pt\'); '
          f'import shutil,os; '
          f'src=os.path.expanduser(\'~/.config/Ultralytics/yolov8n.pt\'); '
          f'os.makedirs(\'/opt/neurolinux\', exist_ok=True); '
          f'[shutil.copy(s, \'/opt/neurolinux/yolov8n.pt\') for s in [src] if os.path.exists(s)]; '
          f'print(\'classes:\', len(m.names))" 2>&1 | tail -8', t=120)
print(f"  {out}")

print("\n[4] Check weight file location...")
print(run("find /opt/neurolinux /root /home -name 'yolov8n.pt' 2>/dev/null"))

print("\n[5] Quick inference test...")
out = run(f'{PY} -c "from ultralytics import YOLO; import numpy as np; '
          f'm=YOLO(\'/opt/neurolinux/yolov8n.pt\'); '
          f'fake=np.zeros((480,640,3),dtype=np.uint8); '
          f'r=m(fake,verbose=False); '
          f'print(\'YOLO_OK boxes:\', len(r[0].boxes))" 2>&1', t=60)
print(f"  {out}")

c.close()
