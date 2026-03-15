"""Restart Cosmos Predict2 on H100 via SSH tunnel."""
import subprocess

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
    return (r.stdout + r.stderr).strip()

# SSH to H100 and restart predict2 service
KEY = r"C:\Users\DiegoTorres\.brev\brev.pem"

def h100(cmd, t=20):
    r = subprocess.run(
        f'ssh -i "{KEY}" -o StrictHostKeyChecking=no -o ConnectTimeout=10 awesome-gpu-name "{cmd}"',
        shell=True, capture_output=True, text=True, timeout=t)
    return (r.stdout + r.stderr).strip()

print("=== H100 Predict2 status ===")
print(h100("ps aux | grep predict2 | grep -v grep | head -5"))
print()
print("=== Restarting Predict2 ===")
print(h100("pkill -f predict2 2>/dev/null; sleep 2; echo killed"))
print(h100("cd ~/organica-ai && nohup ~/organica-ai/venv/bin/python3 cosmos_predict2_server.py >> /tmp/predict2.log 2>&1 & sleep 3 && echo started"))
print()
print("=== Predict2 health ===")
import time, urllib.request, json
time.sleep(5)
for attempt in range(6):
    try:
        r = urllib.request.urlopen("http://192.168.1.160:8102/health", timeout=5)
        d = json.loads(r.read())
        print(f"  :8102 Predict2: OK {d}")
        break
    except Exception as e:
        print(f"  [{attempt+1}] :8102: {str(e)[:60]}")
        time.sleep(5)
