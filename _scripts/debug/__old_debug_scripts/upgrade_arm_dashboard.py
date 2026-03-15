"""
Upgrade the xArm dashboard panel:
- Fix armAll async bug
- Add servo sliders (populate servoCtrl div)
- Add arm status indicator showing /dev/hidraw3
- Add buildServoSliders() function
- Better gripper controls
- Add /xarm/status endpoint to agent
"""
import paramiko, time, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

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

# Read current HTML
with sftp.open('/opt/neurolinux/static/index.html', 'r') as f:
    html = f.read().decode('utf-8', errors='replace')

print(f"Original HTML: {len(html)} chars")

# ─── 1. Replace arm panel HTML with better version ───────────────────────────
OLD_ARM_PANEL = '''<div id="panelArm" style="display:none;flex:1;overflow:hidden">
      <div class="arm-panel">
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px">
          <button class="btn primary" onclick="armAll(0)">🏠 Home All</button>
          <button class="btn" onclick="armSeq('wave')">👋 Wave</button>
          <button class="btn" onclick="armSeq('pick')">📦 Pick Pos</button>
          <button class="btn" onclick="armSeq('grab')">🤏 Grab+Lift</button>
          <button class="btn danger" onclick="armAll(0,200)">⛔ STOP</button>
        </div>
        <div style="margin-bottom:12px;display:flex;align-items:center;gap:10px">
          <span style="font-size:.75rem;color:var(--muted)">Speed:</span>
          <input type="range" min="100" max="1000" step="50" value="500" id="armSpeed" style="flex:1;accent-color:var(--accent)">
          <span id="armSpeedLbl" style="font-size:.75rem;width:50px;font-family:monospace">500ms</span>
        </div>
        <div id="servoCtrl"></div>
      </div>
    </div>'''

NEW_ARM_PANEL = '''<div id="panelArm" style="display:none;flex:1;overflow:hidden;flex-direction:column">
      <div class="arm-panel" style="flex:1;overflow-y:auto;padding:12px">
        <!-- Status bar -->
        <div id="armStatusBar" style="display:flex;align-items:center;gap:8px;margin-bottom:12px;padding:8px 12px;background:var(--surface2);border-radius:6px;border:1px solid var(--border)">
          <div id="armDot" style="width:10px;height:10px;border-radius:50%;background:#555;flex-shrink:0"></div>
          <span id="armStatusText" style="font-size:.75rem;color:var(--muted)">Checking xArm...</span>
          <button onclick="refreshArmStatus()" style="margin-left:auto;font-size:.65rem;padding:3px 8px;background:none;border:1px solid var(--border);border-radius:4px;color:var(--muted);cursor:pointer">↺</button>
        </div>
        <!-- Quick actions -->
        <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px">
          <button class="btn primary" onclick="armHome()">🏠 Home</button>
          <button class="btn" onclick="armChat('wave')">👋 Wave</button>
          <button class="btn" onclick="armGrip('open')">✋ Open</button>
          <button class="btn" onclick="armGrip('close')">✊ Close</button>
          <button class="btn" onclick="armPickSeq()">📦 Pick</button>
          <button class="btn danger" onclick="armStop()">⛔ Stop</button>
        </div>
        <!-- Speed + Servo sliders -->
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:10px">
          <span style="font-size:.72rem;color:var(--muted);white-space:nowrap">⚡ Speed</span>
          <input type="range" min="100" max="2000" step="50" value="800" id="armSpeed"
            style="flex:1;accent-color:var(--accent)"
            oninput="document.getElementById('armSpeedLbl').textContent=this.value+'ms'">
          <span id="armSpeedLbl" style="font-size:.72rem;width:55px;font-family:monospace;text-align:right">800ms</span>
        </div>
        <!-- Per-servo sliders (built by JS) -->
        <div id="servoCtrl" style="display:flex;flex-direction:column;gap:8px"></div>
        <!-- Arm log -->
        <div id="armLog" style="margin-top:12px;font-family:monospace;font-size:.7rem;color:var(--muted);min-height:40px;max-height:120px;overflow-y:auto;padding:6px;background:var(--surface2);border-radius:4px;border:1px solid var(--border)">Ready</div>
      </div>
    </div>'''

if OLD_ARM_PANEL in html:
    html = html.replace(OLD_ARM_PANEL, NEW_ARM_PANEL)
    print("Replaced arm panel HTML ✓")
else:
    print("WARNING: Could not find exact arm panel - searching...")
    idx = html.find('panelArm')
    print(f"panelArm at {idx}")

