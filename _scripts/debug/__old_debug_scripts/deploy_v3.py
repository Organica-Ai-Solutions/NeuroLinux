"""
NeuroLinux Agent v3.0 features:
1. Software servo state tracking (position feedback via state)
2. Sequence recorder: record, name, replay arm movements
3. Kinematic presets: ready, reach, inspect, pick_zone
4. Voice control: injected into dashboard (Web Speech API)
5. Real-time servo angle display in dashboard
"""
import paramiko, time, sys, json, pathlib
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

# ─── 1. Add servo state tracking + sequence store after _ACTION_MAP ───────────
SERVO_STATE_CODE = '''

# ── Software servo state (position tracking since HID is write-only) ──────────
_servo_state = {i: 0.0 for i in range(1, 7)}   # servo_id -> current angle degrees
_servo_target = {i: 0.0 for i in range(1, 7)}   # servo_id -> target angle
_SERVO_LABELS = {1:"Base", 2:"Shoulder", 3:"Elbow", 4:"Wrist Pitch", 5:"Wrist Roll", 6:"Gripper"}

def _update_servo_state(servo_id, angle):
    """Update software position tracker."""
    global _servo_state, _servo_target
    if str(servo_id).lower() == "all":
        for i in range(1, 7):
            _servo_state[i] = float(angle)
            _servo_target[i] = float(angle)
    else:
        sid = int(servo_id)
        _servo_state[sid] = float(angle)
        _servo_target[sid] = float(angle)

def get_servo_state() -> dict:
    return {
        "positions": dict(_servo_state),
        "targets": dict(_servo_target),
        "labels": _SERVO_LABELS,
    }


# ── Named presets ─────────────────────────────────────────────────────────────
PRESETS = {
    "home":       {1:0,   2:0,   3:0,   4:0,   5:0,   6:0},
    "ready":      {1:120, 2:60,  3:90,  4:90,  5:120, 6:120},  # upright, ready
    "reach":      {1:120, 2:90,  3:90,  4:90,  5:120, 6:120},  # reach straight forward
    "reach_left": {1:60,  2:90,  3:90,  4:90,  5:120, 6:120},
    "reach_right":{1:180, 2:90,  3:90,  4:90,  5:120, 6:120},
    "inspect":    {1:120, 2:45,  3:60,  4:120, 5:120, 6:120},  # look at table
    "pick_zone":  {1:120, 2:60,  3:45,  4:90,  5:120, 6:120},  # hover over pick area
    "drop_zone":  {1:60,  2:60,  3:45,  4:90,  5:120, 6:0},    # drop on left side
    "wave_start": {1:120, 2:120, 3:90,  4:0,   5:120, 6:60},
    "high":       {1:120, 2:120, 3:120, 4:120, 5:120, 6:120},  # max height
    "rest":       {1:0,   2:0,   3:0,   4:0,   5:0,   6:0},
}


# ── Sequence recorder ─────────────────────────────────────────────────────────
_recording: Optional[list] = None   # None = not recording; list = recording keyframes
_saved_seqs: dict = {}              # name -> list of {angles, speed, delay}


def seq_record_start():
    global _recording
    _recording = []
    log.info("Sequence recording started")


def seq_record_keyframe(speed: int = 800, delay: float = 0.5):
    """Save current servo state as a keyframe."""
    global _recording
    if _recording is None:
        return False
    _recording.append({
        "angles": dict(_servo_state),
        "speed": speed,
        "delay": delay,
    })
    log.info("Keyframe %d recorded: %s", len(_recording), _servo_state)
    return True


def seq_record_stop(name: str = None) -> list:
    global _recording, _saved_seqs
    seq = _recording or []
    _recording = None
    if name and seq:
        _saved_seqs[name] = seq
        log.info("Sequence '%s' saved: %d keyframes", name, len(seq))
    return seq


async def seq_play(name_or_steps, speed_override: int = None) -> dict:
    """Play a named sequence or a list of keyframes."""
    if isinstance(name_or_steps, str):
        steps = _saved_seqs.get(name_or_steps)
        if not steps:
            return {"ok": False, "error": f"Sequence '{name_or_steps}' not found"}
    else:
        steps = name_or_steps
    
    port = get_xarm_port()
    if not port:
        return {"ok": False, "error": "xArm not connected"}
    
    executed = []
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
    return {"ok": True, "steps_played": len(executed)}


async def preset_move(name: str, speed: int = 900) -> dict:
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
    return {"ok": True, "preset": name, "angles": angles}

'''

