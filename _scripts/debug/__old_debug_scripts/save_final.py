"""Save all fixed files to overlay for git."""
import paramiko, time, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10)
sftp = ssh.open_sftp()

files = [
    '/opt/neurolinux/neurolinux_agent.py',
    '/opt/neurolinux/camera_service.py',
    '/opt/neurolinux/offline_llm.py',
]

for remote in files:
    with sftp.open(remote, 'r') as f:
        content = f.read().decode('utf-8', errors='replace')
    local = OVERLAY / pathlib.Path(remote).name
    local.write_text(content, encoding='utf-8')
    print(f"Saved {remote} → {local.name} ({len(content)} chars)")

sftp.close()
ssh.close()
print("\nAll files saved ✓")
