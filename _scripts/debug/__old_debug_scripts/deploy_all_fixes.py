import paramiko, sys, pathlib, time, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

overlay = pathlib.Path(r'C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux')

files = [
    ('camera_cosmos_pipeline.py', '/opt/neurolinux/camera_cosmos_pipeline.py'),
    ('camera_service.py', '/opt/neurolinux/camera_service.py'),
    ('neurolinux_agent.py', '/opt/neurolinux/neurolinux_agent.py'),
    ('cosmos_cookoff.py', '/opt/neurolinux/cosmos_cookoff.py'),
    ('static/index.html', '/opt/neurolinux/static/index.html'),
]

for local, remote in files:
    data = open(str(overlay / local), 'r', encoding='utf-8').read()
    with sftp.file(remote, 'w') as f:
        f.write(data)
    print('Deployed %s: %d bytes' % (local, len(data)))

# Restart camera service first (with new 30s interval)
def exec_bg(cmd):
    transport = ssh.get_transport()
    chan = transport.open_session()
    chan.exec_command(cmd)
    time.sleep(0.5)
    chan.close()

print('\nRestarting camera service...')
exec_bg('sudo systemctl restart neurolinux-camera')
time.sleep(10)

def sh(cmd, t=10):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print('Camera status:', sh('systemctl is-active neurolinux-camera'))

# Test proxy
for ep in ['/health', '/snapshot', '/stream']:
    r = sh("curl -s -o /dev/null -w '%%{http_code}' --max-time 5 http://127.0.0.1:8009%s" % ep)
    print('  proxy %s: %s' % (ep, r))

# Restart agent
print('\nRestarting agent...')
exec_bg('sudo systemctl restart neurolinux-agent')
time.sleep(8)

print('Agent status:', sh('systemctl is-active neurolinux-agent'))

# Verify
r = sh('curl -s --max-time 5 http://127.0.0.1:8085/health')
try:
    d = json.loads(r)
    print('Health: v=%s skills=%s' % (d.get('version'), d.get('skills_loaded')))
except:
    print('Health:', r[:100])

r = sh('curl -s --max-time 5 http://127.0.0.1:8085/camera/info')
try:
    d = json.loads(r)
    print('Camera: available=%s type=%s last_frame=%s' % (d.get('available'), d.get('type'), d.get('last_frame')))
except:
    print('Camera:', r[:100])

r = sh('curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json')
try:
    d = json.loads(r)
    has = bool(d.get('image_base64'))
    print('Snapshot: ok=%s has_image=%s size=%d' % (d.get('ok'), has, len(d.get('image_base64','')) if has else 0))
except:
    print('Snapshot:', r[:100])

r = sh('curl -s --max-time 5 http://127.0.0.1:8085/system')
try:
    d = json.loads(r)
    print('NIS reachable:', d.get('nis_reachable'))
    print('Docker:', d.get('services',{}).get('docker'))
except:
    print('System:', r[:100])

sftp.close()
ssh.close()
print('\nDone')
