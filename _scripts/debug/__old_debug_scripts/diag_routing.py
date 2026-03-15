"""Diagnose agent NIS routing + ensure proper fallback chain."""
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

# Check current NIS routing + fallback code
print("=== NIS routing + fallback code (Pi) ===")
print(run("awk '/NIS Protocol AI routing/,/return \\{.*action.*help/' /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -50"))

# Check NIS rate limit status code
print("\n=== NIS /chat/simple HTTP status ===")
print(run("""python3 -c "
import urllib.request, json
try:
    req = urllib.request.Request('http://192.168.1.160:8000/chat/simple',
        data=json.dumps({'message':'test'}).encode(),
        headers={'Content-Type':'application/json'}, method='POST')
    r = urllib.request.urlopen(req, timeout=10)
    d = json.loads(r.read())
    print('HTTP 200:', list(d.keys()), '| resp:', str(d.get('response','')[:60] or d.get('message','')[:60]))
except urllib.request.HTTPError as e:
    print('HTTP', e.code, e.read()[:200])
except Exception as e:
    print('Error:', e)
" 2>/dev/null""", timeout=15))

# Test with NIS Protocol API key if any
print("\n=== NIS env vars ===")
print(run("systemctl show neurolinux-agent -p Environment 2>/dev/null"))
print(run("cat /opt/neurolinux/.env 2>/dev/null || echo no .env"))

# Write clean final routing that:
# 1. Tries NIS Protocol and handles rate limits
# 2. Falls back to Ollama
# 3. Returns clear responses

print("\n=== Writing clean NIS+Ollama routing ===")

# Read the Pi agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    content = f.read().decode('utf-8', errors='replace')

# Find and replace the NIS routing + offline fallback + final return
# Look for the section after the offline-mode-requested check
START_MARKER = "# NIS Protocol AI routing"
END_MARKER = "    return {\n        \"response\": \"Try:"

idx_start = content.find(START_MARKER)
idx_end = content.find(END_MARKER)

if idx_start > 0 and idx_end > 0:
    # Find the line start of START
    line_start = content.rfind('\n', 0, idx_start) + 1
    # Find the line end of END (the whole final return block)
    block_end_close = content.find('\n    }', idx_end)
    block_end_close = content.find('\n', block_end_close + 1)
    
    print(f"  Replacing chars {line_start}-{block_end_close}")
    
    NEW_NIS_BLOCK = '''    # NIS Protocol AI routing + Ollama fallback + final KB
    nis_response = None
    nis_endpoints_tried = []
    for _nis_ep, _nis_body in [
        ("/chat/simple", {"message": message, "provider": None}),
        ("/chat/fixed",  {"message": message}),
    ]:
        try:
            async with httpx.AsyncClient(timeout=18.0) as _c:
                _r = await _c.post(f"{NIS_URL}{_nis_ep}", json=_nis_body)
                nis_endpoints_tried.append((_nis_ep, _r.status_code))
                if _r.status_code == 200:
                    _d = _r.json()
                    # Accept any non-empty response that isn\'t a rate limit error
                    _txt = (_d.get("response") or _d.get("content") or
                            _d.get("answer") or _d.get("text") or "")
                    _is_error = bool(_d.get("error")) or "rate limit" in str(_txt).lower()
                    if _txt and not _is_error:
                        nis_response = {
                            "response": str(_txt)[:2000],
                            "action": "nis_agent",
                            "agent": _d.get("agent_used", _d.get("provider", "nis")),
                            "skill": "nis-protocol",
                            "nis_endpoint": _nis_ep,
                        }
                        break
        except Exception as _e:
            log.debug("NIS %s: %s", _nis_ep, _e)
            continue

    if nis_response:
        return nis_response

    # Offline LLM fallback (Ollama or KB — always available)
    if OFFLINE_LLM_OK:
        _offline_resp = await offline_chat(message)
        if _offline_resp:
            source = "ollama" if check_ollama() else "kb"
            return {
                "response": _offline_resp,
                "action": "offline_llm",
                "source": source,
                "skill": "nis-protocol",
                "nis_tried": nis_endpoints_tried,
            }

    # Final fallback
    return {
        "response": (
            "I can help with: status, snapshot, cosmos, wave, xarm home, "
            "open/close gripper, lift, lower. "
            "For general questions, try the \'offline\' command to use local AI."
        ),
        "action": "help",
        "skills": [s["name"] for s in skills.get_all()],
    }'''

    new_content = content[:line_start] + NEW_NIS_BLOCK + '\n' + content[block_end_close+1:]
    
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(new_content)
    print("  Pushed updated routing")
    
    r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK', timeout=15)
    print(f"  Compile: {r[:80]}")
    
    if 'COMPILE_OK' in r:
        run('sudo systemctl restart neurolinux-agent', timeout=10)
        time.sleep(7)
        print("  Agent:", run('systemctl is-active neurolinux-agent', timeout=5))
    else:
        print("  COMPILE FAILED - check errors")
else:
    print(f"  Markers not found: start={idx_start} end={idx_end}")

# Test everything
time.sleep(3)
print("\n=== Tests ===")

tests = [
    ("status", "status"),
    ("general AI (should use Ollama)", "explain inverse kinematics briefly"),
    ("offline explicit", "offline: what is the xarm gripper range?"),
    ("cosmos", "what do you see"),
]

for label, msg in tests:
    r = run(
        f'''curl -s --max-time 25 http://127.0.0.1:8085/agent/chat -X POST '''
        f'''-H "Content-Type: application/json" '''
        f'''-d '{{"message":"{msg}","session":"diag"}}' 2>/dev/null''',
        timeout=30
    )
    try:
        d = json.loads(r)
        print(f"\n  [{label}]")
        print(f"  action={d.get('action')} skill={d.get('skill')} source={d.get('source','')}")
        print(f"  {d.get('response','')[:130]}")
    except Exception:
        print(f"\n  [{label}] raw: {r[:100]}")

sftp.close()
ssh.close()