# Insert after _ACTION_MAP (look for arm_execute_action def)
TARGET = 'async def arm_execute_action(action: str, speed: int = 800) -> dict:'
if TARGET in agent:
    agent = agent.replace(TARGET, SERVO_STATE_CODE + TARGET)
    print("Inserted servo state + presets + recorder ✓")
else:
    # Fallback: insert before cosmos_analyze
    TARGET2 = 'def _analyze_frame_locally'
    if TARGET2 in agent:
        agent = agent.replace(TARGET2, SERVO_STATE_CODE + TARGET2)
        print("Inserted servo state (fallback) ✓")
    else:
        print("WARNING: could not find insertion point for servo state")

# ─── 2. Update xarm_do to track state ─────────────────────────────────────────
OLD_XARM_DO_RETURN = '''        return True, port
    except Exception as e:
        log.warning("xarm_do error: %s", e)
        return False, str(e)'''

NEW_XARM_DO_RETURN = '''        _update_servo_state(servo_id, float(angle))
        return True, port
    except Exception as e:
        log.warning("xarm_do error: %s", e)
        return False, str(e)'''

if OLD_XARM_DO_RETURN in agent:
    agent = agent.replace(OLD_XARM_DO_RETURN, NEW_XARM_DO_RETURN)
    print("xarm_do now updates state ✓")

# ─── 3. Add new endpoints ─────────────────────────────────────────────────────
NEW_ENDPOINTS = '''

@app.get("/xarm/positions")
async def ep_xarm_positions():
    """Return current (software-tracked) servo positions."""
    state = get_servo_state()
    port = get_xarm_port()
    return JSONResponse({**state, "connected": bool(port), "device": port})


@app.post("/xarm/preset/{name}")
async def ep_xarm_preset(name: str, request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    result = await preset_move(name, speed=int(body.get("speed", 900)))
    if not result["ok"]:
        raise HTTPException(status_code=404 if "Unknown" in result.get("error","") else 500,
                            detail=result["error"])
    return JSONResponse(result)


@app.get("/xarm/presets")
async def ep_xarm_presets():
    return JSONResponse({"presets": list(PRESETS.keys())})


@app.post("/xarm/record/start")
async def ep_record_start():
    seq_record_start()
    return JSONResponse({"status": "recording", "message": "Move arm then POST /xarm/record/keyframe"})


@app.post("/xarm/record/keyframe")
async def ep_record_keyframe(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    ok = seq_record_keyframe(speed=int(body.get("speed", 800)),
                              delay=float(body.get("delay", 0.5)))
    n = len(_recording) if _recording else 0
    return JSONResponse({"ok": ok, "keyframes": n,
                          "state": dict(_servo_state) if ok else {}})


@app.post("/xarm/record/stop")
async def ep_record_stop(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    name = body.get("name")
    seq = seq_record_stop(name)
    return JSONResponse({"ok": True, "name": name, "keyframes": len(seq),
                          "sequence": seq})


@app.post("/xarm/sequence/play")
async def ep_seq_play(request: Request):
    body = await request.json()
    name = body.get("name")
    steps = body.get("steps")
    speed = body.get("speed")
    result = await seq_play(name or steps or [], speed)
    return JSONResponse(result)


@app.get("/xarm/sequences")
async def ep_sequences():
    return JSONResponse({
        "sequences": {n: len(s) for n, s in _saved_seqs.items()},
        "presets": list(PRESETS.keys()),
    })

'''

