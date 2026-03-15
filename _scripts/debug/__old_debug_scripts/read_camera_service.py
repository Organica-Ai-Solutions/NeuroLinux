import paramiko, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
def sh(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode()
print(sh("cat /opt/neurolinux/camera_service.py"))
ssh.close()
