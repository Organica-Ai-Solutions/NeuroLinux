"""Fix all remaining failures: arm_move_safe, response formats, NIS routing, help."""
import paramiko, time, sys, urllib.request, json, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ARM_SAFE = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\arm_safe_funcs.txt").read_text(encoding='utf-8')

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

def get(p, t=8):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=t).read())
    except Exception as e: return {'error': str(e)}

def post(p, body, t=20):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

print(f"Agent: {len(agent)} chars, {agent.count(chr(10))} lines")

# ── FIX 1: Inject arm_move_safe + arm_move_all_safe ───────────────────────────
# Insert after the PRESETS/preset_move section, before the _ACTION_MAP
if 'async def arm_move_safe' not in agent:
    # Insert before _ACTION_MAP or before handle_chat
    INSERT_MARKER = '# ── Cosmos → arm action mapping ─'
    if INSERT_MARKER not in agent:
        INSERT_MARKER = '# ── Main chat handler ─'
    ins_pt = agent.find(INSERT_MARKER)
    if ins_pt > 0:
        agent = agent[:ins_pt] + ARM_SAFE + '\n' + agent[ins_pt:]
        print(f"Injected arm_move_safe/all_safe ✓")
    else:
        print("WARNING: Cannot find insertion point for arm_move_safe")
else:
    print("arm_move_safe already defined")

# ── FIX 2: Fix /xarm/home to return ok=True ───────────────────────────────────
OLD_HOME_RETURN = 'return JSONResponse({"status": "ok", "device": get_xarm_port()})'
NEW_HOME_RETURN = 'return JSONResponse({"ok": True, "status": "ok", "device": get_xarm_port()})'
if OLD_HOME_RETURN in agent:
    agent = agent.replace(OLD_HOME_RETURN, NEW_HOME_RETURN)
    print("Fixed /xarm/home response ✓")

# ── FIX 3: Fix /xarm/gripper to return ok=True ────────────────────────────────
OLD_GRIP = '    return {"status": "ok", "action": action}\n\n@app.get("/xarm/status")'
NEW_GRIP = '    _update_servo_state(6, 120 if action == "open" else 0)\n    return {"ok": True, "status": "ok", "action": action, "angle": angle}\n\n@app.get("/xarm/status")'
if '    return {"status": "ok", "action": action}' in agent:
    # More careful replacement - only in the gripper endpoint
    grip_idx = agent.find('"/xarm/gripper"')
    if grip_idx > 0:
        # Find the specific return in this function
        func_start = agent.rfind('\n@app', 0, grip_idx) + 1
        func_end = agent.find('\n@app', grip_idx + 10)
        func_block = agent[func_start:func_end]
        new_block = func_block.replace(
            '    return {"status": "ok", "action": action}',
            '    _update_servo_state(6, angle)\n    return {"ok": True, "status": "ok", "action": action, "angle": angle}'
        )
        agent = agent[:func_start] + new_block + agent[func_end:]
        print("Fixed /xarm/gripper response ✓")

# ── FIX 4: Fix NIS routing - wrap NIS calls in try/except, ensure response field ─
# The issue is likely that NIS server is on 192.168.1.160 (the NIS_Protocol server on this PC)
# and it may be returning something unexpected. Let's find the NIS routing block and add better error handling.
NIS_BLOCK_MARKER = '    # NIS Protocol AI routing -> Ollama -> KB fallback'
if NIS_BLOCK_MARKER in agent:
    # The NIS block + handle_chat end
    nis_idx = agent.find(NIS_BLOCK_MARKER)
    # Find the fallback at the end of handle_chat
    old_fallback = '''    return {
        "response": (
            "Commands: status, snapshot, cosmos, wave, xarm home, "
            "open gripper, close gripper, lift, lower, offline. "
            "Type 'offline: <question>' to use local AI."
        ),
        "action": "help",
        "skills": [s["name"] for s in skills.get_all()],
    }'''
    new_fallback = '''    # Final fallback: try Ollama before returning help message
    if OFFLINE_LLM_OK:
        try:
            _final_resp = await offline_chat(message)
            if _final_resp:
                return {
                    "response": _final_resp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "note": "answered by local AI",
                }
        except Exception:
            pass
    return {
        "response": (
            "I can help with: status, snapshot, cosmos, wave, xarm home, "
            "open/close gripper, lift, lower, ready/inspect/reach positions. "
            "Type 'offline: <question>' to use local AI."
        ),
        "action": "help",
        "skills": [s["name"] for s in skills.get_all()],
    }'''
    if old_fallback in agent:
        agent = agent.replace(old_fallback, new_fallback)
        print("Fixed help fallback with Ollama ✓")

# ── FIX 5: Fix "what can you do" routing in handle_chat ──────────────────────
# The issue is that "skills" and "what can you do" handler has a try/except scope bug
# Look at line ~531 where "skills" handler starts
old_help_check = '    if any(x in ml for x in ["skills", "what can you do", "help"]):'
new_help_check = '    if any(x in ml for x in ["skills", "what can you do", "help", "capabilities", "commands"]):'
if old_help_check in agent:
    agent = agent.replace(old_help_check, new_help_check)
    print("Fixed help trigger words ✓")