# Insert before /camera/cosmos-arm endpoint
TARGET_EP = '\n@app.post("/camera/cosmos-arm")'
if TARGET_EP in agent:
    agent = agent.replace(TARGET_EP, NEW_ENDPOINTS + TARGET_EP)
    print("Added positions/preset/record/sequence endpoints ✓")
else:
    # Fallback: before /xarm/status
    TARGET_EP2 = '\n@app.get("/xarm/status")'
    if TARGET_EP2 in agent:
        agent = agent.replace(TARGET_EP2, NEW_ENDPOINTS + TARGET_EP2)
        print("Added endpoints (fallback) ✓")

# ─── 4. Add presets + voice to handle_chat ────────────────────────────────────
OLD_HOME_CHAT = '''    if any(x in ml for x in ["home", "reset", "zero", "xarm home", "arm home"]):
        ok, res = xarm_do("all", 0, 800)
        await bus.broadcast("hardware", {"type": "xarm", "action": "home"})
        return {"response": "xArm at home position." if ok else f"Error: {res}", "action": "xarm_home", "ok": ok, "skill": "xarm-control"}'''

NEW_HOME_CHAT = '''    # Kinematic presets
    _preset_words = {"ready": "ready", "reach left": "reach_left", "reach right": "reach_right",
                     "reach forward": "reach", "inspect": "inspect", "look down": "inspect",
                     "pick zone": "pick_zone", "pick position": "pick_zone", "hover": "pick_zone",
                     "drop zone": "drop_zone", "high": "high", "max height": "high", "rest": "rest"}
    for phrase, pname in _preset_words.items():
        if phrase in ml:
            result = await preset_move(pname)
            return {"response": f"Moved to '{pname}' preset: {result.get('angles',{})}",
                    "action": f"preset_{pname}", "ok": result["ok"], "skill": "xarm-control",
                    "preset": pname, "angles": result.get("angles", {})}

    if any(x in ml for x in ["home", "reset", "zero", "xarm home", "arm home"]):
        result = await preset_move("home", 1000)
        return {"response": "xArm at home position." if result["ok"] else f"Error: {result.get('error')}", "action": "xarm_home", "ok": result["ok"], "skill": "xarm-control"}

    if any(x in ml for x in ["presets", "list presets", "what positions"]):
        return {"response": f"Available presets: {', '.join(PRESETS.keys())}. Say any preset name to move there.", "action": "preset_list", "skill": "xarm-control"}

    if any(x in ml for x in ["record start", "start recording", "begin recording"]):
        seq_record_start()
        return {"response": "Recording started! Move servos via the dashboard sliders, then say 'save keyframe' to capture each pose.", "action": "record_start", "ok": True}

    if any(x in ml for x in ["keyframe", "save pose", "mark pose", "capture pose"]):
        ok = seq_record_keyframe()
        n = len(_recording) if _recording else 0
        return {"response": f"Keyframe {n} saved. Current angles: {dict(_servo_state)}. Say 'save keyframe' again or 'stop recording <name>'.",
                "action": "record_keyframe", "ok": ok}

    if "stop recording" in ml or "save sequence" in ml:
        parts = ml.split()
        name = parts[-1] if parts[-1] not in ["recording", "sequence"] else "unnamed"
        seq = seq_record_stop(name)
        return {"response": f"Sequence '{name}' saved with {len(seq)} keyframes. Say 'play {name}' to replay.", "action": "record_stop", "ok": True, "keyframes": len(seq)}

    if ml.startswith("play ") and not any(x in ml for x in ["play pick", "play wave"]):
        seq_name = ml[5:].strip()
        if seq_name in _saved_seqs:
            result = await seq_play(seq_name)
            return {"response": f"Playing sequence '{seq_name}' ({len(_saved_seqs[seq_name])} keyframes).", "action": "seq_play", "ok": result["ok"]}
        else:
            return {"response": f"Sequence '{seq_name}' not found. Available: {list(_saved_seqs.keys()) or ['none yet']}. Record with 'record start'.", "action": "seq_not_found"}'''

