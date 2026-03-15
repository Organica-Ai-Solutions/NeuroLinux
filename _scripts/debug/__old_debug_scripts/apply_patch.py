"""Apply skills endpoint patch from file, avoiding escaping issues."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

NEW_SKILLS = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\skills_endpoint_patch.txt").read_text(encoding='utf-8')
print(f"Patch loaded: {len(NEW_SKILLS)} chars")
print(NEW_SKILLS[:200])

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=15):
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

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

start = agent.find('@app.get("/skills")')
end = agent.find('\n\n\n@app.', start + 10)
if end < 0: end = agent.find('\n\n@app.', start + 10)
print(f"Replacing /skills block ({end-start} chars)")

agent = agent[:start] + NEW_SKILLS + agent[end:]

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Written ({len(agent)} chars)")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=10)
    time.sleep(8)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
    
    skills = get('/skills')
    print("\nSkills:")
    for s in skills.get('skills', []):
        print(f"  {s['name']}: cmds={s.get('commands',[])[:4]}")
    
    print(f"\nSessions: {get('/sessions')}")
    print(f"Positions: {get('/xarm/positions')}")
    presets = get('/xarm/presets')
    print(f"Presets: {presets.get('presets', presets)}")
else:
    print(f"COMPILE ERROR: {r[:500]}")
    # Show the problematic area
    lines = agent.split('\n')
    for i, line in enumerate(lines[685:700], start=686):
        print(f"  {i}: {line}")

sftp.close()
ssh.close()
