import paramiko, time, sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Udev rule already set permissions - just remove ExecStartPre from service
SVC = """[Unit]
Description=NeuroLinux Agent Gateway (OpenClaw-style)
After=network.target neurolinux-camera.service
Wants=neurolinux-camera.service

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=always
RestartSec=5
Environment=PYTHONPATH=/opt/neurolinux
Environment=NIS_URL=http://192.168.1.160:8000
StandardOutput=journal
StandardError=journal
SyslogIdentifier=neurolinux-agent

[Install]
WantedBy=multi-user.target
"""

with sftp.open('/tmp/neurolinux-agent.service', 'w') as f:
    f.write(SVC)

print(run("sudo cp /tmp/neurolinux-agent.service /etc/systemd/system/neurolinux-agent.service"))
print(run("sudo systemctl daemon-reload"))
print(run("sudo systemctl reset-failed neurolinux-agent"))
print(run("sudo systemctl start neurolinux-agent"))
time.sleep(8)

status = run("systemctl is-active neurolinux-agent")
print(f"Agent: {status}")
print("Permissions:", run("ls -la /dev/hidraw3"))

if status != 'active':
    print(run("journalctl -u neurolinux-agent --no-pager -n 10 -o cat 2>/dev/null"))

time.sleep(2)
def post(p, b={}):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=d,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

print("\nTesting...")
print("  health xarm:", get('/health').get('xarm'))
for p in ['ready', 'reach', 'inspect', 'pick_zone', 'home']:
    d = post(f'/xarm/preset/{p}', {'speed': 1000})
    sym = "✓" if d.get('ok') else "✗"
    print(f"  preset/{p}: {sym}  {d.get('angles','') if d.get('ok') else d.get('error','?')[:60]}")
    time.sleep(1.8)

sftp.close()
ssh.close()
