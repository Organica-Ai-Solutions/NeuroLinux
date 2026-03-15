"""
Fix v3 issues:
1. HID concurrency lock - one connection at a time to hidraw3
2. Persistent arm singleton (open once, reuse)  
3. Fix preset chat NL matching
4. Fix seq_play return value
"""
import paramiko, time, sys, json, urllib.request, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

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

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# ── 1. Add asyncio lock and persistent arm singleton ─────────────────────────
# Find the existing get_arm() function in xarm_hid.py and improve the agent
# Instead, let's patch the AGENT to use a lock around all HID operations

OLD_SERVO_STATE = '''# ── Software servo state (position tracking since HID is write-only) ──────────
_servo_state = {i: 0.0 for i in range(1, 7)}   # servo_id -> current angle degrees
_servo_target = {i: 0.0 for i in range(1, 7)}   # servo_id -> target angle
_SERVO_LABELS = {1:"Base", 2:"Shoulder", 3:"Elbow", 4:"Wrist Pitch", 5:"Wrist Roll", 6:"Gripper"}'''

NEW_SERVO_STATE = '''# ── Software servo state (position tracking since HID is write-only) ──────────
_servo_state = {i: 0.0 for i in range(1, 7)}   # servo_id -> current angle degrees
_servo_target = {i: 0.0 for i in range(1, 7)}   # servo_id -> target angle
_SERVO_LABELS = {1:"Base", 2:"Shoulder", 3:"Elbow", 4:"Wrist Pitch", 5:"Wrist Roll", 6:"Gripper"}
_arm_lock = asyncio.Lock()   # Serialize all HID access to prevent EBUSY
_arm_instance = None          # Persistent XArmHID singleton


async def get_arm_safe():
    """Get (or reconnect) the persistent xArm instance. Must hold _arm_lock."""
    global _arm_instance
    port = get_xarm_port()
    if not port:
        return None
    if _arm_instance is None or not _arm_instance.connected:
        try:
            from xarm_hid import XArmHID
            _arm_instance = XArmHID(dev=port)
            _arm_instance.connect()
            log.info("xArm reconnected: %s", port)
        except Exception as e:
            log.warning("xArm connect failed: %s", e)
            _arm_instance = None
    return _arm_instance


async def arm_move_safe(servo_id, angle: float, speed: int = 800) -> bool:
    """Thread-safe single servo move."""
    async with _arm_lock:
        arm = await get_arm_safe()
        if not arm:
            return False
        if str(servo_id).lower() == "all":
            arm.move_all({i+1: angle for i in range(6)}, speed)
        else:
            arm.move(int(servo_id), float(angle), speed)
        _update_servo_state(servo_id, angle)
        return True


async def arm_move_all_safe(angles: dict, speed: int = 800) -> bool:
    """Thread-safe multi-servo move."""
    async with _arm_lock:
        arm = await get_arm_safe()
        if not arm:
            return False
        arm.move_all({int(k): float(v) for k, v in angles.items()}, speed)
        for k, v in angles.items():
            _update_servo_state(k, v)
        return True'''

if OLD_SERVO_STATE in agent:
    agent = agent.replace(OLD_SERVO_STATE, NEW_SERVO_STATE)
    print("Added arm lock + safe move functions ✓")
else:
    print("WARNING: could not find servo state block")

# ── 2. Update preset_move to use arm_move_all_safe ───────────────────────────
OLD_PRESET_MOVE = '''async def preset_move(name: str, speed: int = 900) -> dict:
    """Move to a named kinematic preset."""
    angles = PRESETS.get(name)
    if not angles:
        return {"ok": False, "error": f"Unknown preset '{name}'. Available: {list(PRESETS.keys())}"}
    port = get_xarm_port()
    if not port:
        return {"ok": False, "error": "xArm not connected"}
    if "hidraw" in port:
        from xarm_hid import XArmHID
        arm = XArmHID(dev=port); arm.connect()
        arm.move_all(angles, speed)
        arm.disconnect()
    else:
        for sid, ang in angles.items():
            xarm_do(sid, ang, speed)
    for sid, ang in angles.items():
        _update_servo_state(sid, ang)
    await bus.broadcast("hardware", {"type": "xarm", "action": f"preset:{name}",
                                      "angles": angles})
    return {"ok": True, "preset": name, "angles": angles}'''

