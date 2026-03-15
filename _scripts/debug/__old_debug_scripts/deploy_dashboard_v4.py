"""Deploy the new v4 dashboard to Pi."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")
HTML_FILE = OVERLAY / "static" / "index.html"

html = HTML_FILE.read_text(encoding='utf-8')
print(f"Dashboard: {len(html)} chars")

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

# Backup old dashboard
run("cp /opt/neurolinux/static/index.html /opt/neurolinux/static/index.html.bak 2>/dev/null || true")

# Push new dashboard
with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(html)
print(f"Pushed dashboard ✓ ({len(html)} chars)")

# Also need to update the SKILL.md files to include command hints
# for the skills browser. Let's check what skills return
skills_check = run("cat /opt/neurolinux/skills/xarm-control/SKILL.md 2>/dev/null | head -30")
print(f"\nxarm skill:\n{skills_check[:300]}")

# Update the /skills endpoint to include commands list from SKILL.md
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Find skill loading code and update to include commands
OLD_SKILLS_EP = '''@app.get("/skills")
async def list_skills():'''

if OLD_SKILLS_EP in agent:
    idx = agent.find(OLD_SKILLS_EP)
    idx_end = agent.find('\n\n\n@app.', idx + 10)
    if idx_end < 0: idx_end = agent.find('\n\n@app.', idx + 10)
    old_block = agent[idx:idx_end]
    print(f"\nFound /skills endpoint ({len(old_block)} chars)")

    # Check if commands already in return
    if 'commands' not in old_block:
        # Find the skills.get_all() return and enhance it
        NEW_SKILLS_EP = '''@app.get("/skills")
async def list_skills():
    all_skills = skills.get_all()
    # Enrich with skill metadata from SKILL.md
    import re as _re
    enriched = []
    for s in all_skills:
        skill_dir = pathlib.Path(f"/opt/neurolinux/skills/{s['name']}")
        skill_md = skill_dir / "SKILL.md"
        commands = []
        description = s.get("description", "")
        version = s.get("version", "1.0")
        try:
            if skill_md.exists():
                content = skill_md.read_text()
                # Extract commands from markdown
                cmds = _re.findall(r'`([^`]+)`', content)
                commands = [c for c in cmds if len(c) < 30 and not c.startswith('/')][:8]
                if not description:
                    for line in content.split('\\n'):
                        line = line.strip().lstrip('#').strip()
                        if line and not line.startswith('*') and len(line) > 10:
                            description = line[:100]; break
        except Exception:
            pass
        enriched.append({**s, "commands": commands, "description": description, "version": version})
    return {"skills": enriched, "count": len(enriched)}'''

        agent = agent[:idx] + NEW_SKILLS_EP + agent[idx_end:]
        print("Updated /skills endpoint to include commands ✓")

# Make sure pathlib is imported
if "import pathlib" not in agent and "from pathlib" not in agent:
    agent = "import pathlib\n" + agent

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# Compile + restart
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))

# Quick functional test
def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

print("\nVerifying endpoints...")
print(f"  /health:   version={get('/health').get('version')} xarm={get('/health').get('xarm')}")
print(f"  /skills:   {len(get('/skills').get('skills',[]))} skills")
print(f"  /system:   cpu={get('/system').get('cpu_pct')} mem={get('/system').get('mem_pct')}")
print(f"  /xarm/status: {get('/xarm/status').get('connected')}")

sftp.close()
ssh.close()
print(f"\nDashboard v4 live at: http://192.168.1.163:8085/")
