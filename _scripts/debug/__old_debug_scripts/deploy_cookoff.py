import paramiko, sys, pathlib, time, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

overlay = pathlib.Path(r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux')

# 1. Deploy cosmos_cookoff.py (NEW)
data = open(str(overlay / 'cosmos_cookoff.py'), 'r', encoding='utf-8').read()
with sftp.file('/opt/neurolinux/cosmos_cookoff.py', 'w') as f:
    f.write(data)
print('Deployed cosmos_cookoff.py: %d bytes' % len(data))

# 2. Deploy agent
data = open(str(overlay / 'neurolinux_agent.py'), 'r', encoding='utf-8').read()
with sftp.file('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(data)
print('Deployed neurolinux_agent.py: %d bytes' % len(data))

# 3. Deploy dashboard
data = open(str(overlay / 'static' / 'index.html'), 'r', encoding='utf-8').read()
with sftp.file('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(data)
print('Deployed index.html: %d bytes' % len(data))

# 4. Restart agent
print('\nRestarting agent...')
stdin, stdout, stderr = ssh.exec_command('sudo systemctl restart neurolinux-agent')
stdout.read(); stderr.read()
print('Waiting 8s for startup...')
time.sleep(8)

# 5. Verify health
def curl(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

print('\n=== Verification ===')
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/health")
try:
    d = json.loads(r)
    print('Health: OK v=%s skills=%s' % (d.get('version'), d.get('skills_loaded')))
except:
    print('Health: EMPTY (agent may need more time)')

# 6. Check cookoff status
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/cookoff/status")
try:
    d = json.loads(r)
    print('Cookoff status: mode=%s initialized=%s' % (d.get('mode'), d.get('initialized')))
    print('  agent_active=%s live_active=%s video_frames=%s' % (d.get('agent_active'), d.get('live_active'), d.get('video_frames')))
except:
    print('Cookoff: %s' % r[:200])

# 7. Check agent logs
r = curl("sudo journalctl -u neurolinux-agent --no-pager -n 15")
lines = r.strip().split('\n')
for l in lines[-8:]:
    print('  LOG: %s' % l[-120:])

ssh.close()
print('\nDone')
