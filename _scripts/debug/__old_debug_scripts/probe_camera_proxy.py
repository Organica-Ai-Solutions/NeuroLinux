import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# Check camera proxy routes
print("=== camera_cosmos_pipeline.py routes ===")
print(sh("grep -n '@app\\.' /opt/neurolinux/camera_cosmos_pipeline.py 2>/dev/null"))

print("\n=== camera_service.py ===")
print(sh("grep -n 'def capture\\|def snapshot\\|proxy\\|8009\\|BASE_URL' /opt/neurolinux/camera_service.py 2>/dev/null | head -30"))

print("\n=== camera_service.py full capture_b64 ===")
print(sh("grep -n -A 15 'def capture_b64' /opt/neurolinux/camera_service.py 2>/dev/null"))

print("\n=== camera proxy status ===")
print(sh("systemctl is-active neurolinux-camera"))
print(sh("ss -tlnp | grep 8009"))

# Test proxy endpoints directly
print("\n=== proxy endpoint test ===")
for ep in ['/stream', '/snapshot', '/snapshot/base64', '/health', '/frame']:
    r = sh("curl -s -o /dev/null -w '%%{http_code}' --max-time 3 http://127.0.0.1:8009%s" % ep)
    print("  8009%s -> %s" % (ep, r))

# Test agent camera endpoints
print("\n=== agent camera endpoints ===")
for ep in ['/camera/stream', '/camera/snapshot', '/camera/info']:
    r = sh("curl -s -o /dev/null -w '%%{http_code}' --max-time 5 http://127.0.0.1:8085%s" % ep)
    print("  8085%s -> %s" % (ep, r))

# Check agent camera snapshot endpoint definition
print("\n=== agent snapshot endpoint ===")
print(sh("grep -n 'snapshot\\|camera' /opt/neurolinux/neurolinux_agent.py | grep '@app\\|async def' | head -20"))

ssh.close()
print("\nDone")
