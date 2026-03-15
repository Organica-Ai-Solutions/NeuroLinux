import paramiko, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    html = f.read().decode('utf-8', errors='replace')
sftp.close()
ssh.close()

# Save locally
pathlib.Path(r"C:\Users\DiegoTorres\Desktop\current_index.html").write_text(html, encoding='utf-8')
print(f"Saved: {len(html)} chars")
