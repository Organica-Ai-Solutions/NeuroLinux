"""Fix: sessions list count field, offline: prefix routing."""
import paramiko, time, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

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

def get(p, t=6):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, body, t=15):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

# 1. Check what /sessions returns now
sess = get('/sessions')
print(f"/sessions: {sess}")

# 2. Check the offline: prefix handling
r = run('curl -s --max-time 15 -X POST http://localhost:8085/agent/chat -H "Content-Type: application/json" -d \'{"message":"offline: what is ros"}\' 2>&1')
print(f"\noffline: what is ros: {r[:300]}")

# 3. Read agent and check issues
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Check /sessions endpoint body
idx = agent.find('"/sessions"')
if idx > 0:
    end = agent.find('\n\n@app', idx)
    blk = agent[agent.rfind('\n@app',0,idx)+1:end]
    print(f"\n/sessions:\n{blk[:500]}")

# Check offline prefix routing
idx2 = agent.find('offline:') 
if idx2 > 0:
    ctx = agent[max(0,idx2-100):idx2+300]
    print(f"\noffline: routing:\n{ctx}")

# Fix /sessions to include count
OLD_SESSIONS = '''@app.get("/sessions")
async def list_sessions():
    """Return list of active chat sessions."""
    try:
        sessions_list = session_mgr.list_sessions()
        return {"sessions": [{"id": s["id"], "message_count": s.get("messages", 0),
                               "lastActive": s.get("lastActive")} for s in sessions_list],
                "count": len(sessions_list)}
    except Exception as e:
        return {"sessions": [{"id": "main", "message_count": 0}], "error": str(e)}'''

# Check what the current /sessions looks like
if 'session_mgr.list_sessions()' in agent:
    # The patched version
    sess_idx = agent.find('@app.get("/sessions")')
    sess_end = agent.find('\n\n@app', sess_idx + 10)
    if sess_end < 0: sess_end = agent.find('\n\n\n@app', sess_idx + 10)
    sess_block = agent[sess_idx:sess_end]
    print(f"\nFull /sessions block:\n{sess_block}")
    
    # Check if the issue is the list_sessions() output format
    ls_idx = agent.find('def list_sessions(self)')
    if ls_idx > 0:
        ls_end = agent.find('\n    def ', ls_idx + 10)
        print(f"\nlist_sessions:\n{agent[ls_idx:ls_end]}")
else:
    print("\nlist_sessions() not found - sessions uses old 'sessions' variable")
    # This is the problem - it's using the old code that references undefined 'sessions'
    # The new patch wasn't applied properly or got reverted

# Fix: Replace with correct implementation
SESSIONS_SEARCH = '@app.get("/sessions")'
sess_idx = agent.find(SESSIONS_SEARCH)
if sess_idx > 0:
    sess_end = agent.find('\n\n@app', sess_idx + 10)
    if sess_end < 0: sess_end = agent.find('\n\n\n@app', sess_idx + 10)
    
    NEW_SESSIONS = '''@app.get("/sessions")
async def list_sessions():
    """Return list of chat sessions with message counts."""
    try:
        sessions_list = session_mgr.list_sessions()
        formatted = [{"id": s["id"], "message_count": s.get("messages", 0),
                      "lastActive": s.get("lastActive")} for s in sessions_list]
        return {"sessions": formatted, "count": len(formatted)}
    except Exception as e:
        log.warning("list_sessions error: %s", e)
        return {"sessions": [{"id": "main", "message_count": 0}], "count": 1, "error": str(e)}'''
    
    agent = agent[:sess_idx] + NEW_SESSIONS + agent[sess_end:]
    print("\nReplaced /sessions endpoint ✓")

# Fix offline: prefix - check if OFFLINE_LLM_OK is being checked properly
# and the response is being returned correctly
# The issue might be that offline_chat() doesn't handle the message properly with "offline: " prefix
# Check what OFFLINE_LLM_OK is
ollama_import_idx = agent.find('OFFLINE_LLM_OK')
if ollama_import_idx > 0:
    print(f"\nOFFLINE_LLM_OK context: {agent[ollama_import_idx:ollama_import_idx+200]}")

# Also fix the offline: prefix handling to ensure the query is extracted properly
OLD_OFFLINE_PREFIX = '''    if ml.startswith("offline:") or ml.startswith("offline "):
        _q = message.split(":", 1)[-1].strip() if ":" in message else message[7:].strip()
        if not _q:
            _q = message
        if OFFLINE_LLM_OK:
            _oresp = await offline_chat(_q)
            if _oresp:
                return {
                    "response": _oresp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "source": "ollama+kb",
                }
        return {
            "response": "Offline LLM not ready. Try 'offline status' for details.",
            "action": "offline_status",
        }'''

NEW_OFFLINE_PREFIX = '''    if ml.startswith("offline:") or ml.startswith("offline "):
        _q = message.split(":", 1)[-1].strip() if ":" in message else message[7:].strip()
        if not _q:
            _q = message
        ofs_status = get_offline_status() if OFFLINE_LLM_OK else {}
        if OFFLINE_LLM_OK and ofs_status.get("model_ready"):
            try:
                _oresp = await offline_chat(_q)
                if _oresp:
                    return {
                        "response": _oresp,
                        "action": "offline_llm",
                        "skill": "nis-protocol",
                        "source": "ollama+kb",
                    }
            except Exception as _oe:
                log.warning("offline_chat error: %s", _oe)
        # Fallback to KB search
        kb_resp = ofs_status.get("kb_topics")
        return {
            "response": f"Offline AI not available right now. Ollama: {'running' if ofs_status.get('ollama_running') else 'stopped'}. Try again in a moment.",
            "action": "offline_status",
            "status": ofs_status,
        }'''

if OLD_OFFLINE_PREFIX in agent:
    agent = agent.replace(OLD_OFFLINE_PREFIX, NEW_OFFLINE_PREFIX)
    print("Fixed offline: prefix routing ✓")

# Write
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo OK')
print(f"Compile: {r[:80]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent')
    time.sleep(9)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")

    # Quick verification
    sess2 = get('/sessions')
    print(f"\n/sessions count: {sess2.get('count')} sessions={len(sess2.get('sessions',[]))}")

    # Test offline via curl on Pi (faster, no Windows timeout)
    time.sleep(2)
    r2 = run('curl -s --max-time 18 -X POST http://localhost:8085/agent/chat -H "Content-Type: application/json" -d \'{"message":"offline: what is ros briefly"}\' 2>&1')
    print(f"/agent/chat offline: {r2[:200]}")

    # Test MJPEG via GET not HEAD
    r3 = run('curl -s --max-time 1 http://127.0.0.1:8085/camera/stream 2>&1 | head -c 50')
    print(f"MJPEG GET: {r3[:80]}")
else:
    print(f"ERROR: {r[:400]}")

sftp.close()
ssh.close()
