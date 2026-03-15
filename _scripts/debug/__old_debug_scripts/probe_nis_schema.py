import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

NIS = "http://192.168.1.160:8000"

# Get the OpenAPI schema for cosmos/reason to see what fields it expects
print("=== cosmos/reason schema ===")
r = curl("curl -s --max-time 5 %s/openapi.json" % NIS)
try:
    spec = json.loads(r)
    path = spec['paths'].get('/cosmos/reason', {})
    print(json.dumps(path, indent=2)[:1500])
except Exception as e:
    print("Error:", e, r[:200])

# Try different payloads
print("\n=== Try minimal payload ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"task\":\"describe scene\"}' %s/cosmos/reason" % NIS)
print("task only:", r[:200])

print("\n=== Try with frame_data ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"task\":\"describe\",\"frame_data\":\"test\"}' %s/cosmos/reason" % NIS)
print("frame_data:", r[:200])

print("\n=== Try cookoff/robot-plan schema ===")
r = curl("curl -s --max-time 5 %s/openapi.json" % NIS)
try:
    spec = json.loads(r)
    path = spec['paths'].get('/cookoff/robot-plan', {})
    print(json.dumps(path, indent=2)[:1000])
except:
    pass

print("\n=== Try vision/analyze schema ===")
r = curl("curl -s --max-time 5 %s/openapi.json" % NIS)
try:
    spec = json.loads(r)
    path = spec['paths'].get('/vision/analyze', {})
    print(json.dumps(path, indent=2)[:1000])
except:
    pass

# Check camera proxy endpoints
print("\n=== Camera proxy endpoints ===")
for ep in ['/stream', '/snapshot', '/snapshot.jpg', '/frame', '/frame.jpg', '/mjpeg', '/video']:
    r = curl("curl -s -o /dev/null -w '%%{http_code}' --max-time 3 http://127.0.0.1:8009%s" % ep)
    print("  %s -> %s" % (ep, r.strip()))

# Check camera_cosmos_pipeline.py routes
print("\n=== camera_cosmos_pipeline.py routes ===")
r = curl("grep -n 'route\\|@app\\|def ' /opt/neurolinux/camera_cosmos_pipeline.py 2>/dev/null | head -40")
print(r[:800])

ssh.close()
print("\nDone")