# ─── 2. Replace arm JS functions ──────────────────────────────────────────────
OLD_ARM_JS = '''function armAll(angle,speed=500){
  try{await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({servo_id:'all',angle,speed}),signal:AbortSignal.timeout(10000)});}
  catch(e){console.error(e);}
}
async function armSeq(type){
  const seqs={wave:[{servo:2,angle:0},{servo:2,angle:90,delay:.4},{servo:2,angle:30,delay:.4},{servo:2,angle:90,delay:.4},{servo:2,angle:0,delay:.4}],
    pick:[{servo:1,angle:45},{servo:2,angle:90},{servo:3,angle:45},{servo:4,angle:0},{servo:5,angle:0},{servo:6,angle:90}],
    grab:[{servo:6,angle:0},{servo:3,angle:90,delay:.5},{servo:1,angle:90,delay:.5},{servo:6,angle:90,delay:.5}]};
  const spd=+document.getElementById('armSpeed').value;
  const steps=(seqs[type]||[]).map(s=>({...s,speed:spd}));
  try{await fetch(BASE+'/xarm/sequence',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({steps}),signal:AbortSignal.timeout(20000)});}
  catch(e){console.error(e);}
}'''

NEW_ARM_JS = r'''// ── xArm HID Control ────────────────────────────────────────────────────────
const SERVO_LABELS = ['Base','Shoulder','Elbow','Wrist Pitch','Wrist Roll','Gripper'];
const servoAngles  = [0, 0, 0, 0, 0, 0];
let _armConnected  = false;

function armLog(msg){
  const el = document.getElementById('armLog');
  if(!el) return;
  el.textContent = new Date().toLocaleTimeString() + ' ' + msg;
}

function buildServoSliders(){
  const ctrl = document.getElementById('servoCtrl');
  if(!ctrl || ctrl.children.length > 0) return;
  SERVO_LABELS.forEach((label, i) => {
    const sid = i + 1;
    const isGrip = sid === 6;
    const row = document.createElement('div');
    row.style.cssText = 'display:flex;align-items:center;gap:8px;padding:6px 0;border-bottom:1px solid var(--border)';
    row.innerHTML = `
      <span style="font-size:.68rem;width:80px;color:var(--muted);flex-shrink:0">${sid}. ${label}</span>
      <input type="range" min="0" max="240" step="1" value="${servoAngles[i]}" id="s${sid}"
        style="flex:1;accent-color:${isGrip ? '#f59e0b' : 'var(--accent)'}"
        oninput="servoSliderMove(${sid}, this.value)">
      <span id="slbl${sid}" style="font-size:.7rem;width:38px;font-family:monospace;text-align:right">${servoAngles[i]}°</span>
      <button onclick="armSendServo(${sid})" style="font-size:.65rem;padding:3px 8px;background:var(--accent);border:none;border-radius:4px;color:#fff;cursor:pointer">Go</button>`;
    ctrl.appendChild(row);
  });
}

function servoSliderMove(sid, val){
  servoAngles[sid-1] = +val;
  const lbl = document.getElementById('slbl'+sid);
  if(lbl) lbl.textContent = val + '°';
}

async function armSendServo(sid){
  const angle = servoAngles[sid-1];
  const speed = +document.getElementById('armSpeed').value;
  armLog(`Moving servo ${sid} → ${angle}°`);
  try{
    const r = await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:sid, angle, speed}), signal:AbortSignal.timeout(8000)});
    const d = await r.json();
    armLog(`Servo ${sid} → ${angle}° ${d.status==='ok'?'✓':'✗ '+JSON.stringify(d)}`);
  } catch(e){ armLog('Error: '+e.message); }
}

async function armHome(){
  armLog('Moving to home...');
  try{
    const r = await fetch(BASE+'/xarm/home',{method:'POST',headers:{'Content-Type':'application/json'},
      body:'{}', signal:AbortSignal.timeout(10000)});
    const d = await r.json();
    // Reset sliders
    for(let i=0;i<6;i++){
      servoAngles[i]=0;
      const sl=document.getElementById('s'+(i+1)); if(sl) sl.value=0;
      const lb=document.getElementById('slbl'+(i+1)); if(lb) lb.textContent='0°';
    }
    armLog('Home ✓ ' + (d.device||''));
  } catch(e){ armLog('Home error: '+e.message); }
}

async function armGrip(action){
  armLog(`Gripper → ${action}`);
  try{
    const r = await fetch(BASE+'/xarm/gripper',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action}), signal:AbortSignal.timeout(6000)});
    const d = await r.json();
    // Update gripper slider
    const gripAngle = action==='close' ? 0 : 120;
    servoAngles[5] = gripAngle;
    const sl = document.getElementById('s6'); if(sl) sl.value = gripAngle;
    const lb = document.getElementById('slbl6'); if(lb) lb.textContent = gripAngle+'°';
    armLog(`Gripper ${action} ✓`);
  } catch(e){ armLog('Gripper error: '+e.message); }
}

async function armStop(){
  armLog('STOP');
  try{
    await fetch(BASE+'/xarm/stop',{method:'POST',headers:{'Content-Type':'application/json'},
      body:'{}', signal:AbortSignal.timeout(5000)});
    armLog('Stopped ✓');
  } catch(e){ armLog('Stop error: '+e.message); }
}

async function armChat(cmd){
  armLog(`Sending: "${cmd}"...`);
  try{
    const r = await fetch(BASE+'/agent/chat',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({message:cmd}), signal:AbortSignal.timeout(30000)});
    const d = await r.json();
    armLog(d.response||JSON.stringify(d));
  } catch(e){ armLog('Chat error: '+e.message); }
}

async function armPickSeq(){
  armLog('Running pick sequence...');
  await armHome();
  await new Promise(r=>setTimeout(r,1200));
  // Reach forward
  const spd = +document.getElementById('armSpeed').value;
  try{
    await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:2, angle:60, speed:spd})});
    await new Promise(r=>setTimeout(r,spd+200));
    await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:3, angle:90, speed:spd})});
    await new Promise(r=>setTimeout(r,spd+200));
    await armGrip('open');
    await new Promise(r=>setTimeout(r,700));
    // Lower
    await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:3, angle:45, speed:spd})});
    await new Promise(r=>setTimeout(r,spd+200));
    await armGrip('close');
    await new Promise(r=>setTimeout(r,700));
    // Lift
    await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:3, angle:90, speed:spd})});
    armLog('Pick sequence done ✓');
  } catch(e){ armLog('Pick error: '+e.message); }
}

async function refreshArmStatus(){
  try{
    const r = await fetch(BASE+'/xarm/status', {signal:AbortSignal.timeout(5000)});
    const d = await r.json();
    const dot = document.getElementById('armDot');
    const txt = document.getElementById('armStatusText');
    _armConnected = d.connected;
    if(dot){
      dot.style.background = d.connected ? '#22c55e' : '#ef4444';
    }
    if(txt){
      txt.textContent = d.connected
        ? `Connected: ${d.device || '/dev/hidraw3'} — ${d.model||'Hiwonder xArm'}`
        : 'xArm not detected — check USB cable';
    }
  } catch(e){
    const txt = document.getElementById('armStatusText');
    if(txt) txt.textContent = 'Status check failed: ' + e.message;
  }
}

// Legacy shim
async function armAll(angle, speed=500){
  if(angle === 0){ await armHome(); return; }
  const spd = +document.getElementById('armSpeed').value || speed;
  try{
    await fetch(BASE+'/xarm/move',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({servo_id:'all', angle, speed:spd}), signal:AbortSignal.timeout(10000)});
  } catch(e){ armLog('armAll error: '+e.message); }
}

async function armSeq(type){
  if(type==='wave'){ await armChat('wave'); return; }
  if(type==='pick'){ await armPickSeq(); return; }
}'''