NEW_PRESET_MOVE = '''async def preset_move(name: str, speed: int = 900) -> dict:
    """Move to a named kinematic preset."""
    angles = PRESETS.get(name)
    if not angles:
        return {"ok": False, "error": f"Unknown preset '{name}'. Available: {list(PRESETS.keys())}"}
    port = get_xarm_port()
    if not port:
        return {"ok": False, "error": "xArm not connected"}
    ok = await arm_move_all_safe(angles, speed)
    if not ok:
        return {"ok": False, "error": "Move failed - check arm connection"}
    await bus.broadcast("hardware", {"type": "xarm", "action": f"preset:{name}",
                                      "angles": angles})
    return {"ok": True, "preset": name, "angles": angles}'''

if OLD_PRESET_MOVE in agent:
    agent = agent.replace(OLD_PRESET_MOVE, NEW_PRESET_MOVE)
    print("Updated preset_move to use lock ✓")
else:
    print("WARNING: could not find preset_move")

# ── 3. Update seq_play to use arm_move_all_safe ───────────────────────────────
OLD_SEQ_PLAY_BODY = '''    executed = []
    if "hidraw" in port:
        from xarm_hid import XArmHID
        arm = XArmHID(dev=port)
        arm.connect()
        for step in steps:
            angles = step.get("angles", {})
            spd = speed_override or step.get("speed", 800)
            delay = step.get("delay", spd / 1000 + 0.15)
            arm.move_all({int(k): v for k, v in angles.items()}, spd)
            for sid, ang in angles.items():
                _update_servo_state(sid, ang)
            await asyncio.sleep(delay)
            executed.append(angles)
        arm.disconnect()
    else:
        for step in steps:
            angles = step.get("angles", {})
            spd = speed_override or step.get("speed", 800)
            for sid, ang in angles.items():
                xarm_do(int(sid), ang, spd)
                _update_servo_state(sid, ang)
            await asyncio.sleep(step.get("delay", 0.9))
            executed.append(angles)
    
    await bus.broadcast("hardware", {"type": "xarm", "action": "sequence_play",
                                      "steps": len(steps)})
    return {"ok": True, "steps_played": len(executed)}'''

NEW_SEQ_PLAY_BODY = '''    executed = []
    for step in steps:
        angles = step.get("angles", {})
        spd = speed_override or step.get("speed", 800)
        delay = step.get("delay", spd / 1000 + 0.15)
        ok = await arm_move_all_safe(angles, spd)
        if ok:
            executed.append(angles)
        await asyncio.sleep(delay)
    
    await bus.broadcast("hardware", {"type": "xarm", "action": "sequence_play",
                                      "steps": len(steps), "executed": len(executed)})
    return {"ok": True, "steps_played": len(executed), "total_steps": len(steps)}'''

if OLD_SEQ_PLAY_BODY in agent:
    agent = agent.replace(OLD_SEQ_PLAY_BODY, NEW_SEQ_PLAY_BODY)
    print("Updated seq_play to use lock ✓")
else:
    print("WARNING: could not find seq_play body")

# ── 4. Update xarm_do to use safe functions when possible ────────────────────
# Update /xarm/home, /xarm/stop, /xarm/move, /xarm/gripper to use arm_move_all_safe
OLD_EP_HOME = '''@app.post("/xarm/home")
async def ep_xarm_home(req: Request):
    """Move arm to home position."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"status": "error", "message": "xArm not found"})
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            arm.connect(); arm.home(1200); arm.disconnect()
        else:
            ok, msg = xarm_do("all", 0, 800)
            if not ok:
                return JSONResponse({"status": "error", "message": msg})
        await bus.broadcast("hardware", {"type": "xarm", "action": "home", "device": port})
        return JSONResponse({"status": "ok", "device": port})
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)})'''

