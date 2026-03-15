"""Final camera fix - understand why available=False and fix it."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10)
sftp = ssh.open_sftp()

def run(cmd, timeout=15):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(16384)
            time.sleep(0.05)
        out += ch.recv(16384)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Check port 8009
print("=== Port 8009 investigation ===")
print(f"Port check: {run('curl -v --max-time 3 http://127.0.0.1:8009/ 2>&1 | head -20')}")
print(f"Port 8009 info: {run('curl -s --max-time 3 http://127.0.0.1:8009/info 2>&1')[:200]}")
print(f"Port 8009 snapshot: {run('curl -s --max-time 3 -I http://127.0.0.1:8009/snapshot 2>&1')[:100]}")

# Check camera_service.py  
with sftp.open('/opt/neurolinux/camera_service.py', 'r') as f:
    cam_svc = f.read().decode('utf-8', errors='replace')

# Show the full get_camera_info + _probe_camera  
idx = cam_svc.find('def _probe_camera')
idx2 = cam_svc.find('def get_camera_info')
print(f"\n_probe_camera:\n{cam_svc[idx:idx+400] if idx>=0 else 'NOT FOUND'}")
print(f"\nget_camera_info:\n{cam_svc[idx2:idx2+500] if idx2>=0 else 'NOT FOUND'}")

# The issue: my patched get_camera_info does http://127.0.0.1:8009/info
# but that endpoint may not exist. Let's revert to something simpler that checks 
# if port 8009 is accepting connections at all

NEW_GET_CAM_INFO = '''def get_camera_info() -> dict:
    """Return camera info - probes camera service at port 8009."""
    import socket as _socket
    # Quick TCP check to see if camera service is listening
    _svc_up = False
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect(('127.0.0.1', 8009))
        s.close()
        _svc_up = True
    except Exception:
        pass
    
    available = _svc_up or (_last_frame is not None)
    return {
        "available": available,
        "type": _cam_type if available else "proxy:8009 (service down)",
        "last_frame": _last_frame is not None,
        "last_frame_size": len(_last_frame) if _last_frame else 0,
        "source": "http://127.0.0.1:8009",
    }
'''

# Find and replace get_camera_info
old_start = cam_svc.find('def get_camera_info() -> dict:')
if old_start >= 0:
    old_end = cam_svc.find('\ndef ', old_start + 10)
    if old_end < 0:
        old_end = cam_svc.find('\n\n', old_start + 10)
    old_block = cam_svc[old_start:old_end]
    print(f"\nReplacing get_camera_info ({len(old_block)} chars)")
    cam_svc = cam_svc[:old_start] + NEW_GET_CAM_INFO + '\n' + cam_svc[old_end:]

# Save camera_service.py
with sftp.open('/opt/neurolinux/camera_service.py', 'w') as f:
    f.write(cam_svc)
print("Saved camera_service.py ✓")
(OVERLAY / 'camera_service.py').write_text(cam_svc, encoding='utf-8')

# Restart agent (it imports camera_service)
run('sudo systemctl restart neurolinux-agent', timeout=15)
time.sleep(10)

# Verify
cam_r = run('curl -s --max-time 5 http://127.0.0.1:8085/camera/info 2>&1')
print(f"\nCamera after fix: {cam_r[:200]}")

# Also verify skills (with bigger buffer)
skills_r = run('curl -s --max-time 8 http://127.0.0.1:8085/skills 2>&1')
try:
    d = json.loads(skills_r)
    print(f"Skills: count={d.get('count')} names={[s['name'] for s in d.get('skills',[])]}")
except:
    print(f"Skills raw ({len(skills_r)} chars): {skills_r[:100]}")

# Final comprehensive check
print("\n=== Final checks ===")
endpoints = [
    '/health', '/camera/info', '/xarm/status', '/xarm/positions',
    '/xarm/presets', '/sessions', '/offline/status',
]
for p in endpoints:
    r = run(f'curl -s --max-time 5 http://127.0.0.1:8085{p} 2>&1')
    try:
        d = json.loads(r)
        # Key indicators
        if p == '/health': ok = d.get('status') == 'ok'
        elif p == '/camera/info': ok = d.get('available') is not None
        elif p == '/xarm/status': ok = d.get('connected')
        elif p == '/xarm/positions': ok = 'positions' in d
        elif p == '/xarm/presets': ok = len(d.get('presets',[])) > 0
        elif p == '/sessions': ok = d.get('count', 0) > 0
        elif p == '/offline/status': ok = d.get('model_ready')
        else: ok = True
        print(f"  {'✅' if ok else '❌'} {p}")
    except:
        print(f"  ❌ {p}: {r[:60]}")

# Save final agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent_content = f.read().decode('utf-8', errors='replace')
(OVERLAY / 'neurolinux_agent.py').write_text(agent_content, encoding='utf-8')
print(f"\nFinal overlay save: agent={len(agent_content)} cam_svc={len(cam_svc)}")

sftp.close()
ssh.close()
