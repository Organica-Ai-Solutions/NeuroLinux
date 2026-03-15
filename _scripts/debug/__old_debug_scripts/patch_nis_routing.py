"""
Patch neurolinux_agent.py:
1. Fix NIS Protocol chat routing (use /chat/simple)
2. Push to Pi and restart
3. Fix docker.service enable 
4. Add swap for memory pressure
"""
import paramiko, time, json, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY_PATH = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\neurolinux_agent.py")

# ── 1. Patch the overlay file ──────────────────────────────────────────────
content = OVERLAY_PATH.read_text(encoding='utf-8')

OLD = '''    # \u2500\u2500 NIS Protocol AI routing \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    for endpoint in ["/v4/agents/chat", "/api/chat"]:
        try:
            async with httpx.AsyncClient(timeout=20.0) as c:
                r = await c.post(f"{NIS_URL}{endpoint}", json={
                    "message": message,
                    "context": {**ctx, "device": "neurolinux-pi",
                                "skills": [s["name"] for s in skills.get_all()]},
                })'''

NEW = '''    # \u2500\u2500 NIS Protocol AI routing \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500
    # Actual NIS Protocol routes: /chat/simple, /chat/reflective, /chat/fixed
    for endpoint, nis_payload in [
        ("/chat/simple", {
            "message": message,
            "provider": None,
            "context": {**ctx, "device": "neurolinux-pi",
                        "skills": [s["name"] for s in skills.get_all()]},
        }),
        ("/chat/fixed", {
            "message": message,
            "context": {**ctx, "device": "neurolinux-pi"},
        }),
    ]:
        try:
            async with httpx.AsyncClient(timeout=20.0) as c:
                r = await c.post(f"{NIS_URL}{endpoint}", json=nis_payload)'''

if OLD in content:
    content = content.replace(OLD, NEW)
    # Also need to fix the variable name from `json={...}` to `json=payload` in one more place
    # The rest of the loop still references the old json dict inline - need to check
    OVERLAY_PATH.write_text(content, encoding='utf-8')
    print("Patched overlay neurolinux_agent.py: NIS routing fixed")
else:
    # Try fuzzy match
    if '"/v4/agents/chat"' in content:
        # Replace just the endpoint list
        content = content.replace(
            'for endpoint in ["/v4/agents/chat", "/api/chat"]:',
            'for endpoint, nis_payload in [("/chat/simple",{"message":message,"provider":None,"context":{**ctx,"device":"neurolinux-pi","skills":[s["name"] for s in skills.get_all()]}}),("/chat/fixed",{"message":message,"context":{**ctx,"device":"neurolinux-pi"}})]:'
        )
        # Fix the json= call to use nis_payload
        content = content.replace(
            'r = await c.post(f"{NIS_URL}{endpoint}", json={\n                    "message": message,\n                    "context": {**ctx, "device": "neurolinux-pi",\n                                "skills": [s["name"] for s in skills.get_all()]},\n                })',
            'r = await c.post(f"{NIS_URL}{endpoint}", json=nis_payload)'
        )
        OVERLAY_PATH.write_text(content, encoding='utf-8')
        print("Patched (fuzzy) overlay neurolinux_agent.py")
    else:
        print("ERROR: Could not find NIS routing section to patch!")
        print("Searching for marker...")
        idx = content.find('v4/agents/chat')
        if idx >= 0:
            print("Found at char", idx, ":", repr(content[idx-50:idx+100]))

# ── 2. Also fix the live Pi file via paramiko ─────────────────────────────
print("\nConnecting to Pi...")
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

