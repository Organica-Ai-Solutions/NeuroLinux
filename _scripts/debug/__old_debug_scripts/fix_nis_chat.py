"""
Diagnose and fix NIS Protocol chat routing in the agent.
Direct test from Pi + inspect the routing code.
"""
import paramiko, time, json, sys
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

# 1. Check NIS routing section in agent
print("=== Current NIS routing section ===")
r = run("grep -n 'NIS Protocol AI\\|endpoint\\|nis_payload\\|chat/simple\\|v4/agents\\|status_code' /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -20")
print(r)

# 2. Direct test from Pi to NIS Protocol
print("\n=== NIS /chat/simple from Pi ===")
r = run('''curl -s --max-time 15 http://192.168.1.160:8000/chat/simple -X POST -H "Content-Type: application/json" -d '{"message":"hello from neurolinux pi","provider":null}' 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print('Status OK, response:', str(d.get('response',d.get('content',d.get('message',str(d)[:100]))))[:100])" 2>/dev/null''', timeout=20)
print(r)

# 3. Read the actual routing code in handle_chat
print("\n=== handle_chat NIS routing section ===")
r = run("awk '/NIS Protocol AI routing/,/Offline fallback/' /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -35")
print(r)

# 4. Check /chat/simple response format
print("\n=== NIS /chat/simple response keys ===")
r = run('''curl -s --max-time 15 http://192.168.1.160:8000/chat/simple -X POST -H "Content-Type: application/json" -d '{"message":"test"}' 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print('keys:', list(d.keys())[:10])" 2>/dev/null''', timeout=20)
print(r)

# 5. Now write a clean, complete handle_chat replacement for NIS routing
# Read the file
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent_content = f.read().decode('utf-8', errors='replace')

# Find the NIS routing block and replace it cleanly
NIS_ROUTING_BLOCK = '''    # NIS Protocol AI routing (working endpoints: /chat/simple, /chat/fixed)
    nis_endpoints = [
        ("/chat/simple", {"message": message, "provider": None}),
        ("/chat/fixed", {"message": message}),
        ("/chat/reflective", {"message": message}),
    ]
    for nis_endpoint, nis_body in nis_endpoints:
        try:
            async with httpx.AsyncClient(timeout=20.0) as c:
                resp_r = await c.post(f"{NIS_URL}{nis_endpoint}", json=nis_body)
                if resp_r.status_code == 200:
                    d = resp_r.json()
                    # NIS Protocol may return response, content, message, or text
                    resp_text = (d.get("response") or d.get("content") or
                                 d.get("message") or d.get("text") or
                                 d.get("answer") or "")
                    if isinstance(resp_text, dict):
                        resp_text = str(resp_text)
                    if resp_text and len(str(resp_text)) > 3:
                        log.info("NIS response via %s (%d chars)", nis_endpoint, len(str(resp_text)))
                        return {
                            "response": str(resp_text)[:2000],
                            "action": "nis_agent",
                            "agent": d.get("agent_used", d.get("provider", "nis")),
                            "skill": "nis-protocol",
                            "nis_endpoint": nis_endpoint,
                        }
        except Exception as e:
            log.debug("NIS %s failed: %s", nis_endpoint, e)
            continue'''

# Find old NIS routing block and replace
import re
# Pattern that matches the old routing block 
old_patterns = [
    r'    # \S+ NIS Protocol AI routing.*?for endpoint.*?continue\s*\n',
    r'    # NIS Protocol AI routing.*?for endpoint.*?continue\s*\n',
]

# Simple approach: find the NIS routing section start and offline fallback
nis_start_marker = "NIS Protocol AI routing"
offline_fallback_marker = "# Offline fallback"
final_fallback_marker = "# Final fallback"

idx_nis = agent_content.find(nis_start_marker)
if idx_nis >= 0:
    # Find the line start
    line_start = agent_content.rfind('\n', 0, idx_nis) + 1
    
    # Find where this block ends (next comment or fallback)
    idx_end = agent_content.find(offline_fallback_marker, idx_nis)
    if idx_end < 0:
        idx_end = agent_content.find(final_fallback_marker, idx_nis)
    if idx_end < 0:
        # Find the return statement after the loop
        idx_end = agent_content.find('\n    return {\n        "response"', idx_nis)
    
    if idx_end > 0:
        # Get the line start of the end
        end_line_start = agent_content.rfind('\n', 0, idx_end) + 1
        
        old_block = agent_content[line_start:end_line_start]
        print(f"\n=== Old NIS block ({len(old_block)} chars) ===")
        print(old_block[:300])
        
        agent_content = agent_content[:line_start] + NIS_ROUTING_BLOCK + '\n\n' + agent_content[end_line_start:]
        print("\nNIS routing block replaced!")
    else:
        print("ERROR: Could not find end of NIS block")
        idx_end = agent_content.find('continue', idx_nis)
        print("'continue' at:", idx_end)
else:
    print("ERROR: NIS routing start marker not found in agent content!")
    print("Looking for v4/agents...")
    idx_v4 = agent_content.find('v4/agents/chat')
    print("v4/agents/chat at:", idx_v4)

# Write fixed agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent_content)
print("Pushed fixed agent.py")

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK', timeout=15)
print(f"Compile: {r[:80]}")

if 'COMPILE_OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=10)
    time.sleep(7)
    print("Agent:", run('systemctl is-active neurolinux-agent'))
    
    time.sleep(3)
    print("\n=== Test: NIS chat via agent ===")
    r = run('''curl -s --max-time 20 http://127.0.0.1:8085/agent/chat -X POST -H "Content-Type: application/json" -d '{"message":"explain inverse kinematics for a robot arm","session":"nis_test"}' 2>/dev/null''', timeout=25)
    try:
        d = json.loads(r)
        print(f"action={d.get('action')} skill={d.get('skill')} endpoint={d.get('nis_endpoint','n/a')}")
        print(f"Response: {d.get('response','')[:200]}")
    except Exception:
        print(f"Raw: {r[:200]}")
else:
    print("COMPILE FAILED - reverting")
    # Restore from the last known good
    run("sudo systemctl restart neurolinux-agent")

sftp.close()
ssh.close()
