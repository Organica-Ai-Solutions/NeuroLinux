import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# Check why camera service is down
print("=== Camera service status ===")
print(sh("systemctl is-active neurolinux-camera"))
print(sh("sudo journalctl -u neurolinux-camera --no-pager -n 15 2>/dev/null"))

# Check what's actually running on 8009
print("\n=== Port 8009 ===")
print(sh("ss -tlnp | grep 8009 || echo 'nothing on 8009'"))

# Check if camera pipeline crashes on startup
print("\n=== Camera pipeline test run ===")
out = sh("cd /opt/neurolinux && timeout 6 /opt/neurolinux/venv/bin/python3 camera_cosmos_pipeline.py 2>&1 | tail -20", t=12)
print(out[:1000])

ssh.close()
