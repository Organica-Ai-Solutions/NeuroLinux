"""Fix the syntax error in the skills endpoint."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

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

# Find and replace the broken skills endpoint with a clean version
# Find the @app.get("/skills") block
start = agent.find('@app.get("/skills")')
end = agent.find('\n\n\n@app.', start + 10)
if end < 0: end = agent.find('\n\n@app.', start + 10)

old_skills = agent[start:end]
print(f"Found /skills block ({len(old_skills)} chars)")

# Write a clean version with no problematic quotes in regex
NEW_SKILLS = '''@app.get("/skills")
async def list_skills():
    import re as _re
    all_skills = skills.get_all()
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
                # Extract phrases from "phrases:" sections
                phrases_match = _re.search(r"phrases[:\\s]*\n((?:\\s*-[^\n]+\n?)+)", content, _re.IGNORECASE)
                if phrases_match:
                    raw = phrases_match.group(1)
                    commands = [_re.sub(r"^\\s*[-*]\\s*", "", line).strip().strip('"').strip("'")
                                for line in raw.split("\n") if line.strip().startswith("-")][:8]
                else:
                    # Fallback: backtick snippets that look like natural commands
                    cmds = _re.findall(r"`([^`\n]{4,40})`", content)
                    commands = [c for c in cmds
                                if not c.startswith("/") and not c.startswith("http")
                                and "|" not in c and "#" not in c][:8]
                if not description:
                    for line in content.split("\n"):
                        line = line.strip().lstrip("#").strip()
                        if (len(line) > 20 and
                                not line.startswith(("*", "-", "|", ">", "name:", "description:", "version:", "metadata:"))):
                            description = line[:120]
                            break
        except Exception:
            pass
        enriched.append({**s, "commands": commands, "description": description, "version": version})
    return {"skills": enriched, "count": len(enriched)}'''

agent = agent[:start] + NEW_SKILLS + agent[end:]

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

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
    print(f"Presets: {presets.get('presets',[])}")
else:
    print(f"STILL HAS ERROR: {r[:300]}")

sftp.close()
ssh.close()
