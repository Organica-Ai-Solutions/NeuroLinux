"""Fix the meta= kwarg error in /agent/chat and update session history endpoint."""
import paramiko, time, sys, urllib.request, json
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

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

def post(p, body):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=18).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Fix the meta= kwarg issue - use action= instead
OLD = 'session_mgr.append(session_id, "assistant", resp_text, meta=result.get("action"))'
NEW = 'session_mgr.append(session_id, "assistant", resp_text, action=result.get("action"))'
if OLD in agent:
    agent = agent.replace(OLD, NEW)
    print("Fixed session_mgr.append meta→action ✓")
else:
    print("WARNING: Could not find old append call")
    # Try to find it contextually
    idx = agent.find('"assistant", resp_text,')
    if idx > 0:
        ctx = agent[idx-50:idx+150]
        print(f"Context: {ctx}")

# Also update the handle_chat first append call to log user messages
OLD_USER_APPEND = 'session_mgr.append(session_id, "user", message)'
NEW_USER_APPEND = 'session_mgr.append(session_id, "user", message, action="user_message")'
if OLD_USER_APPEND in agent:
    agent = agent.replace(OLD_USER_APPEND, NEW_USER_APPEND)
    print("Updated user message append ✓")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:100]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=12)
    time.sleep(9)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")

    print("\n=== Chat Tests ===")
    for msg in ['status', 'wave', 'ready position', 'open gripper', 'inspect']:
        r2 = post('/agent/chat', {'message': msg, 'session': 'main'})
        ok = 'error' not in r2
        print(f"  {'✓' if ok else '✗'} '{msg}' → action={r2.get('action','?')} ok={r2.get('ok','?')} resp='{str(r2.get('response',''))[:60]}'")

    print("\n=== History Test ===")
    hist = get('/session/main/history')
    print(f"  main session: {hist.get('count',0)} messages")
    if hist.get('messages'):
        for m in hist['messages'][-3:]:
            print(f"    {m.get('role','?')}: {str(m.get('content',''))[:60]}")

    print("\n=== Skill Invoke Test ===")
    r3 = post('/skill/invoke', {'skill': 'xarm-control', 'command': 'open gripper'})
    print(f"  skill/invoke: ok={r3.get('ok','?')} action={r3.get('result',{}).get('action','?')}")
else:
    print(f"COMPILE ERROR: {r[:400]}")

sftp.close()
ssh.close()
