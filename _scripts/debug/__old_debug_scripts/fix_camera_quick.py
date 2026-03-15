"""Quick: fix camera service + skills reload, no blocking calls."""
import paramiko, time, sys, json, pathlib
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

# 1. Check camera status
print("=== Camera diagnosis ===")
for svc in ['neurolinux-camera']:
    s = run(f'systemctl is-active {svc}')
    print(f"  {svc}: {s}")
    if s != 'active':
        run(f'sudo systemctl restart {svc}', timeout=15)
        time.sleep(5)
        print(f"  {svc}: {run(f'systemctl is-active {svc}')} (after restart)")

print(run("journalctl -u neurolinux-camera --no-pager -n 8 -o cat 2>&1 | tail -8"))

# 2. Check camera service can reach port 8009
cam_check = run("curl -s --max-time 3 http://127.0.0.1:8009/info 2>&1")
print(f"\nCamera service /info: {cam_check[:200]}")

# 3. Read camera_service.py and check/fix
with sftp.open('/opt/neurolinux/camera_service.py', 'r') as f:
    cam_svc = f.read().decode('utf-8', errors='replace')
print(f"\ncamera_service.py ({len(cam_svc)} chars)")
# Show the capture_b64 function
if 'capture_b64' in cam_svc:
    idx = cam_svc.find('def capture_b64')
    print(cam_svc[idx:idx+300])

# 4. Fix skills reload in agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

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
    print("\nFixed /skills/reload ✓")
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(agent)

    r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
    print(f"Compile: {r[:80]}")
    if 'OK' in r:
        run('sudo systemctl restart neurolinux-agent', timeout=12)
        time.sleep(8)
        print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
else:
    print("\n/skills/reload already patched or pattern different")
    # Check what it looks like now
    idx = agent.find('"/skills/reload"')
    if idx > 0:
        end = agent.find('\n\n@app', idx)
        print(agent[agent.rfind('\n@app',0,idx)+1:end])

# 5. Quick test without snapshot (to avoid blocking)
print("\n=== Quick tests ===")
tests = [
    ('GET /camera/info',    'curl -s http://localhost:8085/camera/info 2>&1'),
    ('POST /skills/reload', 'curl -s -X POST http://localhost:8085/skills/reload -H "Content-Type: application/json" -d "{}" 2>&1'),
    ('GET /xarm/positions', 'curl -s http://localhost:8085/xarm/positions 2>&1'),
    ('POST /xarm/home',     'curl -s -X POST http://localhost:8085/xarm/home -H "Content-Type: application/json" -d "{}" 2>&1'),
]
for name, cmd in tests:
    r2 = run(cmd, timeout=12)
    print(f"  {name}: {r2[:100]}")

# 6. Test snapshot with timeout
print("\n=== Camera snapshot (short timeout) ===")
snap = run("curl -s --max-time 5 http://localhost:8085/camera/snapshot.json 2>&1 | head -c 100")
print(f"snapshot: {snap}")

sftp.close()
ssh.close()