if OLD_HOME_CHAT in agent:
    agent = agent.replace(OLD_HOME_CHAT, NEW_HOME_CHAT)
    print("Updated chat: presets + sequence recorder ✓")
else:
    print("WARNING: could not find home chat handler")

# Write agent
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# ─── 5. Build new dashboard with voice + position display ────────────────────
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    html = f.read().decode('utf-8', errors='replace')

# Add position displays below each slider, and voice button to top header
OLD_SPEED_ROW = '''        <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
          <span style="font-size:.72rem;color:var(--muted);white-space:nowrap">⚡ Speed</span>
          <input type="range" min="100" max="2000" step="50" value="800" id="armSpeed"
            style="flex:1;accent-color:var(--accent)"
            oninput="document.getElementById('armSpeedLbl').textContent=this.value+'ms'">
          <span id="armSpeedLbl" style="font-size:.72rem;width:55px;font-family:monospace;text-align:right">800ms</span>
        </div>'''

NEW_SPEED_ROW = '''        <!-- Preset buttons -->
        <div style="display:flex;gap:5px;flex-wrap:wrap;margin-bottom:8px">
          <span style="font-size:.68rem;color:var(--muted);align-self:center;white-space:nowrap">Presets:</span>
          <button onclick="armPreset('ready')" class="btn" style="font-size:.65rem;padding:3px 7px">👆 Ready</button>
          <button onclick="armPreset('reach')" class="btn" style="font-size:.65rem;padding:3px 7px">↗ Reach</button>
          <button onclick="armPreset('reach_left')" class="btn" style="font-size:.65rem;padding:3px 7px">← Left</button>
          <button onclick="armPreset('reach_right')" class="btn" style="font-size:.65rem;padding:3px 7px">→ Right</button>
          <button onclick="armPreset('inspect')" class="btn" style="font-size:.65rem;padding:3px 7px">🔍 Inspect</button>
          <button onclick="armPreset('pick_zone')" class="btn" style="font-size:.65rem;padding:3px 7px">📦 Pick Zone</button>
          <button onclick="armPreset('high')" class="btn" style="font-size:.65rem;padding:3px 7px">⬆ High</button>
        </div>
        <!-- Sequence recorder -->
        <div style="display:flex;gap:5px;align-items:center;margin-bottom:8px;padding:6px 8px;background:var(--surface2);border-radius:5px">
          <span style="font-size:.68rem;color:var(--muted)">🎬 Seq:</span>
          <button onclick="recStart()" id="recBtn" class="btn" style="font-size:.65rem;padding:3px 7px">● Record</button>
          <button onclick="recKeyframe()" class="btn" style="font-size:.65rem;padding:3px 7px">📌 Keyframe</button>
          <input id="seqName" placeholder="sequence name" style="font-size:.65rem;flex:1;padding:3px 6px;background:var(--bg);border:1px solid var(--border);border-radius:4px;color:var(--text)">
          <button onclick="recStop()" class="btn" style="font-size:.65rem;padding:3px 7px">■ Save</button>
          <button onclick="seqPlay()" class="btn primary" style="font-size:.65rem;padding:3px 7px">▶ Play</button>
        </div>
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
          <span style="font-size:.72rem;color:var(--muted);white-space:nowrap">⚡ Speed</span>
          <input type="range" min="100" max="2000" step="50" value="800" id="armSpeed"
            style="flex:1;accent-color:var(--accent)"
            oninput="document.getElementById('armSpeedLbl').textContent=this.value+'ms'">
          <span id="armSpeedLbl" style="font-size:.72rem;width:55px;font-family:monospace;text-align:right">800ms</span>
        </div>'''

if OLD_SPEED_ROW in html:
    html = html.replace(OLD_SPEED_ROW, NEW_SPEED_ROW)
    print("Added preset buttons + sequence recorder UI ✓")
else:
    print("WARNING: could not find speed row")

# Add voice button to the main header right side
OLD_HDR_RIGHT = '''<div class="hdr-right">
    <div class="hdr-stat">CPU <span id="hCpu">—</span></div>
    <div class="hdr-stat">Temp <span id="hTemp">—</span></div>'''