NEW_EP_HOME = '''@app.post("/xarm/home")
async def ep_xarm_home(req: Request):
    """Move arm to home position."""
    result = await preset_move("home", 1000)
    if result["ok"]:
        await bus.broadcast("hardware", {"type": "xarm", "action": "home"})
        return JSONResponse({"status": "ok", "device": get_xarm_port()})
    return JSONResponse({"status": "error", "message": result.get("error", "Move failed")})'''

if OLD_EP_HOME in agent:
    agent = agent.replace(OLD_EP_HOME, NEW_EP_HOME)
    print("Updated /xarm/home endpoint ✓")
else:
    print("WARNING: could not find /xarm/home endpoint")

# Update /xarm/move to use arm_move_safe
OLD_XARM_MOVE_BODY = '''@app.post("/xarm/move")
async def xarm_move(request: Request):
    body = await request.json()
    ok, res = xarm_do(body.get("servo_id", "all"),
                      float(body.get("angle", 0)), int(body.get("speed", 500)))
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    await bus.broadcast("hardware", {"type": "xarm", "action": "move",
                                      "servo": body.get("servo_id"), "angle": body.get("angle")})
    return {"status": "ok", "servo_id": body.get("servo_id"), "angle": body.get("angle"), "port": res}'''

NEW_XARM_MOVE_BODY = '''@app.post("/xarm/move")
async def xarm_move(request: Request):
    body = await request.json()
    servo_id = body.get("servo_id", "all")
    angle = float(body.get("angle", 0))
    speed = int(body.get("speed", 800))
    port = get_xarm_port()
    if not port:
        raise HTTPException(status_code=503, detail="xArm not connected")
    if str(servo_id).lower() == "all":
        ok = await arm_move_all_safe({i+1: angle for i in range(6)}, speed)
    else:
        ok = await arm_move_safe(servo_id, angle, speed)
    if not ok:
        raise HTTPException(status_code=500, detail="Move failed")
    await bus.broadcast("hardware", {"type": "xarm", "action": "move",
                                      "servo": servo_id, "angle": angle})
    return {"status": "ok", "servo_id": servo_id, "angle": angle, "port": port}'''

if OLD_XARM_MOVE_BODY in agent:
    agent = agent.replace(OLD_XARM_MOVE_BODY, NEW_XARM_MOVE_BODY)
    print("Updated /xarm/move to use safe lock ✓")

# Update /xarm/gripper
OLD_GRIPPER = '''@app.post("/xarm/gripper")
async def xarm_gripper(request: Request):
    body = await request.json()
    action = body.get("action", "open")
    ok, res = xarm_do(6, 90 if action == "open" else 0, 500)
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    await bus.broadcast("hardware", {"type": "xarm", "action": f"gripper_{action}"})
    return {"status": "ok", "action": action}'''

NEW_GRIPPER = '''@app.post("/xarm/gripper")
async def xarm_gripper(request: Request):
    body = await request.json()
    action = body.get("action", "open")
    angle = 120 if action == "open" else 0
    ok = await arm_move_safe(6, angle, 600)
    if not ok:
        raise HTTPException(status_code=500, detail="Gripper failed")
    await bus.broadcast("hardware", {"type": "xarm", "action": f"gripper_{action}"})
    return {"status": "ok", "action": action}'''

if OLD_GRIPPER in agent:
    agent = agent.replace(OLD_GRIPPER, NEW_GRIPPER)
    print("Updated /xarm/gripper to use safe lock ✓")

# ── 5. Fix preset chat matching ───────────────────────────────────────────────
# The issue is "inspect" alone isn't matching. Let's improve matching.
OLD_PRESET_WORDS = '''    _preset_words = {"ready": "ready", "reach left": "reach_left", "reach right": "reach_right",
                     "reach forward": "reach", "inspect": "inspect", "look down": "inspect",
                     "pick zone": "pick_zone", "pick position": "pick_zone", "hover": "pick_zone",
                     "drop zone": "drop_zone", "high": "high", "max height": "high", "rest": "rest"}
    for phrase, pname in _preset_words.items():
        if phrase in ml:'''