if OLD_ARM_JS in html:
    html = html.replace(OLD_ARM_JS, NEW_ARM_JS)
    print("Replaced arm JS functions ✓")
else:
    print("WARNING: Could not find exact arm JS block")
    # Try to find function armAll and replace
    idx = html.find('function armAll(angle')
    if idx >= 0:
        idx_end = html.find('\n\n// ──', idx)
        if idx_end < 0:
            idx_end = html.find('\n// ── Events', idx)
        if idx_end > 0:
            old_block = html[idx:idx_end]
            html = html[:idx] + NEW_ARM_JS + '\n\n' + html[idx_end:]
            print(f"Replaced arm JS (fuzzy, {len(old_block)} chars) ✓")
        else:
            print("ERROR: Could not find end of arm JS block")
    else:
        print("ERROR: Could not find armAll function")

# ─── 3. Update switchTab to load arm status and build sliders ─────────────────
OLD_SWITCHTAB = '''  if(tab==='camera' && !_streamActive) camStartStream();
  // Check offline status when offline tab opened
  if(tab==='offline' && typeof checkOfflineStatus==='function') checkOfflineStatus();'''

NEW_SWITCHTAB = '''  if(tab==='camera' && !_streamActive) camStartStream();
  if(tab==='offline' && typeof checkOfflineStatus==='function') checkOfflineStatus();
  if(tab==='arm'){ buildServoSliders(); refreshArmStatus(); }'''

