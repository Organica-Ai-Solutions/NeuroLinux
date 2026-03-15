import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# The camera pipeline process is stuck (libcamera timeout). Restart it cleanly.
print("=== Restarting camera service ===")
print(sh("sudo systemctl restart neurolinux-camera 2>&1"))
time.sleep(8)

print("Status:", sh("systemctl is-active neurolinux-camera"))
print("Port 8009:", sh("ss -tlnp | grep 8009 | head -1"))

# Test proxy
for ep in ['/snapshot', '/stream', '/health']:
    r = sh("curl -s -o /dev/null -w '%%{http_code}' --max-time 5 http://127.0.0.1:8009%s" % ep)
    print("proxy %s: %s" % (ep, r))

# Test agent snapshot
time.sleep(2)
r = sh("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
try:
    d = json.loads(r)
    has = bool(d.get('image_base64'))
    print("\nAgent snapshot.json: ok=%s has_image=%s" % (d.get('ok'), has))
except:
    print("\nAgent snapshot.json:", r[:150])

# Check camera pipeline for the cosmos loop interval - it's hammering NIS every 2s
# causing 429 rate limits. Fix: increase interval to 30s
print("\n=== camera_cosmos_pipeline.py COSMOS_INTERVAL ===")
print(sh("grep -n 'COSMOS_INTERVAL\\|INTERVAL' /opt/neurolinux/camera_cosmos_pipeline.py | head -10"))

ssh.close()
print("\nDone")
