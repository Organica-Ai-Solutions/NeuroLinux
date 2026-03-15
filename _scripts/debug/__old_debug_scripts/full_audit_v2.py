"""Full system audit - find what still needs work."""
import paramiko, time, sys, urllib.request, json, urllib.parse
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

def post(p, body):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

print("=== ENDPOINT TESTS ===")
tests = [
    ('GET', '/health'),
    ('GET', '/system'),
    ('GET', '/sessions'),
    ('GET', '/skills'),
    ('GET', '/xarm/status'),
    ('GET', '/xarm/positions'),
    ('GET', '/xarm/presets'),
    ('GET', '/xarm/sequences'),
    ('GET', '/offline/status'),
    ('GET', '/camera/info'),
    ('GET', '/session/main/history'),
]
for method, path in tests:
    r = get(path)
    ok = 'error' not in r
    short = str(r)[:80]
    print(f"  {'✓' if ok else '✗'} {method} {path}: {short}")

print("\n=== CHAT TESTS ===")
chat_tests = ['status', 'wave', 'ready position', 'inspect', 'open gripper', 'cosmos']
for msg in chat_tests:
    r = post('/agent/chat', {'message': msg, 'session': 'main'})
    print(f"  '{msg}' → action={r.get('action','?')} ok={r.get('ok','?')} resp={str(r.get('response',''))[:60]}")

print("\n=== AGENT CODE CHECKS ===")
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

checks = [
    ('preset_move in chat handler', 'preset_move(' in agent),
    ('/skill/invoke endpoint', '"/skill/invoke"' in agent),
    ('/session/{session_id}/history', '"/session/{session_id}/history"' in agent or "session_id" in agent),
    ('handle_chat preset routing', 'ready position' in agent or 'preset_move' in agent),
    ('asyncio import', 'import asyncio' in agent),
    ('_action_map or _ACTION_MAP', '_ACTION_MAP' in agent or '_action_map' in agent),
    ('cosmos_arm broadcast', 'cosmos_arm' in agent),
]
for name, val in checks:
    print(f"  {'✓' if val else '✗'} {name}")

# Check if /skill/invoke is there
if '"/skill/invoke"' not in agent:
    print("\n  !! /skill/invoke endpoint MISSING - skills browser invoke won't work")

# Check handle_chat for preset routing
chat_idx = agent.find('async def handle_chat(')
chat_end = agent.find('\nasync def ', chat_idx + 10)
chat_block = agent[chat_idx:chat_end] if chat_end > 0 else agent[chat_idx:chat_idx+3000]
has_preset_route = 'preset_move' in chat_block or 'ready position' in chat_block
print(f"\n  Chat handler routes to presets: {has_preset_route}")
if not has_preset_route:
    print("  !! Need to add preset routing to handle_chat")

sftp.close()
ssh.close()
