"""Inject missing globals (PRESETS, _servo_state, seq functions) into agent."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PATCH = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\missing_globals_patch.txt").read_text(encoding='utf-8')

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

# Remove any existing broken versions of these globals
# (if they exist from a previous partial patch)
for old_def in ['_servo_state: dict', 'PRESETS: dict', '_arm_lock = asyncio', 
                 'def get_servo_state', 'async def preset_move', 'def seq_record_start',
                 'def seq_record_keyframe', 'def seq_record_stop', 'async def seq_play',
                 '_recording: list', '_saved_seqs: dict']:
    idx = agent.find(old_def)
    if idx > 0:
        print(f"Found existing '{old_def}' at line {agent[:idx].count(chr(10))+1} - will remove")

# Inject right before "# ── Main chat handler" (line ~364)
INSERT_BEFORE = '# ── Main chat handler ─────────────────────────────────────────────────────────'
if INSERT_BEFORE not in agent:
    INSERT_BEFORE = 'async def handle_chat('
    print(f"Using fallback insertion point: handle_chat")

# Check if the globals are already there
if '_servo_state: dict' in agent:
    print("_servo_state already defined - removing old block first")
    # Find and remove the old block
    start_old = agent.find('# ── Servo state tracking')
    if start_old < 0:
        start_old = agent.find('_servo_state: dict')
    end_old = agent.find(INSERT_BEFORE, start_old)
    if start_old > 0 and end_old > start_old:
        agent = agent[:start_old] + agent[end_old:]
        print(f"Removed old globals block")

# Now insert the patch before the chat handler
ins_pt = agent.find(INSERT_BEFORE)
if ins_pt < 0:
    print("ERROR: Cannot find insertion point!")
else:
    agent = agent[:ins_pt] + PATCH + '\n' + agent[ins_pt:]
    print(f"Injected {len(PATCH)} chars of globals at line {agent[:ins_pt].count(chr(10))+1}")

# Fix /sessions endpoint to use session_mgr instead of sessions
OLD_SESS = '''    try:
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
        return {"sessions": [{"id": "main", "message_count": 0}], "error": str(e)}'''

NEW_SESS = '''    try:
        sessions_list = session_mgr.list_sessions()
        return {"sessions": [{"id": s["id"], "message_count": s.get("messages", 0), "lastActive": s.get("lastActive")} for s in sessions_list], "count": len(sessions_list)}
    except Exception as e:
        return {"sessions": [{"id": "main", "message_count": 0}], "error": str(e)}'''

if OLD_SESS in agent:
    agent = agent.replace(OLD_SESS, NEW_SESS)
    print("Fixed /sessions to use session_mgr ✓")

# Fix /xarm/positions to use the new get_servo_state (which now exists)
# It already calls get_servo_state() correctly

# Write
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars, {agent.count(chr(10))} lines) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:200]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=10)
    time.sleep(9)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
    
    print("\n=== Endpoint Tests ===")
    print(f"  /health:    xarm={get('/health').get('xarm')}")
    print(f"  /sessions:  {get('/sessions')}")
    print(f"  /positions: {get('/xarm/positions')}")
    print(f"  /presets:   {get('/xarm/presets')}")
    print(f"  /sequences: {get('/xarm/sequences')}")
    skills = get('/skills')
    print(f"  /skills:    {[s['name'] for s in skills.get('skills',[])]} ({skills.get('count',0)} total)")
    print(f"  /offline:   model_ready={get('/offline/status').get('model_ready')}")
else:
    print(f"COMPILE ERROR: {r[:500]}")
    # Show context around error
    if 'line ' in r:
        import re
        m = re.search(r'line (\d+)', r)
        if m:
            ln = int(m.group(1))
            lines = agent.split('\n')
            for i, l in enumerate(lines[max(0,ln-4):ln+4], start=max(1,ln-3)):
                print(f"  {i}: {l}")

sftp.close()
ssh.close()
