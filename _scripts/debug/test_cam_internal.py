"""Test camera internal call from Pi and diagnose camera→Cosmos pipeline."""
import subprocess, json

# Run on Pi via SSH
script = """
import requests, sys

# Test 1: internal localhost call
try:
    r = requests.get('http://localhost:8085/camera/snapshot', timeout=4)
    d = r.json()
    img = d.get('image_base64','')
    print(f"INTERNAL len={len(img)} source={d.get('source','?')}")
except Exception as e:
    print(f"INTERNAL ERROR: {e}")

# Test 2: does /demo/run pass image to H100?
try:
    r2 = requests.post('http://localhost:8000/demo/run',
        json={'task':'pick up the red cube','execute_arm':False,'simulation':True},
        timeout=60)
    d2 = r2.json()
    print(f"demo/run camera_used={d2.get('camera_used')} plan={d2.get('plan_source')} h100_steps={len(d2.get('h100_reasoning',[]))}")
    reasoning = d2.get('reasoning','')
    print(f"reasoning[:200]={reasoning[:200]}")
except Exception as e:
    print(f"demo/run ERROR: {e}")
"""

result = subprocess.run(
    ['ssh', 'neurolinux@192.168.1.163', f'python3 -c {repr(script)}'],
    capture_output=True, text=True, timeout=90
)
print(result.stdout)
if result.stderr:
    print("STDERR:", result.stderr[:400])
