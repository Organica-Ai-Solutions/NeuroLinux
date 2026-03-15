"""Pull final agent from Pi and save to overlay for Git commit."""
import paramiko, time, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def pull(remote, local):
    with sftp.open(remote, 'r') as f:
        content = f.read().decode('utf-8', errors='replace')
    pathlib.Path(local).write_text(content, encoding='utf-8')
    print(f"Pulled {remote} → {local} ({len(content)} chars)")
    return content

# Pull updated files
pull('/opt/neurolinux/neurolinux_agent.py', OVERLAY / 'neurolinux_agent.py')
pull('/opt/neurolinux/offline_llm.py', OVERLAY / 'offline_llm.py')

sftp.close()
ssh.close()
print("\nAll files saved to overlay ✓")
