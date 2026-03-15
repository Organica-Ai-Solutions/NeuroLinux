import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

cmd = """
echo '=== SERVICE STATUS ==='
systemctl is-active neurolinux-core neurolinux-camera neurohub-ui redis-server

echo ''
echo '=== PORTS ==='
ss -tlnp 2>/dev/null | grep -E 'LISTEN'

echo ''
echo '=== RECENT neurolinux-core LOGS ==='
journalctl -u neurolinux-core -n 20 --no-pager 2>/dev/null

echo ''
echo '=== RECENT neurolinux-camera LOGS ==='
journalctl -u neurolinux-camera -n 15 --no-pager 2>/dev/null
"""

_, stdout, stderr = ssh.exec_command(cmd)
output = stdout.read().decode('utf-8', errors='replace')
print(output[:3000])
ssh.close()
