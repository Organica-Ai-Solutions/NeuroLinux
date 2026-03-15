import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip(), stderr.read().decode().strip()

# Camera service logs
print("=== neurolinux-camera logs ===")
out, _ = sh("sudo journalctl -u neurolinux-camera --no-pager -n 20 2>/dev/null")
for l in out.split('\n')[-15:]:
    print(" ", l[-130:])

# Camera service unit file
print("\n=== neurolinux-camera unit ===")
out, _ = sh("cat /etc/systemd/system/neurolinux-camera.service 2>/dev/null || systemctl cat neurolinux-camera 2>/dev/null | head -20")
print(out[:500])

# Check camera_cosmos_pipeline.py for errors
print("\n=== camera_cosmos_pipeline.py imports/startup ===")
out, _ = sh("head -60 /opt/neurolinux/camera_cosmos_pipeline.py")
print(out[:1000])

# Try running it manually to see error
print("\n=== Manual run test ===")
out, err = sh("cd /opt/neurolinux && timeout 3 /opt/neurolinux/venv/bin/python3 camera_cosmos_pipeline.py 2>&1 | head -20", t=8)
print(out[:500])
print(err[:200])

# Check camera_service.py capture_jpeg
print("\n=== camera_service.py capture_jpeg ===")
out, _ = sh("grep -n -A 20 'def capture_jpeg' /opt/neurolinux/camera_service.py")
print(out[:600])

ssh.close()
