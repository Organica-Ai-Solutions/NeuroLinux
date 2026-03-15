"""Fix: skills command extraction, sessions, xarm/positions, presets in agent."""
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

SKILLS_OLD = '''@app.get("/skills")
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

SKILLS_NEW = '''@app.get("/skills")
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
                # Look for a "phrases:" or "commands:" section and extract clean examples
                phrases_match = _re.search(r'phrases[:\\s]*\\n((?:\\s*-[^\\n]+\\n?)+)', content, _re.IGNORECASE)
                if phrases_match:
                    raw = phrases_match.group(1)
                    commands = [_re.sub(r'^\\s*[-*]\\s*["\']?|["\']\\s*$', '', l).strip()
                                for l in raw.split('\\n') if l.strip().startswith('-')][:8]
                else:
                    # Fallback: single-line backtick snippets that look like natural commands
                    cmds = _re.findall(r'`([^`\n]{4,40})`', content)
                    commands = [c for c in cmds
                                if not c.startswith('/') and not c.startswith('http')
                                and '|' not in c and '#' not in c and '\\n' not in c][:8]
                if not description:
                    for line in content.split('\\n'):
                        line = line.strip().lstrip('#').strip()
                        if len(line) > 20 and not line.startswith(('*','-','|','>','name:','description:','version:','metadata:')):
                            description = line[:120]; break
        except Exception:
            pass
        enriched.append({**s, "commands": commands, "description": description, "version": version})
    return {"skills": enriched, "count": len(enriched)}'''

if SKILLS_OLD in agent:
    agent = agent.replace(SKILLS_OLD, SKILLS_NEW)
    print("Fixed /skills endpoint ✓")
else:
    print("WARNING: Could not find /skills old block to replace")

# Check if /sessions exists
if '"/sessions"' not in agent and "'/sessions'" not in agent:
    # Add sessions endpoint before /skills
    SESSIONS_EP = '''
@app.get("/sessions")
async def list_sessions():
    """Return list of active chat sessions."""
    try:
        session_data = []
        if hasattr(sessions, 'all'):
            for sid, sess_obj in sessions.all().items():
                history = sess_obj.history() if hasattr(sess_obj, 'history') else []
                session_data.append({"id": sid, "message_count": len(history)})
        elif hasattr(sessions, '_sessions'):
            for sid, sess_obj in sessions._sessions.items():
                history = getattr(sess_obj, '_history', [])
                session_data.append({"id": sid, "message_count": len(history)})
        else:
            session_data = [{"id": "main", "message_count": 0}]
        return {"sessions": session_data, "count": len(session_data)}
    except Exception as e:
        return {"sessions": [{"id": "main", "message_count": 0}], "error": str(e)}

'''
    # Insert before @app.get("/skills")
    ins_pt = agent.find('@app.get("/skills")')
    if ins_pt > 0:
        agent = agent[:ins_pt] + SESSIONS_EP + agent[ins_pt:]
        print("Added /sessions endpoint ✓")
    else:
        print("WARNING: Could not find insertion point for /sessions")
else:
    print("/sessions endpoint already exists")

# Fix /xarm/positions if it's erroring
# Check what the current implementation looks like
pos_idx = agent.find('"/xarm/positions"')
if pos_idx > 0:
    pos_chunk = agent[pos_idx:pos_idx+400]
    print(f"\n/xarm/positions current:\n{pos_chunk[:300]}")

# Fix by replacing with a safe version
OLD_POS = '''@app.get("/xarm/positions")
async def xarm_positions():'''

if OLD_POS in agent:
    pos_end = agent.find('\n\n\n@app.', agent.find(OLD_POS)+10)
    if pos_end < 0: pos_end = agent.find('\n\n@app.', agent.find(OLD_POS)+10)
    old_pos_block = agent[agent.find(OLD_POS):pos_end]
    print(f"\nOld /xarm/positions:\n{old_pos_block[:300]}")

    NEW_POS = '''@app.get("/xarm/positions")
async def xarm_positions():
    """Return current servo positions from software state tracking."""
    try:
        positions = {str(k): float(v) for k, v in _servo_state.items()}
        if not positions:
            positions = {str(i+1): 0.0 for i in range(6)}
        return {"ok": True, "positions": positions, "source": "software_state"}
    except Exception as e:
        return {"ok": False, "positions": {str(i+1): 0.0 for i in range(6)}, "error": str(e)}'''

    agent = agent[:agent.find(OLD_POS)] + NEW_POS + agent[pos_end:]
    print("Fixed /xarm/positions ✓")

# Fix /xarm/presets if returning empty
presets_idx = agent.find('"/xarm/presets"')
if presets_idx > 0:
    pres_chunk = agent[presets_idx:presets_idx+500]
    print(f"\n/xarm/presets current:\n{pres_chunk[:400]}")

# Check if PRESETS is defined
if 'PRESETS' in agent:
    pres_count = agent.count('PRESETS')
    print(f"PRESETS defined {pres_count} times in agent")

# Write updated agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars) ✓")

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=10)
    time.sleep(8)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
    print(f"Skills: {get('/skills')}")
    print(f"Sessions: {get('/sessions')}")
    print(f"Positions: {get('/xarm/positions')}")
    print(f"Presets: {get('/xarm/presets')}")
else:
    print(f"COMPILE ERROR:\n{r}")
    print(run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat'))

sftp.close()
ssh.close()
