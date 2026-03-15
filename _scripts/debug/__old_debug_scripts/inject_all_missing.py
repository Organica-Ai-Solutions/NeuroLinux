"""Inject all missing endpoints + preset routing + fix sessions endpoint."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ENDPOINTS_PATCH = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\missing_endpoints_patch.txt").read_text(encoding='utf-8')
PRESETS_PATCH   = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\handle_chat_presets.txt").read_text(encoding='utf-8')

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

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

def post(p, body):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

print(f"Agent: {len(agent)} chars, {agent.count(chr(10))} lines")

# 1. Fix /sessions to use session_mgr
OLD_SESSIONS_BODY = '''    try:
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

NEW_SESSIONS_BODY = '''    try:
        sessions_list = session_mgr.list_sessions()
        return {"sessions": [{"id": s["id"], "message_count": s.get("messages", 0),
                               "lastActive": s.get("lastActive")} for s in sessions_list],
                "count": len(sessions_list)}
    except Exception as e:
        return {"sessions": [{"id": "main", "message_count": 0}], "error": str(e)}'''

if OLD_SESSIONS_BODY in agent:
    agent = agent.replace(OLD_SESSIONS_BODY, NEW_SESSIONS_BODY)
    print("Fixed /sessions ✓")
else:
    print("Sessions already fixed or not found")

# 2. Inject missing endpoints before "# ── HTTP Routes"
HTTP_ROUTES_MARKER = '# ── HTTP Routes ─────────────────────────────────────────────────────────────'
if HTTP_ROUTES_MARKER in agent:
    ins_pt = agent.find(HTTP_ROUTES_MARKER)
    agent = agent[:ins_pt] + ENDPOINTS_PATCH + '\n' + agent[ins_pt:]
    print(f"Injected {len(ENDPOINTS_PATCH)} chars of endpoints ✓")
else:
    print("WARNING: Could not find HTTP Routes marker")

# 3. Inject preset routing into handle_chat
# Insert right before the Camera + Cosmos section
CAM_COSMOS_MARKER = '    # ── Camera + Cosmos ──'
if CAM_COSMOS_MARKER in agent:
    ins_pt = agent.find(CAM_COSMOS_MARKER)
    agent = agent[:ins_pt] + PRESETS_PATCH + '\n' + agent[ins_pt:]
    print(f"Injected preset routing ({len(PRESETS_PATCH)} chars) ✓")
else:
    print("WARNING: Camera+Cosmos marker not found - looking for alternative")
    # Try inserting before system section
    ALT_MARKER = '    # ── System ──'
    if ALT_MARKER in agent:
        ins_pt = agent.find(ALT_MARKER)
        agent = agent[:ins_pt] + PRESETS_PATCH + '\n' + agent[ins_pt:]
        print(f"Injected preset routing at System section ✓")

# 4. Add _ACTION_MAP global (for cosmos-arm)
ACTION_MAP = '''
# ── Cosmos → arm action mapping ───────────────────────────────────────────────
_ACTION_MAP: dict = {
    "pick":        ("preset", "pick_zone"),
    "grasp":       ("gripper", "close"),
    "grab":        ("gripper", "close"),
    "release":     ("gripper", "open"),
    "drop":        ("gripper", "open"),
    "open":        ("gripper", "open"),
    "close":       ("gripper", "close"),
    "reach":       ("preset", "reach"),
    "extend":      ("preset", "reach"),
    "inspect":     ("preset", "inspect"),
    "analyze":     ("preset", "inspect"),
    "high":        ("preset", "high"),
    "lift":        ("servo", (3, 150)),
    "lower":       ("servo", (3, 30)),
    "rotate_left": ("servo", (1, 60)),
    "rotate_right":("servo", (1, 180)),
    "wave":        ("preset", "wave"),
    "home":        ("preset", "home"),
    "stop":        ("stop", None),
    "execute":     ("preset", "ready"),
    "verify":      ("preset", "inspect"),
}

'''

# Insert after PRESETS dict definition
PRESETS_END_MARKER = '"wave":       {1: 120, 2: 90,  3: 90,  4: 90,  5: 90,  6: 0},'
if PRESETS_END_MARKER in agent:
    idx = agent.find(PRESETS_END_MARKER) + len(PRESETS_END_MARKER)
    # Find the closing brace
    close_brace = agent.find('\n}', idx)
    if close_brace > 0:
        agent = agent[:close_brace+2] + ACTION_MAP + agent[close_brace+2:]
        print("Injected _ACTION_MAP ✓")
else:
    # Insert after PRESETS block
    PRESETS_BLOCK_END = '\nasync def preset_move('
    if PRESETS_BLOCK_END in agent:
        idx = agent.find(PRESETS_BLOCK_END)
        agent = agent[:idx] + ACTION_MAP + agent[idx:]
        print("Injected _ACTION_MAP before preset_move ✓")
    else:
        print("WARNING: Could not find location for _ACTION_MAP")

# Write updated agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars, {agent.count(chr(10))} lines) ✓")

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:200]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=12)
    time.sleep(9)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")

    print("\n=== Endpoint Tests ===")
    tests_get = ['/camera/info', '/sessions', '/session/main/history', '/xarm/presets']
    for p in tests_get:
        r2 = get(p)
        ok = 'error' not in r2
        print(f"  {'✓' if ok else '✗'} GET {p}: {str(r2)[:80]}")

    tests_post = [
        ('/agent/chat', {'message': 'status'}),
        ('/agent/chat', {'message': 'ready position'}),
        ('/agent/chat', {'message': 'wave'}),
        ('/skill/invoke', {'skill': 'xarm-control', 'command': 'open gripper'}),
    ]
    for p, body in tests_post:
        r2 = post(p, body)
        ok = 'error' not in r2 and r2.get('ok') is not False
        print(f"  {'✓' if ok else '✗'} POST {p} {body}: action={r2.get('action','?')} resp={str(r2.get('response',''))[:50]}")
else:
    print(f"COMPILE ERROR: {r[:600]}")
    # Find problem line
    import re
    m = re.search(r'line (\d+)', r)
    if m:
        ln = int(m.group(1))
        lines = agent.split('\n')
        print(f"\nContext around line {ln}:")
        for i, l in enumerate(lines[max(0,ln-5):ln+5], start=max(1,ln-4)):
            print(f"  {i}: {l}")

sftp.close()
ssh.close()
