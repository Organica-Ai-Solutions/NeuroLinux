"""
Deploy the full Camera → Cosmos → xArm agentic loop.
Adds:
  - /camera/cosmos-arm  (full embodiment endpoint)
  - Improved NL arm command parsing in handle_chat
  - Dashboard: Cosmos Arm Control button + action log
"""
import paramiko, time, sys, pathlib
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

print(f"Agent: {len(agent)} chars")

# ─── 1. Add cosmos-arm endpoint and arm_execute helper ───────────────────────
COSMOS_ARM_CODE = '''

# ── Cosmos → xArm action mapping ──────────────────────────────────────────────
# Maps Cosmos action_recommendations keywords to xArm servo sequences
_ACTION_MAP = {
    # Pick/grab actions
    "pick_up":       [{"servo_id": 2, "angle": 60}, {"servo_id": 3, "angle": 90}, {"servo_id": 6, "angle": 0}],
    "grab":          [{"servo_id": 6, "angle": 0}],
    "grasp":         [{"servo_id": 6, "angle": 0}],
    "grip":          [{"servo_id": 6, "angle": 0}],
    "release":       [{"servo_id": 6, "angle": 120}],
    "drop":          [{"servo_id": 6, "angle": 120}],
    "open_gripper":  [{"servo_id": 6, "angle": 120}],
    "close_gripper": [{"servo_id": 6, "angle": 0}],
    # Arm motion
    "extend_arm":    [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90}],
    "reach":         [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90}],
    "reach_forward": [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90}],
    "lift":          [{"servo_id": 2, "angle": 60}, {"servo_id": 3, "angle": 120}],
    "raise_arm":     [{"servo_id": 3, "angle": 120}],
    "lower_arm":     [{"servo_id": 3, "angle": 30}],
    "lower":         [{"servo_id": 3, "angle": 30}],
    "move_up":       [{"servo_id": 3, "angle": 120}],
    "move_down":     [{"servo_id": 3, "angle": 30}],
    "retract":       [{"servo_id": 2, "angle": 0}, {"servo_id": 3, "angle": 0}],
    # Base rotation
    "move_left":     [{"servo_id": 1, "angle": 60}],
    "rotate_left":   [{"servo_id": 1, "angle": 60}],
    "turn_left":     [{"servo_id": 1, "angle": 60}],
    "move_right":    [{"servo_id": 1, "angle": 180}],
    "rotate_right":  [{"servo_id": 1, "angle": 180}],
    "turn_right":    [{"servo_id": 1, "angle": 180}],
    "center":        [{"servo_id": 1, "angle": 120}],
    # Wrist
    "tilt_wrist":    [{"servo_id": 4, "angle": 90}],
    "wrist_up":      [{"servo_id": 4, "angle": 120}],
    "wrist_down":    [{"servo_id": 4, "angle": 60}],
    # Sequences
    "home":          "home",
    "wave":          "wave",
    "pick_place":    "pick",
    "scan":          [{"servo_id": 1, "angle": 60}, {"servo_id": 1, "angle": 120},
                      {"servo_id": 1, "angle": 180}, {"servo_id": 1, "angle": 120}],
    "inspect":       [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 60},
                      {"servo_id": 4, "angle": 90}],
    "point":         [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90},
                      {"servo_id": 4, "angle": 120}],
}


def _normalize_action(action: str) -> str:
    """Normalize an action string to a key in _ACTION_MAP."""
    a = action.lower().strip().replace(" ", "_").replace("-", "_")
    if a in _ACTION_MAP:
        return a
    # Fuzzy match
    for key in _ACTION_MAP:
        if key in a or a in key:
            return key
    return None


async def arm_execute_action(action: str, speed: int = 800) -> dict:
    """Execute a single Cosmos action on the xArm. Returns result dict."""
    key = _normalize_action(action)
    if not key:
        return {"action": action, "executed": False, "reason": "unknown action"}
    
    steps = _ACTION_MAP[key]
    port = get_xarm_port()
    if not port:
        return {"action": action, "executed": False, "reason": "xArm not connected"}
    
    try:
        if steps == "home":
            ok, _ = xarm_do("all", 0, 1000)
            return {"action": action, "executed": ok, "type": "home"}
        
        elif steps == "wave":
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                arm.connect(); arm.wave(); arm.disconnect()
            return {"action": action, "executed": True, "type": "wave"}
        
        elif steps == "pick":
            # Pick sequence: reach → lower → grip → lift
            for sid, ang, spd in [(2, 60, speed), (3, 90, speed), (6, 120, 500),
                                   (3, 45, speed), (6, 0, 500), (3, 90, speed)]:
                xarm_do(sid, ang, spd)
                await asyncio.sleep(spd / 1000 + 0.15)
            return {"action": action, "executed": True, "type": "sequence"}
        
        else:
            # Execute step list
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                arm.connect()
                for step in steps:
                    arm.move(step["servo_id"], step["angle"], speed)
                    await asyncio.sleep(speed / 1000 + 0.1)
                arm.disconnect()
            else:
                for step in steps:
                    xarm_do(step["servo_id"], step["angle"], speed)
                    await asyncio.sleep(speed / 1000 + 0.1)
            return {"action": action, "executed": True,
                    "servos": [s["servo_id"] for s in steps]}
    except Exception as e:
        log.error("arm_execute_action %s: %s", action, e)
        return {"action": action, "executed": False, "reason": str(e)}


@app.post("/camera/cosmos-arm")
async def camera_cosmos_arm(request: Request):
    """
    Full embodiment loop: Camera snapshot → Cosmos analysis → xArm execution.
    
    Request body (all optional):
      query:      What Cosmos should look for (default: analyze scene for robot actions)
      execute:    Whether to actually move the arm (default: true)
      speed:      Arm movement speed in ms (default: 800)
      max_actions: Max number of actions to execute (default: 3)
    """
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    
    query = body.get("query", "Analyze the scene. What objects are present and what should a robot arm do to interact with them?")
    execute = body.get("execute", True)
    speed = int(body.get("speed", 800))
    max_actions = int(body.get("max_actions", 3))
    
    log.info("Cosmos-Arm loop: execute=%s speed=%s", execute, speed)
    
    # Step 1: Get camera frame
    frame = capture_b64(quality=80)
    if not frame:
        return JSONResponse({"error": "Camera unavailable", "step": "capture"}, status_code=503)
    
    # Step 2: Send to Cosmos via NIS Protocol
    cosmos_result = await cosmos_analyze(query)
    if "error" in cosmos_result:
        return JSONResponse({
            "error": cosmos_result["error"],
            "step": "cosmos",
            "image_base64": frame,
        }, status_code=200)  # Return 200 so dashboard can still show image
    
    # Step 3: Parse action recommendations
    recommendations = cosmos_result.get("action_recommendations", [])
    scene_desc = cosmos_result.get("scene_description", "")
    confidence = cosmos_result.get("confidence", 0)
    
    log.info("Cosmos: %d actions | conf=%.2f | scene=%s",
             len(recommendations), confidence, scene_desc[:60])
    
    # Step 4: Execute on arm (if enabled and arm connected)
    arm_port = get_xarm_port()
    executed_actions = []
    skipped_actions = []
    
    if execute and arm_port and recommendations:
        # Broadcast that we're starting arm execution
        await bus.broadcast("cosmos_arm", {
            "phase": "start",
            "actions": recommendations[:max_actions],
            "confidence": confidence,
        })
        
        for action in recommendations[:max_actions]:
            result = await arm_execute_action(action, speed)
            if result["executed"]:
                executed_actions.append(result)
                await bus.broadcast("hardware", {
                    "type": "xarm", "action": action,
                    "source": "cosmos", "confidence": confidence,
                })
                await asyncio.sleep(0.3)  # Brief pause between actions
            else:
                skipped_actions.append(result)
                log.debug("Skipped action %s: %s", action, result.get("reason"))
        
        await bus.broadcast("cosmos_arm", {
            "phase": "done",
            "executed": len(executed_actions),
            "skipped": len(skipped_actions),
        })
    elif not arm_port:
        log.warning("Cosmos-Arm: arm not connected, skipping execution")
    
    response = {
        "image_base64": frame,
        "scene_description": scene_desc,
        "confidence": confidence,
        "action_recommendations": recommendations,
        "arm": {
            "connected": bool(arm_port),
            "device": arm_port,
            "executed": len(executed_actions) if execute else 0,
            "actions_run": [a["action"] for a in executed_actions],
            "actions_skipped": [a["action"] for a in skipped_actions],
        },
        "cosmos": cosmos_result,
    }
    
    # Broadcast full result via WebSocket for real-time dashboard update
    await bus.broadcast("cosmos", {
        "scene_description": scene_desc,
        "recommendations": recommendations,
        "confidence": confidence,
        "arm_executed": [a["action"] for a in executed_actions],
    })
    
    return JSONResponse(response)

'''

