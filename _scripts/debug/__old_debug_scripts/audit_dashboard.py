"""Audit current dashboard state and all endpoints."""
import urllib.request, json, sys, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BASE = 'http://192.168.1.163:8085'

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'{BASE}{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

import paramiko
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, t=15):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(t)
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

# Read current dashboard
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    html = f.read().decode('utf-8', errors='replace')

print(f"Dashboard size: {len(html)} chars")

# Get system stats
h = get('/health')
print(f"\nxArm: {h.get('xarm')}")
print(f"Camera: {h.get('camera',{})}")
print(f"Ollama: {h.get('offline_llm',{})}")

# Get live system info
sys_info = get('/system')
print(f"\nSystem: {sys_info}")

# Check what services are running
print("\nServices:")
for svc in ['neurolinux-agent','neurolinux-core','neurolinux-camera','neurohub-ui','redis-server','ollama']:
    status = run(f'systemctl is-active {svc} 2>/dev/null')
    print(f"  {svc}: {status}")

# Check all endpoints
print("\nEndpoints:")
print(run("grep -o '@app\.[a-z]*(\"[^\"]*\"' /opt/neurolinux/neurolinux_agent.py | sort"))

sftp.close()
ssh.close()
