import paramiko, sys

PI   = '192.168.1.163'
USER = 'neurolinux'
PASS = 'neurolinux'
SRC  = r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\static\index.html'
DST  = '/opt/neurolinux/static/index.html'

try:
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(PI, username=USER, password=PASS, timeout=10)
    print(f"Connected to {PI}")

    sftp = ssh.open_sftp()
    sftp.put(SRC, DST)
    sftp.close()
    print("index.html deployed")

    _, out, err = ssh.exec_command('sudo systemctl restart neurolinux-agent')
    out.channel.recv_exit_status()
    print("Agent restarted")

    import time; time.sleep(3)

    _, out, err = ssh.exec_command('curl -s http://localhost:8085/health')
    health = out.read().decode().strip()
    print("Health:", health[:200])

    ssh.close()
    print("DEPLOY OK")
except Exception as e:
    print("DEPLOY FAILED:", e)
    sys.exit(1)