NEW_HDR_RIGHT = '''<div class="hdr-right">
    <button id="voiceBtn" onclick="toggleVoice()" title="Voice Control"
      style="background:none;border:1px solid var(--border);border-radius:20px;padding:4px 10px;cursor:pointer;font-size:.75rem;color:var(--muted);display:flex;align-items:center;gap:4px">
      🎤 <span id="voiceLbl">Voice</span>
    </button>
    <div class="hdr-stat">CPU <span id="hCpu">—</span></div>
    <div class="hdr-stat">Temp <span id="hTemp">—</span></div>'''

if OLD_HDR_RIGHT in html:
    html = html.replace(OLD_HDR_RIGHT, NEW_HDR_RIGHT)
    print("Added voice button to header ✓")

# Add voice + preset + seq JS before closing </script>
OLD_CLOSING_SCRIPT = '''// Start with a system message
addSysMsg('NeuroLinux Agent Gateway · Connecting...');
</script>'''

VOICE_AND_SEQ_JS = r'''// ── Voice Control (Web Speech API) ──────────────────────────────────────────
let _voiceActive = false, _recognition = null;

function toggleVoice(){
  if(_voiceActive){ stopVoice(); return; }
  startVoice();
}

function startVoice(){
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if(!SR){ armLog('Voice not supported in this browser (use Chrome/Edge)'); return; }
  _recognition = new SR();
  _recognition.continuous = true;
  _recognition.interimResults = false;
  _recognition.lang = 'en-US';
  _recognition.onstart = () => {
    _voiceActive = true;
    const btn = document.getElementById('voiceBtn');
    const lbl = document.getElementById('voiceLbl');
    if(btn) btn.style.background = '#ef444440';
    if(btn) btn.style.color = '#ef4444';
    if(lbl) lbl.textContent = 'Listening...';
    addEvent('system','🎤','Voice control active', null);
  };
  _recognition.onresult = e => {
    const t = e.results[e.results.length-1][0].transcript.trim();
    addEvent('system','🎤', `Heard: "${t}"`, null);
    // Send to agent chat
    fetch(BASE+'/agent/chat',{
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({message: t}), signal: AbortSignal.timeout(25000),
    }).then(r=>r.json()).then(d=>{
      addEvent('system','🤖', `Voice → ${d.action||'?'}: ${d.response?.slice(0,80)||''}`, null);
      if(d.action?.startsWith('xarm') || d.action?.startsWith('preset') ||
         d.action?.startsWith('grip') || d.action?.startsWith('arm')){
        armLog(`Voice: ${t} → ${d.response?.slice(0,60)||d.action}`);
        // Update sliders if positions changed
        if(d.angles) updateSlidersFromAngles(d.angles);
      }
    }).catch(e => addEvent('system','⚠️','Voice error: '+e.message));
  };
  _recognition.onerror = e => {
    addEvent('system','⚠️','Voice error: '+e.error);
    stopVoice();
  };
  _recognition.onend = () => { if(_voiceActive) _recognition.start(); };
  _recognition.start();
}

function stopVoice(){
  _voiceActive = false;
  if(_recognition){ _recognition.stop(); _recognition = null; }
  const btn = document.getElementById('voiceBtn');
  const lbl = document.getElementById('voiceLbl');
  if(btn){ btn.style.background = ''; btn.style.color = ''; }
  if(lbl) lbl.textContent = 'Voice';
  addEvent('system','🎤','Voice control stopped');
}

// ── Kinematic Presets ─────────────────────────────────────────────────────────
async function armPreset(name){
  const spd = +document.getElementById('armSpeed').value;
  armLog(`Preset → ${name}...`);
  try{
    const r = await fetch(BASE+'/xarm/preset/'+name, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({speed: spd}), signal: AbortSignal.timeout(10000),
    });
    const d = await r.json();
    if(d.ok && d.angles) updateSlidersFromAngles(d.angles);
    armLog(`Preset ${name} ✓  angles=${JSON.stringify(d.angles||{})}`);
  } catch(e){ armLog('Preset error: '+e.message); }
}

function updateSlidersFromAngles(angles){
  Object.entries(angles).forEach(([sid, ang]) => {
    const sl = document.getElementById('s'+sid);
    const lb = document.getElementById('slbl'+sid);
    if(sl){ sl.value = Math.round(ang); servoAngles[+sid-1]=+ang; }
    if(lb) lb.textContent = Math.round(ang)+'°';
  });
}

// ── Sequence Recorder ─────────────────────────────────────────────────────────
let _recActive = false, _recFrames = 0;

async function recStart(){
  const r = await fetch(BASE+'/xarm/record/start',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  const d = await r.json();
  _recActive = true; _recFrames = 0;
  const btn = document.getElementById('recBtn');
  if(btn){ btn.textContent = '⏺ REC'; btn.style.color='#ef4444'; }
  armLog('Recording started — move arm then click Keyframe');
}

async function recKeyframe(){
  if(!_recActive){ armLog('Start recording first'); return; }
  const spd = +document.getElementById('armSpeed').value;
  const r = await fetch(BASE+'/xarm/record/keyframe',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({speed:spd,delay:0.8})});
  const d = await r.json();
  _recFrames = d.keyframes;
  armLog(`Keyframe ${_recFrames} captured: ${JSON.stringify(d.state||{})}`);
}

async function recStop(){
  const name = document.getElementById('seqName').value.trim() || 'seq_'+Date.now();
  const r = await fetch(BASE+'/xarm/record/stop',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
  const d = await r.json();
  _recActive = false;
  const btn = document.getElementById('recBtn');
  if(btn){ btn.textContent = '● Record'; btn.style.color = ''; }
  armLog(`Sequence '${name}' saved with ${d.keyframes} keyframes`);
}

async function seqPlay(){
  const name = document.getElementById('seqName').value.trim();
  if(!name){ armLog('Enter sequence name to play'); return; }
  const spd = +document.getElementById('armSpeed').value;
  armLog(`Playing sequence '${name}'...`);
  try{
    const r = await fetch(BASE+'/xarm/sequence/play',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name,speed:spd})});
    const d = await r.json();
    armLog(`Sequence '${name}' ${d.ok?'done ✓':'error: '+d.error} (${d.steps_played||0} steps)`);
  } catch(e){ armLog('Play error: '+e.message); }
}

// ── Poll servo positions ───────────────────────────────────────────────────────
let _posPollTimer = null;
function startPositionPoll(){
  if(_posPollTimer) return;
  _posPollTimer = setInterval(async ()=>{
    if(document.getElementById('panelArm')?.style.display === 'none') return;
    try{
      const r = await fetch(BASE+'/xarm/positions',{signal:AbortSignal.timeout(3000)});
      const d = await r.json();
      if(d.positions) updateSlidersFromAngles(d.positions);
    } catch(e){}
  }, 3000);
}

// Start with a system message
addSysMsg('NeuroLinux Agent Gateway · Connecting...');
startPositionPoll();
'''

if OLD_CLOSING_SCRIPT in html:
    html = html.replace(OLD_CLOSING_SCRIPT, VOICE_AND_SEQ_JS + '</script>')
    print("Added voice + preset + sequence JS ✓")
else:
    print("WARNING: could not find closing script tag")

with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(html)
print(f"Pushed HTML ({len(html)} chars) ✓")

# Save overlay
(OVERLAY / 'neurolinux_agent.py').write_text(agent, encoding='utf-8')
(OVERLAY / 'static' / 'index.html').write_text(html, encoding='utf-8')
print("Saved overlay ✓")

# Compile + restart
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if "OK" not in r:
    print("ERROR:", run('cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 neurolinux_agent.py 2>&1 | head -20'))
    sftp.close(); ssh.close(); sys.exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))

sftp.close()
ssh.close()
print("Deployed v3 features!")