NEW_PRESET_WORDS = '''    _preset_words = {
        "ready": "ready", "ready position": "ready", "stand by": "ready",
        "reach left": "reach_left", "turn left": "reach_left", "left side": "reach_left",
        "reach right": "reach_right", "turn right": "reach_right", "right side": "reach_right",
        "reach forward": "reach", "reach out": "reach", "extend": "reach",
        "inspect": "inspect", "look down": "inspect", "look at table": "inspect",
        "pick zone": "pick_zone", "pick position": "pick_zone", "hover": "pick_zone", "over table": "pick_zone",
        "drop zone": "drop_zone", "drop position": "drop_zone",
        "high position": "high", "max height": "high", "up high": "high",
        "rest position": "rest", "rest": "rest",
    }
    for phrase, pname in _preset_words.items():
        if phrase in ml and phrase not in ["rest"]:  # avoid "rest" matching too broadly
            break
        elif phrase == "rest" and ml.strip() in ["rest", "rest position"]:
            break
    else:
        pname = None
    if pname:'''

# Hmm, this logic is tricky. Let me just do a simpler replacement
# Find and fix the preset matching loop

# Actually simpler: just add more specific checks at the start of preset check
OLD_PRESET_CHECK = '''    for phrase, pname in _preset_words.items():
        if phrase in ml:
            result = await preset_move(pname)
            return {"response": f"Moved to '{pname}' preset: {result.get('angles',{})}",
                    "action": f"preset_{pname}", "ok": result["ok"], "skill": "xarm-control",
                    "preset": pname, "angles": result.get("angles", {})}'''

NEW_PRESET_CHECK = '''    for phrase, pname in _preset_words.items():
        if phrase in ml:
            result = await preset_move(pname)
            spd = f"{'✓' if result['ok'] else '✗'}"
            return {"response": f"Preset '{pname}' {spd}. Angles: {result.get('angles',{})}",
                    "action": f"preset_{pname}", "ok": result["ok"], "skill": "xarm-control",
                    "preset": pname, "angles": result.get("angles", {})}

    # Direct preset name match
    if ml.strip() in PRESETS:
        result = await preset_move(ml.strip())
        return {"response": f"Preset '{ml.strip()}' {'✓' if result['ok'] else '✗'}.",
                "action": f"preset_{ml.strip()}", "ok": result["ok"], "skill": "xarm-control",
                "preset": ml.strip(), "angles": result.get("angles", {})}'''

if OLD_PRESET_CHECK in agent:
    agent = agent.replace(OLD_PRESET_CHECK, NEW_PRESET_CHECK)
    print("Fixed preset direct name matching ✓")
else:
    print("WARNING: could not find preset check loop")

# ── Write + compile ───────────────────────────────────────────────────────────
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars) ✓")

(OVERLAY / 'neurolinux_agent.py').write_text(agent, encoding='utf-8')
print("Saved overlay ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if "OK" not in r:
    # Get exact error
    r2 = run('cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 -c "import ast; ast.parse(open(\"neurolinux_agent.py\").read())" 2>&1')
    print("Parse error:", r2[:300])
    sftp.close(); ssh.close(); sys.exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))
    sftp.close(); ssh.close(); sys.exit(1)

# Quick verify
def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

def post(p, b={}):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=d, headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

print("\nVerifying presets...")
for p in ['ready', 'inspect', 'home']:
    d = post(f'/xarm/preset/{p}', {'speed': 1000})
    print(f"  /xarm/preset/{p}: ok={d.get('ok')} {'✓' if d.get('ok') else '✗ '+str(d)}")
    time.sleep(1.5)

print("\nVerifying positions...")
d = get('/xarm/positions')
print(f"  positions: {d.get('positions')}")

sftp.close()
ssh.close()
print("\nFix complete!")