# Find insertion point: before /camera/cosmos endpoint
idx = agent.find('\n@app.post("/camera/cosmos")')
if idx > 0:
    agent = agent[:idx] + COSMOS_ARM_CODE + agent[idx:]
    print("Inserted cosmos-arm endpoint ✓")
else:
    # Fallback: before xArm endpoints
    idx = agent.find('\n# ── xArm endpoints')
    if idx > 0:
        agent = agent[:idx] + COSMOS_ARM_CODE + agent[idx:]
        print("Inserted cosmos-arm (fallback) ✓")
    else:
        print("ERROR: could not find insertion point")

# ─── 2. Improve handle_chat NL arm commands ───────────────────────────────────
# Find and enhance the arm command section - add Cosmos-arm integration
OLD_COSMOS_CHAT = '''    if any(x in ml for x in ["cosmos", "what do you see", "analyze", "scene"]):
        result = await cosmos_analyze(message)
        return {**result, "action": "cosmos_vision", "skill": "camera-cosmos"}'''

NEW_COSMOS_CHAT = '''    if any(x in ml for x in ["cosmos arm", "arm control", "let cosmos", "autonomous"]):
        # Full embodiment loop
        result_ep = await camera_cosmos_arm(Request(scope={"type":"http","headers":[],"method":"POST","query_string":b""}))
        data = json.loads(result_ep.body)
        n = data.get("arm", {}).get("executed", 0)
        actions = data.get("arm", {}).get("actions_run", [])
        scene = data.get("scene_description", "")
        return {"response": f"Cosmos analyzed: {scene[:100]}. Executed {n} arm action(s): {', '.join(actions) or 'none'}.",
                "action": "cosmos_arm", "skill": "camera-cosmos", **data}

    if any(x in ml for x in ["cosmos", "what do you see", "analyze", "scene"]):
        result = await cosmos_analyze(message)
        return {**result, "action": "cosmos_vision", "skill": "camera-cosmos"}'''