# ── FIX 6: Fix the broken devices block (try/except scope issue around line 513-529) ─
# The "devices" block has broken indentation - the try: is inside the if but code isn't
# Let's find and fix it
OLD_DEVICES_BLOCK = '''    if any(x in ml for x in ["devices", "hardware", "list"]):
        usb = []
    try:
        import glob as _g2
        for _hr in _g2.glob('/sys/class/hidraw/hidraw*'):
            try:
                if '00000483' in open(_hr+'/device/uevent').read() and '00005750' in open(_hr+'/device/uevent').read():
                    usb.append('/dev/'+os.path.basename(_hr))
            except Exception: pass
        if not usb:
            usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    except Exception:
        pass
        cam = get_camera_info()
        parts = (["xArm: " + usb[0]] if usb else []) + ([f"Camera: {cam['type']}"] if cam.get("available") else [])
        return {"response": "Hardware: " + (", ".join(parts) or "None detected"),
                "action": "list_devices", "xarm": usb, "camera": cam, "skill": "system-monitor"}'''

NEW_DEVICES_BLOCK = '''    if any(x in ml for x in ["devices", "hardware", "list devices", "list hardware"]):
        usb = []
        try:
            import glob as _g2
            for _hr in _g2.glob('/sys/class/hidraw/hidraw*'):
                try:
                    evt = open(_hr+'/device/uevent').read()
                    if '00000483' in evt and '00005750' in evt:
                        usb.append('/dev/'+os.path.basename(_hr))
                except Exception:
                    pass
            if not usb:
                usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        except Exception:
            pass
        cam = get_camera_info()
        parts = (["xArm: " + usb[0]] if usb else []) + ([f"Camera: {cam['type']}"] if cam.get("available") else [])
        return {"response": "Hardware: " + (", ".join(parts) or "None detected"),
                "action": "list_devices", "xarm": usb, "camera": cam, "skill": "system-monitor"}'''

if OLD_DEVICES_BLOCK in agent:
    agent = agent.replace(OLD_DEVICES_BLOCK, NEW_DEVICES_BLOCK)
    print("Fixed devices block indentation ✓")
else:
    print("Devices block not found with old pattern - checking alt")
    # Look for the broken try: at wrong indentation
    if '    if any(x in ml for x in ["devices", "hardware", "list"]):\n        usb = []\n    try:' in agent:
        agent = agent.replace(
            '    if any(x in ml for x in ["devices", "hardware", "list"]):\n        usb = []\n    try:',
            '    if any(x in ml for x in ["devices", "hardware", "list devices"]):\n        usb = []\n        try:'
        )
        print("Fixed try: indentation ✓")

# ── FIX 7: Fix /xarm/stop to return ok=True ───────────────────────────────────
OLD_STOP = '''@app.post("/xarm/stop")
async def ep_xarm_stop(req: Request):'''
if OLD_STOP in agent:
    stop_idx = agent.find(OLD_STOP)
    stop_end = agent.find('\n\n\n@app', stop_idx + 10)
    if stop_end < 0: stop_end = agent.find('\n\n@app', stop_idx + 10)
    old_stop_block = agent[stop_idx:stop_end]
    # Check if it has proper ok field
    if '"ok"' not in old_stop_block and 'ok' not in old_stop_block:
        new_stop_block = old_stop_block.rstrip()
        # Find the return statement and add ok
        new_stop_block = new_stop_block.replace(
            'return {"status": "stopped"}',
            'return {"ok": True, "status": "stopped"}'
        )
        agent = agent[:stop_idx] + new_stop_block + agent[stop_end:]
        print("Fixed /xarm/stop response ✓")

# Write updated agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars, {agent.count(chr(10))} lines) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:200]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=12)
    time.sleep(10)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")

    print("\n=== Verification ===")
    tests = [
        ('POST /agent/chat status',        lambda: post('/agent/chat',{'message':'status'}),           lambda r: r.get('action')=='status'),
        ('POST /agent/chat what can you do',lambda: post('/agent/chat',{'message':'what can you do'}), lambda r: r.get('action')=='help'),
        ('POST /agent/chat hello robot',   lambda: post('/agent/chat',{'message':'hello robot arm'},t=25), lambda r: bool(r.get('response'))),
        ('POST /xarm/move',                lambda: post('/xarm/move',{'servo_id':2,'angle':90,'speed':800}), lambda r: r.get('ok')),
        ('POST /xarm/gripper',             lambda: post('/xarm/gripper',{'action':'open'}),            lambda r: r.get('ok')),
        ('POST /xarm/home',                lambda: post('/xarm/home',{}),                              lambda r: r.get('ok')),
        ('POST /xarm/stop',                lambda: post('/xarm/stop',{}),                              lambda r: r.get('ok') or r.get('status')=='stopped'),
    ]
    for name, fn, check in tests:
        r2 = fn()
        ok = check(r2) if 'error' not in r2 else False
        print(f"  {'✓' if ok else '✗'} {name}: {str(r2)[:80]}")
else:
    print(f"COMPILE ERROR: {r[:500]}")
    import re
    m = re.search(r'line (\d+)', r)
    if m:
        ln = int(m.group(1))
        lines = agent.split('\n')
        for i, l in enumerate(lines[max(0,ln-5):ln+5], start=max(1,ln-4)):
            print(f"  {i}: {l}")

sftp.close()
ssh.close()
