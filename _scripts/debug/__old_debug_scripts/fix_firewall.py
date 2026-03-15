import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

cmd = """
echo '=== UFW STATUS ==='
sudo ufw status 2>/dev/null || echo 'ufw not installed'

echo ''
echo '=== IPTABLES ==='
sudo iptables -L INPUT -n --line-numbers 2>/dev/null | head -20

echo ''
echo '=== OPEN FIREWALL PORTS ==='
sudo ufw allow 8080/tcp 2>/dev/null && echo 'Opened 8080'
sudo ufw allow 8009/tcp 2>/dev/null && echo 'Opened 8009'
sudo ufw allow 8001/tcp 2>/dev/null && echo 'Opened 8001'

echo ''
echo '=== TEST LOCAL CURL ==='
curl -s http://127.0.0.1:8080/health 2>/dev/null || echo 'Local curl failed'
"""

_, stdout, _ = ssh.exec_command(cmd)
print(stdout.read().decode('utf-8', errors='replace'))

# Also try iptables approach to allow all from local subnet
cmd2 = """
sudo iptables -I INPUT -s 192.168.1.0/24 -j ACCEPT 2>/dev/null && echo 'iptables: local subnet allowed'
"""
_, stdout2, _ = ssh.exec_command(cmd2)
print(stdout2.read().decode())

ssh.close()