if OLD_COSMOS_CHAT in agent:
    agent = agent.replace(OLD_COSMOS_CHAT, NEW_COSMOS_CHAT)
    print("Updated cosmos chat handler ✓")
else:
    print("WARNING: Could not find cosmos chat handler")

# ─── 3. Improve xarm NL parsing: add "pick up", "grab", "reach", "rotate" ────
OLD_LIFT = '''    if any(x in ml for x in ["lift", "raise", "arm up"]):
        ok, res = xarm_do(3, 90, 600)
        return {"response": "Arm raised." if ok else f"Error: {res}", "action": "xarm_lift", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["lower", "arm down"]):
        ok, res = xarm_do(3, 0, 600)
        return {"response": "Arm lowered." if ok else f"Error: {res}", "action": "xarm_lower", "ok": ok, "skill": "xarm-control"}'''

NEW_LIFT = '''    if any(x in ml for x in ["lift", "raise", "arm up"]):
        ok, res = xarm_do(3, 120, 700)
        return {"response": "Arm raised." if ok else f"Error: {res}", "action": "xarm_lift", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["lower", "arm down"]):
        ok, res = xarm_do(3, 30, 700)
        return {"response": "Arm lowered." if ok else f"Error: {res}", "action": "xarm_lower", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["reach", "extend", "forward"]):
        port = get_xarm_port()
        if port and "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port); arm.connect()
            arm.move(2, 90, 800); await asyncio.sleep(0.9)
            arm.move(3, 90, 800); arm.disconnect()
        return {"response": "Arm extended forward.", "action": "xarm_reach", "ok": True, "skill": "xarm-control"}

    if any(x in ml for x in ["rotate left", "turn left", "left"]) and any(x in ml for x in ["arm", "base", "rotate", "turn"]):
        ok, res = xarm_do(1, 60, 700)
        return {"response": "Base rotated left." if ok else f"Error: {res}", "action": "xarm_rotate", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["rotate right", "turn right", "right"]) and any(x in ml for x in ["arm", "base", "rotate", "turn"]):
        ok, res = xarm_do(1, 180, 700)
        return {"response": "Base rotated right." if ok else f"Error: {res}", "action": "xarm_rotate", "ok": ok, "skill": "xarm-control"}

    if any(x in ml for x in ["grab", "pick up", "pick", "grasp"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not connected.", "action": "xarm_grab", "ok": False}
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port); arm.connect()
                arm.move(2, 60, 800); await asyncio.sleep(1.0)
                arm.move(3, 90, 800); await asyncio.sleep(1.0)
                arm.grip(False); await asyncio.sleep(0.7)   # open
                arm.move(3, 45, 700); await asyncio.sleep(0.9)  # lower
                arm.grip(True); await asyncio.sleep(0.7)    # grab
                arm.move(3, 90, 800); await asyncio.sleep(1.0)  # lift
                arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "grab"})
            return {"response": "Pick sequence executed: reached, lowered, grabbed, and lifted.", "action": "xarm_grab", "ok": True, "skill": "xarm-control"}
        except Exception as e:
            return {"response": f"Grab error: {e}", "action": "xarm_grab", "ok": False}'''