if OLD_SWITCHTAB in html:
    html = html.replace(OLD_SWITCHTAB, NEW_SWITCHTAB)
    print("Updated switchTab ✓")
else:
    print("WARNING: Could not find switchTab code")

# ─── 4. Write updated HTML ─────────────────────────────────────────────────────
with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(html)
print(f"Pushed HTML ({len(html)} chars) ✓")

# Also save to overlay
(OVERLAY / 'static').mkdir(parents=True, exist_ok=True)
(OVERLAY / 'static' / 'index.html').write_text(html, encoding='utf-8')
print("Saved to overlay ✓")

# ─── 5. Add /xarm/status and /xarm/home and /xarm/stop endpoints to agent ────
print("\nAdding /xarm/status, /xarm/home, /xarm/stop endpoints...")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Check if /xarm/status already exists
if '"/xarm/status"' in agent or "'/xarm/status'" in agent or '@app.get("/xarm/status")' in agent:
    print("  /xarm/status already exists")
else:
    # Find the /xarm/gripper endpoint to insert after
    OLD_GRIPPER_EP = '''@app.post("/xarm/gripper")
async def ep_xarm_gripper(req: Request):'''

    if OLD_GRIPPER_EP in agent:
        # Find end of that endpoint
        idx = agent.find(OLD_GRIPPER_EP)
        idx_next = agent.find('\n@app.', idx + 10)
        if idx_next < 0:
            idx_next = agent.find('\n# ──', idx + 10)

        NEW_ENDPOINTS = '''

@app.get("/xarm/status")
async def ep_xarm_status():
    """Return xArm connection status."""
    port = get_xarm_port()
    if port and "hidraw" in port:
        return {"connected": True, "device": port, "interface": "USB HID",
                "model": "Hiwonder xArm 1.6", "vid": "0x0483", "pid": "0x5750"}
    elif port:
        return {"connected": True, "device": port, "interface": "serial"}
    return {"connected": False, "device": None}

@app.post("/xarm/home")
async def ep_xarm_home(req: Request):
    """Move arm to home position."""
    port = get_xarm_port()
    if not port:
        return {"status": "error", "message": "xArm not found"}
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            arm.connect(); arm.home(1200); arm.disconnect()
        else:
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port); arm.connect()
            for sid in range(1, 7): arm.move_servo(sid, 0, 500)
            arm.disconnect()
        await bus.broadcast("hardware", {"type": "xarm", "action": "home", "device": port})
        return {"status": "ok", "device": port}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/xarm/stop")
async def ep_xarm_stop(req: Request):
    """Stop all servos."""
    port = get_xarm_port()
    if not port:
        return {"status": "error", "message": "xArm not found"}
    try:
        if "hidraw" in port:
            import os, struct
            fd = os.open(port, os.O_RDWR | os.O_NONBLOCK)
            # Send stop to all servos 1-6
            for sid in range(1, 7):
                cmd = bytes([0x55, 0x55, sid, 3, 0x09])
                ck = (~sum(cmd[2:])) & 0xFF
                pkt = cmd + bytes([ck]) + bytes(58)
                os.write(fd, pkt)
            os.close(fd)
        await bus.broadcast("hardware", {"type": "xarm", "action": "stop"})
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
'''
        agent = agent[:idx_next] + NEW_ENDPOINTS + agent[idx_next:]
        print("  Added /xarm/status, /xarm/home, /xarm/stop ✓")
    else:
        print("  WARNING: Could not find gripper endpoint")

# Also update /xarm/move to return device info
OLD_MOVE_EP = '''@app.post("/xarm/move")
async def ep_xarm_move(req: Request):'''

if OLD_MOVE_EP in agent:
    # Find the endpoint body
    idx = agent.find(OLD_MOVE_EP)
    idx_next = agent.find('\n@app.', idx + 10)
    move_block = agent[idx:idx_next]
    if '"port": port' in move_block or "'port': port" in move_block:
        print("  /xarm/move already returns port ✓")
    else:
        print("  /xarm/move endpoint exists, checking...")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print("Pushed updated agent ✓")

# Compile check
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile check: {r[:80]}")

# Restart agent
print("\nRestarting agent...")
run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat 2>/dev/null'))

# Verify new endpoints
import urllib.request, json
def get(path):
    try:
        return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{path}', timeout=8).read())
    except Exception as e:
        return {'error': str(e)}

print("\nVerifying new endpoints:")
print(f"  /xarm/status: {get('/xarm/status')}")
print(f"  /health xarm: {get('/health').get('xarm')}")

sftp.close()
ssh.close()
print("\nDone! Open http://192.168.1.163:8085/ and click the Robot Arm tab.")
