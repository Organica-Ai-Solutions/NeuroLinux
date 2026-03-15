import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

# Kill background panel (no TTY)
ssh.exec_command('pkill -f neurolinux-panel.py 2>/dev/null')
time.sleep(1)

# Launch in lxterminal on the Pi desktop with DISPLAY=:0
cmd = 'DISPLAY=:0 XAUTHORITY=/home/pi/.Xauthority lxterminal --title="NeuroLinux Panel" --geometry=100x40 -e "/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux-panel.py" &'
ssh.exec_command(cmd)
time.sleep(3)

# Verify
_, stdout, _ = ssh.exec_command('pgrep -fl neurolinux-panel')
procs = stdout.read().decode().strip()
print('Panel processes:', procs if procs else 'none')

# Also check services status
_, stdout2, _ = ssh.exec_command('systemctl is-active neurolinux-core neurolinux-camera neurohub-ui redis-server')
print('Services:', stdout2.read().decode().strip().split('\n'))

# Check camera pipeline port
_, stdout3, _ = ssh.exec_command('ss -tlnp | grep -E "8009|8080|3000|6379"')
print('Listening ports:')
print(stdout3.read().decode())

ssh.close()
