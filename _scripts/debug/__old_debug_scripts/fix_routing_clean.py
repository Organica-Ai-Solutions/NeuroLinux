"""
Clean fix: replace the final NIS routing + fallback block in the agent.
Ensures: NIS(429 skip) -> Ollama -> KB -> help
"""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=25):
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

# Read current Pi agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    content = f.read().decode('utf-8', errors='replace')

# Find the NIS routing marker
NIS_MARKER = "# NIS Protocol AI routing"
idx = content.find(NIS_MARKER)
if idx < 0:
    print("ERROR: NIS marker not found")
    ssh.close()
    exit(1)

# Find line start
line_start = content.rfind('\n', 0, idx) + 1

# Find where the handle_chat function ends (next @app. decorator or async def at module level)
# Find the '}' closing the final return then the empty line before next @app
# Simpler: find the HTTP Routes section
http_marker = "# ── HTTP Routes"
if http_marker not in content:
    http_marker = "@app.get(\"/health\")"
idx_http = content.find(http_marker)

# The block to replace goes from line_start to idx_http (exclusive)
old_block = content[line_start:idx_http]
print(f"Old block length: {len(old_block)} chars")
print("Old block preview:")
print(old_block[:400])
print("...")

# The new clean block
NEW_BLOCK = '''    # NIS Protocol AI routing -> Ollama -> KB fallback
    # NIS rate limit (HTTP 429) is handled gracefully - falls back to local Ollama
    _nis_response = None
    for _ep, _body in [
        ("/chat/simple", {"message": message, "provider": None}),
        ("/chat/fixed",  {"message": message}),
    ]:
        try:
            async with httpx.AsyncClient(timeout=15.0) as _hc:
                _r = await _hc.post(f"{NIS_URL}{_ep}", json=_body)
                if _r.status_code == 200:
                    _d = _r.json()
                    _txt = (_d.get("response") or _d.get("content") or
                            _d.get("answer") or _d.get("text") or "")
                    _is_rate_limit = bool(_d.get("error")) or "rate limit" in str(_txt).lower()
                    if _txt and not _is_rate_limit:
                        _nis_response = {
                            "response": str(_txt)[:2000],
                            "action": "nis_agent",
                            "agent": _d.get("agent_used", _d.get("provider", "nis")),
                            "skill": "nis-protocol",
                        }
                        break
        except Exception as _e:
            log.debug("NIS %s: %s", _ep, _e)

    if _nis_response:
        return _nis_response

    # Ollama / KB offline fallback (always available)
    if OFFLINE_LLM_OK:
        try:
            _resp = await offline_chat(message)
            if _resp:
                return {
                    "response": _resp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "note": "NIS Protocol rate-limited or offline — using local Ollama/KB",
                }
        except Exception as _e:
            log.warning("offline_chat error: %s", _e)

    return {
        "response": (
            "Commands: status, snapshot, cosmos, wave, xarm home, "
            "open gripper, close gripper, lift, lower, offline. "
            "Type 'offline: <question>' to use local AI."
        ),
        "action": "help",
        "skills": [s["name"] for s in skills.get_all()],
    }

'''

new_content = content[:line_start] + NEW_BLOCK + content[idx_http:]

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(new_content)
print("\nPushed updated agent")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK', timeout=15)
print(f"Compile: {r[:80]}")

if 'COMPILE_OK' not in r:
    print("COMPILE ERROR - showing error location:")
    print(r)
    ssh.close()
    exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")

if status != 'active':
    print("LOGS:", run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat 2>/dev/null'))
    ssh.close()
    exit(1)

# Run all tests
print("\n" + "="*60)
print("  FULL INTEGRATION TEST")
print("="*60)

time.sleep(3)
tests = [
    ("System status", "system status"),
    ("General AI via Ollama", "explain inverse kinematics for a 6DOF robot arm"),
    ("Robotics KB", "what is the xarm gripper"),
    ("Cosmos vision", "what do you see"),
    ("Skills list", "what can you do"),
    ("Offline mode", "offline: how do I calibrate the Pi camera?"),
]

all_ok = True
for label, msg in tests:
    r = run(
        'curl -s --max-time 35 http://127.0.0.1:8085/agent/chat -X POST '
        '-H "Content-Type: application/json" '
        f'-d \'{{"message":"{msg}","session":"integration_test"}}\' 2>/dev/null',
        timeout=40
    )
    try:
        d = json.loads(r)
        action = d.get('action','?')
        resp = d.get('response','')[:100]
        ok_mark = "OK" if action not in ['help'] or 'Commands:' not in resp else "FALLBACK"
        print(f"\n  [{ok_mark}] {label}")
        print(f"  action={action} | {resp}")
    except Exception:
        all_ok = False
        print(f"\n  [ERR] {label}: {r[:80]}")

print()
print("="*60)
print("  Camera stream: http://192.168.1.163:8085/camera/stream")
print("  Dashboard:     http://192.168.1.163:8085/")
print("  Offline AI:    qwen2.5:0.5b (Ollama, no internet needed)")
print("="*60)

sftp.close()
ssh.close()