if OLD_LIFT in agent:
    agent = agent.replace(OLD_LIFT, NEW_LIFT)
    print("Enhanced NL arm commands ✓")
else:
    print("WARNING: Could not find lift handler")

# ─── 4. Fix the /xarm/sequence endpoint to use HID ───────────────────────────
OLD_SEQ = '''@app.post("/xarm/sequence")
async def xarm_sequence(request: Request):
    body = await request.json()
    steps = body.get("steps", [])
    for step in steps:
        xarm_do(step.get("servo", step.get("servo_id", "all")),
                float(step.get("angle", 0)),
                int(step.get("speed", 500)))
        delay = step.get("delay", 0.5)
        await asyncio.sleep(delay)
    return {"status": "ok", "steps": len(steps)}'''

NEW_SEQ = '''@app.post("/xarm/sequence")
async def xarm_sequence(request: Request):
    body = await request.json()
    steps = body.get("steps", [])
    port = get_xarm_port()
    if not port:
        return JSONResponse({"status": "error", "message": "xArm not found"})
    
    if port and "hidraw" in port:
        from xarm_hid import XArmHID
        arm = XArmHID(dev=port)
        arm.connect()
        for step in steps:
            sid = step.get("servo", step.get("servo_id", "all"))
            ang = float(step.get("angle", 0))
            spd = int(step.get("speed", 700))
            if str(sid).lower() == "all":
                arm.move_all({i+1: ang for i in range(6)}, spd)
            else:
                arm.move(int(sid), ang, spd)
            await asyncio.sleep(step.get("delay", spd/1000 + 0.1))
        arm.disconnect()
    else:
        for step in steps:
            xarm_do(step.get("servo", step.get("servo_id", "all")),
                    float(step.get("angle", 0)),
                    int(step.get("speed", 700)))
            await asyncio.sleep(step.get("delay", 0.8))
    
    await bus.broadcast("hardware", {"type": "xarm", "action": "sequence", "steps": len(steps)})
    return JSONResponse({"status": "ok", "steps": len(steps), "device": port})'''

if OLD_SEQ in agent:
    agent = agent.replace(OLD_SEQ, NEW_SEQ)
    print("Updated sequence endpoint ✓")
else:
    print("WARNING: Could not find sequence endpoint")

# Ensure asyncio and json are imported (they should be)
if "import asyncio" not in agent:
    agent = "import asyncio\n" + agent
    print("Added asyncio import ✓")
if "import json" not in agent:
    agent = "import json\n" + agent
    print("Added json import ✓")

# Write updated agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# ─── 5. Update dashboard HTML: add Cosmos-Arm button to arm panel ──────────────
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    html = f.read().decode('utf-8', errors='replace')

# Add Cosmos Arm button to the quick actions row
OLD_ARM_BTNS = '''<button class="btn primary" onclick="armHome()">🏠 Home</button>
          <button class="btn" onclick="armChat('wave')">👋 Wave</button>
          <button class="btn" onclick="armGrip('open')">✋ Open</button>
          <button class="btn" onclick="armGrip('close')">✊ Close</button>
          <button class="btn" onclick="armPickSeq()">📦 Pick</button>
          <button class="btn danger" onclick="armStop()">⛔ Stop</button>'''

NEW_ARM_BTNS = '''<button class="btn primary" onclick="armHome()">🏠 Home</button>
          <button class="btn" onclick="armChat('wave')">👋 Wave</button>
          <button class="btn" onclick="armGrip('open')">✋ Open</button>
          <button class="btn" onclick="armGrip('close')">✊ Close</button>
          <button class="btn" onclick="armPickSeq()">📦 Pick</button>
          <button class="btn danger" onclick="armStop()">⛔ Stop</button>
          <button class="btn" id="cosmosArmBtn" onclick="cosmosArmControl()" style="background:linear-gradient(135deg,#7c3aed,#4f46e5);color:#fff;border:none">🧠 Cosmos Auto</button>'''

if OLD_ARM_BTNS in html:
    html = html.replace(OLD_ARM_BTNS, NEW_ARM_BTNS)
    print("Added Cosmos Arm button ✓")
