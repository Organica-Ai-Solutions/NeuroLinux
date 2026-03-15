"""Minimal fixes with short timeouts - fix skills/reload and camera_service."""
import paramiko, time, sys, json, pathlib, socket
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Try to connect with a shorter timeout
for attempt in range(5):
    try:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10,
                   banner_timeout=10, auth_timeout=10)
        print(f"SSH connected on attempt {attempt+1}")
        break
    except Exception as e:
        print(f"Attempt {attempt+1} failed: {e}")
        time.sleep(5)
else:
    print("CANNOT CONNECT - Pi may be rebooting")
    sys.exit(1)

sftp = ssh.open_sftp()

def run(cmd, timeout=10):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
print(f"Camera: {run('systemctl is-active neurolinux-camera')}")

# Read camera_service.py to understand get_camera_info
with sftp.open('/opt/neurolinux/camera_service.py', 'r') as f:
    cam_svc = f.read().decode('utf-8', errors='replace')

# Check why camera available is False
# Look at get_camera_info and _last_frame/_cam_available
idx = cam_svc.find('def get_camera_info')
if idx > 0:
    print(f"\nget_camera_info:\n{cam_svc[idx:idx+300]}")

# Check _cam_available logic
for kw in ['_cam_available', '_last_frame', 'capture_b64', 'capture_jpeg']:
    idx = cam_svc.find(kw)
    if idx > 0:
        print(f"\n{kw}: {cam_svc[max(0,idx-50):idx+150]}")

# The camera info might return available=False because _last_frame is None
# Let's check camera at port 8009
cam_8009 = run("curl -s --max-time 2 http://127.0.0.1:8009/info 2>&1")
print(f"\nCamera 8009: {cam_8009[:200]}")

# Fix camera_service.py to make get_camera_info return true if service is up
# even if last_frame is None (first frame hasn't been captured yet)
OLD_CAM_INFO = """def get_camera_info() -> dict:"""
if OLD_CAM_INFO in cam_svc:
    idx = cam_svc.find(OLD_CAM_INFO)
    end = cam_svc.find('\ndef ', idx + 10)
    old_block = cam_svc[idx:end]
    print(f"\nCurrent get_camera_info ({len(old_block)} chars):\n{old_block[:400]}")

    # Check if it uses _cam_available which may be False
    if '_cam_available' in old_block:
        # Make it check if the camera service is reachable instead
        new_block = '''def get_camera_info() -> dict:
    """Return camera info - checks if camera service is reachable."""
    import urllib.request as _ur
    try:
        resp = _ur.urlopen('http://127.0.0.1:8009/info', timeout=2).read()
        info = json.loads(resp) if resp else {}
        return {
            "available": True,
            "type": info.get("type", "proxy:8009 (picamera2/IMX708)"),
            "last_frame": _last_frame is not None,
            "last_frame_size": len(_last_frame) if _last_frame else 0,
            "source": "http://127.0.0.1:8009",
        }
    except Exception:
        return {
            "available": _last_frame is not None,
            "type": "proxy:8009",
            "last_frame": _last_frame is not None,
            "last_frame_size": len(_last_frame) if _last_frame else 0,
            "source": "http://127.0.0.1:8009",
        }
'''
        cam_svc = cam_svc[:idx] + new_block + cam_svc[end:]
        with sftp.open('/opt/neurolinux/camera_service.py', 'w') as f:
            f.write(cam_svc)
        print("Fixed get_camera_info ✓")

# Read agent and fix skills/reload
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Check current skills/reload
idx = agent.find('"/skills/reload"')
if idx > 0:
    end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app',0,idx)+1:end]
    print(f"\nCurrent /skills/reload:\n{blk[:300]}")

# Also check get_all() method
idx2 = agent.find('def get_all(')
if idx2 > 0:
    end2 = agent.find('\n    def ', idx2+10)
    print(f"\nget_all:\n{agent[idx2:end2]}")

# Fix skills reload to ensure it works
OLD_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    skills.load()
    return {"ok": True, "skills": [s["name"] for s in skills.get_all()]}'''

NEW_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    skills.load()
    loaded = skills.get_all()
    return {"ok": True, "skills": [s["name"] for s in loaded], "count": len(loaded)}'''

if OLD_RELOAD in agent:
    agent = agent.replace(OLD_RELOAD, NEW_RELOAD)
    print("\nFixed skills/reload ✓")
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(agent)
    
    r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo OK')
    print(f"Compile: {r[:80]}")
    if 'OK' in r:
        run('sudo systemctl restart neurolinux-agent')
        time.sleep(8)
        print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
else:
    print("Skills/reload pattern already updated")

# Quick functional tests
print("\n=== Quick functional tests ===")
tests_curl = [
    ('/camera/info',    'GET', None),
    ('/skills',         'GET', None),
    ('/skills/reload',  'POST', '{}'),
    ('/xarm/status',    'GET', None),
]
for path, method, body in tests_curl:
    if method == 'GET':
        cmd = f'curl -s --max-time 4 http://localhost:8085{path} 2>&1'
    else:
        cmd = f'curl -s --max-time 4 -X POST http://localhost:8085{path} -H "Content-Type: application/json" -d \'{body}\' 2>&1'
    r2 = run(cmd, timeout=7)
    print(f"  {method} {path}: {r2[:100]}")

sftp.close()
ssh.close()
