"""Fix camera service and skills reload."""
import paramiko, time, sys, urllib.request, json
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

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, body, t=15):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

# Check camera service status
print("=== Camera service status ===")
for svc in ['neurolinux-camera', 'neurolinux-agent']:
    print(f"  {svc}: {run(f'systemctl is-active {svc}')}")
    
# Check if camera service is running on port 8009
print(run("curl -s --max-time 2 http://localhost:8009/info | head -c 200 2>&1"))

# Restart camera service
print("\nRestarting neurolinux-camera...")
run('sudo systemctl restart neurolinux-camera', timeout=12)
time.sleep(5)
print(f"  neurolinux-camera: {run('systemctl is-active neurolinux-camera')}")

# Check camera logs
print(run("journalctl -u neurolinux-camera --no-pager -n 10 -o cat 2>&1 | tail -10"))

# Test camera after restart
time.sleep(3)
cam = get('/camera/info')
print(f"\nCamera info: {cam}")
snap = get('/camera/snapshot.json', t=10)
print(f"Snapshot: ok={snap.get('ok')} has_b64={'image_base64' in snap and bool(snap.get('image_base64'))}")

# Fix skills reload
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Find the skills reload endpoint
idx = agent.find('"/skills/reload"')
if idx > 0:
    end = agent.find('\n\n\n@app', idx)
    if end < 0: end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
    print(f"\nCurrent /skills/reload:\n{blk}")

# The issue is skills.load() reloads but get_all() may return empty
# Let's check the SkillsRegistry.load() method
print("\n=== SkillsRegistry ===")
sr_idx = agent.find('class SkillsRegistry:')
if sr_idx > 0:
    sr_end = agent.find('\nclass ', sr_idx + 10)
    if sr_end < 0: sr_end = sr_idx + 2000
    print(agent[sr_idx:sr_end][:600])

# Fix skills reload to re-instantiate properly
OLD_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    skills.load()
    return {"ok": True, "skills": [s["name"] for s in skills.get_all()]}'''

NEW_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    global skills
    skills.load()
    all_loaded = skills.get_all()
    log.info("Skills reloaded: %s", [s["name"] for s in all_loaded])
    return {"ok": True, "skills": [s["name"] for s in all_loaded], "count": len(all_loaded)}'''

if OLD_RELOAD in agent:
    agent = agent.replace(OLD_RELOAD, NEW_RELOAD)
    print("Fixed /skills/reload ✓")

# Fix camera_service proxy to handle neurolinux-camera being down gracefully
# and auto-restart it
# Check camera_service.py
with sftp.open('/opt/neurolinux/camera_service.py', 'r') as f:
    cam_svc = f.read().decode('utf-8', errors='replace')
print(f"\ncamera_service.py ({len(cam_svc)} chars)")

# Check if auto-restart logic is present
has_restart = 'systemctl restart' in cam_svc or 'restart' in cam_svc.lower()
print(f"Has restart logic: {has_restart}")

# Write updated agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:100]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=12)
    time.sleep(8)
    
    skills_r = post('/skills/reload', {})
    print(f"Skills reload: {skills_r}")
    
    cam2 = get('/camera/info')
    print(f"Camera: available={cam2.get('available')} type={cam2.get('type')}")
    
    snap2 = get('/camera/snapshot.json', t=10)
    print(f"Snapshot: ok={snap2.get('ok')} has_img={bool(snap2.get('image_base64'))}")

sftp.close()
ssh.close()
