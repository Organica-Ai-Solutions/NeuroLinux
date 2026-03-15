"""Final targeted fixes for skills/reload and check camera/arm stability."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=10)
sftp = ssh.open_sftp()

def run(cmd, timeout=12):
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

# First, let the system settle
time.sleep(3)

print("=== System state ===")
print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
print(f"Camera: {run('systemctl is-active neurolinux-camera')}")

# Check what /skills/reload actually returns
r = run('curl -s --max-time 8 -X POST http://localhost:8085/skills/reload -H "Content-Type: application/json" -d "{}" 2>&1')
print(f"\n/skills/reload response: {r[:200]}")

# Check /xarm/status
r2 = run('curl -s --max-time 5 http://localhost:8085/xarm/status 2>&1')
print(f"/xarm/status: {r2[:200]}")

# Check camera
r3 = run('curl -s --max-time 5 http://localhost:8085/camera/info 2>&1')
print(f"/camera/info: {r3[:200]}")

# Check /xarm/stop
r4 = run('curl -s --max-time 8 -X POST http://localhost:8085/xarm/stop -H "Content-Type: application/json" -d "{}" 2>&1')
print(f"/xarm/stop: {r4[:200]}")

# Read agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Check /skills/reload in agent
idx = agent.find('"/skills/reload"')
if idx > 0:
    end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app',0,idx)+1:end]
    print(f"\n/skills/reload code:\n{blk}")

# Fix skills/reload - the issue is the reload function's get_all() might return empty
# because the skills dict isn't populated after load() in some edge cases
# Let's make it more robust
OLD_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    skills.load()
    loaded = skills.get_all()
    return {"ok": True, "skills": [s["name"] for s in loaded], "count": len(loaded)}'''

NEW_RELOAD = '''@app.post("/skills/reload")
async def skills_reload():
    """Reload all skills from disk."""
    try:
        skills.load()
        loaded = skills.get_all()
        count = len(loaded) if loaded else 0
        log.info("Skills reloaded: %d skills", count)
        return {"ok": True, "skills": [s["name"] for s in loaded], "count": count}
    except Exception as e:
        log.error("Skills reload error: %s", e)
        return {"ok": False, "skills": [], "count": 0, "error": str(e)}'''

changed = False
if OLD_RELOAD in agent:
    agent = agent.replace(OLD_RELOAD, NEW_RELOAD)
    print("\nFixed /skills/reload ✓")
    changed = True
else:
    # Try to find existing pattern (may have been partially patched)
    idx2 = agent.find('"/skills/reload"')
    if idx2 > 0:
        end2 = agent.find('\n\n@app', idx2)
        existing = agent[agent.rfind('\n@app',0,idx2)+1:end2]
        if 'count' not in existing:
            print("Adding count to /skills/reload...")
            # Find and fix the return
            agent_before = agent[agent.rfind('\n@app',0,idx2)+1:end2]
            agent = agent.replace(
                agent_before,
                agent_before.replace(
                    'return {"ok": True, "skills": [s["name"] for s in skills.get_all()]}',
                    'loaded = skills.get_all(); return {"ok": True, "skills": [s["name"] for s in loaded], "count": len(loaded)}'
                )
            )
            changed = True

# Fix xarm stop to be more robust
OLD_STOP_CHECK = 'return JSONResponse({"ok": True, "status": "stopped", "error": str(e)})'
if OLD_STOP_CHECK in agent:
    print("xarm/stop already fixed ✓")

if changed:
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(agent)
    print(f"\nPushed agent ({len(agent)} chars) ✓")
    r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo OK')
    print(f"Compile: {r[:80]}")
    if 'OK' in r:
        run('sudo systemctl restart neurolinux-agent')
        time.sleep(8)

# Save all files to overlay
print("\nSaving to overlay...")
files = ['/opt/neurolinux/neurolinux_agent.py', '/opt/neurolinux/camera_service.py',
         '/opt/neurolinux/offline_llm.py']
for remote in files:
    with sftp.open(remote, 'r') as f:
        content = f.read().decode('utf-8', errors='replace')
    (OVERLAY / pathlib.Path(remote).name).write_text(content, encoding='utf-8')
    print(f"  Saved {pathlib.Path(remote).name} ({len(content)} chars)")

# Final spot check
time.sleep(5)
print("\n=== Final spot checks ===")
spot_checks = [
    '/health',
    '/camera/info',
    '/xarm/status',
    '/xarm/positions',
    '/sessions',
    '/skills',
    '/offline/status',
]
for p in spot_checks:
    r = run(f'curl -s --max-time 5 http://localhost:8085{p} 2>&1', timeout=8)
    try:
        d = json.loads(r)
        ok = True
        # Check key indicators
        if p == '/health': ok = d.get('status') == 'ok'
        elif p == '/camera/info': ok = 'available' in d
        elif p == '/xarm/status': ok = 'connected' in d
        elif p == '/xarm/positions': ok = 'positions' in d
        elif p == '/sessions': ok = 'sessions' in d and d.get('count', 0) > 0
        elif p == '/skills': ok = d.get('count', 0) >= 3
        elif p == '/offline/status': ok = d.get('model_ready')
        print(f"  {'✅' if ok else '❌'} {p}: {str(d)[:80]}")
    except:
        print(f"  ❌ {p}: {r[:80]}")

# Test skills/reload directly
time.sleep(2)
r_sr = run('curl -s --max-time 8 -X POST http://localhost:8085/skills/reload -H "Content-Type: application/json" -d "{}" 2>&1')
try:
    d_sr = json.loads(r_sr)
    print(f"  {'✅' if d_sr.get('count',0)>0 else '❌'} /skills/reload: count={d_sr.get('count')} ok={d_sr.get('ok')}")
except:
    print(f"  ❌ /skills/reload: {r_sr[:80]}")

sftp.close()
ssh.close()