else:
    print("WARNING: Could not find arm buttons")

# Add cosmosArmControl JS function
OLD_ARMPICK = '''async function armPickSeq(){'''

NEW_COSMOS_ARM_JS = '''async function cosmosArmControl(){
  const btn = document.getElementById('cosmosArmBtn');
  if(btn){ btn.textContent = '🧠 Analyzing...'; btn.disabled = true; }
  armLog('Cosmos Arm: capturing scene...');
  try{
    const r = await fetch(BASE+'/camera/cosmos-arm',{
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({execute: true, speed: +document.getElementById('armSpeed').value, max_actions: 3}),
      signal: AbortSignal.timeout(45000)
    });
    const d = await r.json();
    if(d.error){ armLog('Cosmos error: '+d.error); return; }
    
    const scene = d.scene_description || 'Scene analyzed';
    const actions = d.arm?.actions_run || [];
    const conf = d.confidence ? (d.confidence*100).toFixed(0)+'%' : '';
    
    armLog(`Cosmos (${conf}): ${scene.slice(0,80)}... → [${actions.join(', ')||'no actions'}]`);
    
    // Show image in camera tab if available
    if(d.image_base64){
      const img = document.getElementById('camLiveImg');
      if(img){ img.src = 'data:image/jpeg;base64,'+d.image_base64; img.style.display='block'; }
    }
    
    // Update cosmos overlay if visible
    const overlay = document.getElementById('cosmosOverlay');
    if(overlay && d.action_recommendations?.length){
      overlay.style.display = 'block';
      const recsEl = document.getElementById('cosmosRecs');
      if(recsEl) recsEl.textContent = 'Actions: ' + d.action_recommendations.join(' → ');
      const confEl = document.getElementById('cosmosConf');
      if(confEl) confEl.textContent = conf ? 'Confidence: '+conf : '';
    }
  } catch(e){
    armLog('Cosmos Arm error: '+e.message);
  } finally {
    if(btn){ btn.textContent = '🧠 Cosmos Auto'; btn.disabled = false; }
  }
}

async function armPickSeq(){'''

if OLD_ARMPICK in html:
    html = html.replace(OLD_ARMPICK, NEW_COSMOS_ARM_JS)
    print("Added cosmosArmControl JS ✓")
else:
    print("WARNING: Could not find armPickSeq JS")

# Also update handleEvent to handle cosmos_arm events
OLD_HANDLE_COSMOS = '''} else if(event === 'cosmos'){
    const recs=(payload.recommendations||[]).join(', ');
    const conf=payload.confidence?` (${(payload.confidence*100).toFixed(0)}%)`:'';
    addEvent('camera','🧠',`Cosmos${conf}: ${recs||'analyzed'}`, ts);'''

NEW_HANDLE_COSMOS = '''} else if(event === 'cosmos'){
    const recs=(payload.recommendations||[]).join(', ');
    const conf=payload.confidence?` (${(payload.confidence*100).toFixed(0)}%)`:'';
    const armRan=payload.arm_executed?.length ? ` → Arm: [${payload.arm_executed.join(', ')}]` : '';
    addEvent('camera','🧠',`Cosmos${conf}: ${recs||'analyzed'}${armRan}`, ts);
  } else if(event === 'cosmos_arm'){
    if(payload.phase === 'start'){
      addEvent('hardware','🦾',`Cosmos Arm: executing ${payload.actions?.length||0} actions (conf ${payload.confidence?(payload.confidence*100).toFixed(0)+'%':'?'})`, ts);
    } else if(payload.phase === 'done'){
      addEvent('hardware','✅',`Cosmos Arm done: ${payload.executed||0} executed, ${payload.skipped||0} skipped`, ts);
    }'''

if OLD_HANDLE_COSMOS in html:
    html = html.replace(OLD_HANDLE_COSMOS, NEW_HANDLE_COSMOS)
    print("Updated cosmos_arm WS event handler ✓")
else:
    print("WARNING: Could not find cosmos event handler")

with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(html)
print(f"Pushed HTML ({len(html)} chars) ✓")

# Save overlay
(OVERLAY / 'static').mkdir(parents=True, exist_ok=True)
(OVERLAY / 'static' / 'index.html').write_text(html, encoding='utf-8')
(OVERLAY / 'neurolinux_agent.py').write_text(agent, encoding='utf-8')
print("Saved overlay ✓")

# Compile & restart
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:100]}")

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 30 -o cat 2>/dev/null'))

sftp.close()
ssh.close()
print("Deployed!")