# Read Pi's agent file, patch it
print("Reading Pi agent file...")
pi_agent = run("cat /opt/neurolinux/neurolinux_agent.py", timeout=10)
if 'v4/agents/chat' in pi_agent:
    pi_patched = pi_agent.replace(
        'for endpoint in ["/v4/agents/chat", "/api/chat"]:',
        'for endpoint, nis_payload in [("/chat/simple",{"message":message,"provider":None,"context":{**ctx,"device":"neurolinux-pi","skills":[s["name"] for s in skills.get_all()]}}),("/chat/fixed",{"message":message,"context":{**ctx,"device":"neurolinux-pi"}})]:'
    )
    # Fix the json payload reference
    old_payload = '''"message": message,
                    "context": {**ctx, "device": "neurolinux-pi",
                                "skills": [s["name"] for s in skills.get_all()]},
                })'''
    new_payload = '''json=nis_payload
                })'''
    if old_payload in pi_patched:
        pi_patched = pi_patched.replace(
            '                r = await c.post(f"{NIS_URL}{endpoint}", json={\n                    "message": message,\n                    "context": {**ctx, "device": "neurolinux-pi",\n                                "skills": [s["name"] for s in skills.get_all()]},\n                })',
            '                r = await c.post(f"{NIS_URL}{endpoint}", json=nis_payload)'
        )
    
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(pi_patched)
    print("Pushed patched agent to Pi")
    
    # Compile check
    r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK')
    print(f"Compile: {r[:80]}")
    
    if 'COMPILE_OK' in r:
        run('sudo systemctl restart neurolinux-agent', timeout=10)
        time.sleep(6)
        print("Agent restart:", run('systemctl is-active neurolinux-agent', timeout=5))
    else:
        # Compile failed - restore original from overlay
        print("Compile failed! Restoring from overlay...")
        original = OVERLAY_PATH.read_bytes()
        with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'wb') as f:
            f.write(original)
        run('sudo systemctl restart neurolinux-agent', timeout=10)
else:
    print("Pi agent already has correct routing or different version")

# ── 3. Test NIS Protocol /chat/simple ─────────────────────────────────────
print("\nTesting NIS Protocol /chat/simple...")
r = run('curl -s --max-time 15 http://192.168.1.160:8000/chat/simple -X POST -H "Content-Type: application/json" -d \'{"message":"hello, what can you do for robot arm control?"}\' 2>/dev/null', timeout=20)
try:
    d = json.loads(r)
    resp = d.get('response') or d.get('content') or d.get('message') or str(d)[:200]
    print(f"NIS response: {str(resp)[:200]}")
except Exception:
    print(f"Raw: {r[:200]}")

# ── 4. Enable Docker ───────────────────────────────────────────────────────
print("\nFixing Docker service...")
print(run("sudo systemctl enable docker 2>&1 | head -3"))
print(run("sudo systemctl start docker 2>&1 | head -2"))
time.sleep(3)
print("Docker:", run("systemctl is-active docker"))

# ── 5. Add swap space for Ollama memory ───────────────────────────────────
print("\nChecking swap...")
swap_info = run("free -h | grep Swap")
print(f"Current swap: {swap_info}")
swap_total = run("free | grep Swap | awk '{print $2}'")
if int(swap_total.strip() or '0') < 500000:  # Less than 500MB swap
    print("Adding 1GB swap file...")
    print(run("sudo fallocate -l 1G /swapfile 2>&1 || sudo dd if=/dev/zero of=/swapfile bs=1M count=1024 2>&1 | tail -1"))
    print(run("sudo chmod 600 /swapfile && sudo mkswap /swapfile 2>&1 | tail -1"))
    print(run("sudo swapon /swapfile 2>&1"))
    # Make permanent
    fstab = run("cat /etc/fstab | grep swapfile")
    if not fstab:
        run("echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab")
    print("Swap after:", run("free -h | grep Swap"))
else:
    print("Swap already configured")

# ── 6. Test agent chat against real NIS ───────────────────────────────────
print("\nTesting full chat pipeline (NIS Protocol)...")
time.sleep(3)
r = run('''curl -s --max-time 20 http://127.0.0.1:8085/agent/chat -X POST -H "Content-Type: application/json" -d '{"message":"hello, what AI capabilities do you have?","session":"test_nis"}' 2>/dev/null''', timeout=25)
try:
    d = json.loads(r)
    print(f"Action: {d.get('action')} | Skill: {d.get('skill')}")
    print(f"Response: {d.get('response','')[:200]}")
except Exception:
    print(f"Raw: {r[:200]}")

sftp.close()
ssh.close()
print("\nDone!")
