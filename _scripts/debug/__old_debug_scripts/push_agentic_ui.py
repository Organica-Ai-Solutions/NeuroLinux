"""
Deploy a full agentic dashboard as a static HTML page served by the agent API.
Accessible at http://192.168.1.163:8085
"""
import paramiko

PI_IP = "192.168.1.163"

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NeuroLinux Agent</title>
<style>
  :root {
    --bg: #0a0a0f;
    --surface: #12121a;
    --border: #1e1e2e;
    --accent: #7c3aed;
    --accent2: #06b6d4;
    --text: #e2e8f0;
    --muted: #64748b;
    --green: #22c55e;
    --red: #ef4444;
    --orange: #f97316;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: 'Inter', system-ui, sans-serif; min-height: 100vh; }
  
  .header { background: var(--surface); border-bottom: 1px solid var(--border); padding: 12px 20px; display: flex; align-items: center; gap: 12px; }
  .logo { width: 36px; height: 36px; background: var(--accent); border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 18px; }
  .header-title { font-size: 1.2rem; font-weight: 700; }
  .header-sub { font-size: 0.75rem; color: var(--muted); }
  .status-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--muted); margin-left: auto; transition: background 0.3s; }
  .status-dot.online { background: var(--green); box-shadow: 0 0 8px var(--green); }
  .status-dot.offline { background: var(--red); }
  .status-label { font-size: 0.7rem; color: var(--muted); }

  .layout { display: grid; grid-template-columns: 340px 1fr; height: calc(100vh - 62px); }
  
  /* Sidebar */
  .sidebar { background: var(--surface); border-right: 1px solid var(--border); display: flex; flex-direction: column; overflow: hidden; }
  .sidebar-section { padding: 16px; border-bottom: 1px solid var(--border); }
  .sidebar-section h3 { font-size: 0.7rem; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); margin-bottom: 10px; }
  
  /* Stat cards */
  .stats-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .stat-card { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
  .stat-label { font-size: 0.65rem; color: var(--muted); }
  .stat-value { font-size: 1.1rem; font-weight: 700; margin-top: 2px; }
  .stat-value.hot { color: var(--orange); }
  .stat-value.green { color: var(--green); }
  .stat-value.red { color: var(--red); }
  
  /* Device status */
  .device-row { display: flex; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--border); }
  .device-row:last-child { border: none; }
  .device-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--muted); flex-shrink: 0; }
  .device-dot.on { background: var(--green); }
  .device-name { font-size: 0.8rem; flex: 1; }
  .device-port { font-size: 0.65rem; color: var(--muted); font-family: monospace; }
  
  /* Quick buttons */
  .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .btn { background: var(--bg); border: 1px solid var(--border); color: var(--text); padding: 8px 10px; border-radius: 6px; cursor: pointer; font-size: 0.75rem; display: flex; align-items: center; gap: 5px; transition: all 0.15s; white-space: nowrap; overflow: hidden; }
  .btn:hover { background: var(--border); border-color: var(--accent); }
  .btn:active { transform: scale(0.97); }
  .btn:disabled { opacity: 0.4; cursor: not-allowed; }
  .btn.primary { background: var(--accent); border-color: var(--accent); color: white; }
  .btn.primary:hover { background: #6d28d9; }
  .btn.danger { background: #7f1d1d; border-color: var(--red); color: white; }
  .btn.danger:hover { background: #991b1b; }
  .btn.cyan { background: #164e63; border-color: var(--accent2); color: white; }
  
  /* Services */
  .svc-row { display: flex; align-items: center; gap: 6px; padding: 5px 0; font-size: 0.75rem; }
  .svc-name { flex: 1; color: var(--muted); }
  .badge { font-size: 0.6rem; padding: 2px 6px; border-radius: 3px; font-weight: 600; text-transform: uppercase; }
  .badge.active { background: #14532d; color: var(--green); }
  .badge.error { background: #7f1d1d; color: var(--red); }
  .badge.idle { background: #1e3a5f; color: var(--accent2); }
  
  /* Main: chat */
  .main { display: flex; flex-direction: column; overflow: hidden; }
  .chat-header { padding: 12px 20px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 10px; }
  .tab { padding: 6px 14px; border-radius: 6px; font-size: 0.8rem; cursor: pointer; color: var(--muted); border: 1px solid transparent; transition: all 0.15s; }
  .tab.active { background: var(--accent); color: white; border-color: var(--accent); }
  
  .chat-messages { flex: 1; overflow-y: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .msg { display: flex; gap: 10px; max-width: 85%; }
  .msg.user { align-self: flex-end; flex-direction: row-reverse; }
  .msg-avatar { width: 30px; height: 30px; border-radius: 8px; background: var(--accent); display: flex; align-items: center; justify-content: center; font-size: 14px; flex-shrink: 0; }
  .msg.user .msg-avatar { background: var(--border); }
  .msg-content { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 10px 14px; }
  .msg.user .msg-content { background: var(--accent); border-color: var(--accent); }
  .msg-text { font-size: 0.85rem; line-height: 1.5; white-space: pre-wrap; }
  .msg-action { font-size: 0.65rem; color: var(--muted); margin-top: 6px; }
  .msg-action .badge { margin-left: 0; }
  .msg-image { margin-top: 8px; border-radius: 8px; max-width: 300px; border: 1px solid var(--border); }
  .msg-inline-data { margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(255,255,255,0.1); font-size: 0.75rem; display: grid; grid-template-columns: 1fr 1fr; gap: 4px; }
  .msg-inline-item { display: flex; gap: 4px; }
  .msg-inline-item span:first-child { color: var(--muted); }
  
  /* System msg */
  .msg.system { align-self: center; max-width: 100%; }
  .msg.system .msg-content { background: transparent; border: 1px dashed var(--border); border-radius: 6px; }
  .msg.system .msg-text { color: var(--muted); font-size: 0.75rem; text-align: center; }
  
  .thinking { display: flex; gap: 4px; padding: 4px; }
  .thinking span { width: 6px; height: 6px; border-radius: 50%; background: var(--muted); animation: bounce 1.2s infinite; }
  .thinking span:nth-child(2) { animation-delay: 0.2s; }
  .thinking span:nth-child(3) { animation-delay: 0.4s; }
  @keyframes bounce { 0%,60%,100% { transform: translateY(0); } 30% { transform: translateY(-6px); } }
  
  .chat-input { padding: 12px 16px; border-top: 1px solid var(--border); display: flex; gap: 8px; }
  .chat-input input { flex: 1; background: var(--surface); border: 1px solid var(--border); color: var(--text); padding: 10px 14px; border-radius: 8px; font-size: 0.85rem; outline: none; }
  .chat-input input:focus { border-color: var(--accent); }
  .chat-input button { background: var(--accent); border: none; color: white; width: 40px; border-radius: 8px; cursor: pointer; font-size: 1rem; display: flex; align-items: center; justify-content: center; }
  .chat-input button:hover { background: #6d28d9; }
  .chat-input button:disabled { opacity: 0.5; cursor: not-allowed; }
  
  /* Camera panel */
  .camera-panel { padding: 20px; flex: 1; display: flex; flex-direction: column; align-items: center; gap: 16px; overflow-y: auto; }
  .camera-frame { border: 2px solid var(--border); border-radius: 12px; overflow: hidden; max-width: 640px; width: 100%; aspect-ratio: 4/3; background: var(--surface); display: flex; align-items: center; justify-content: center; color: var(--muted); font-size: 0.85rem; }
  .camera-frame img { width: 100%; height: 100%; object-fit: cover; }
  .camera-controls { display: flex; gap: 10px; }
  
  /* Arm panel */
  .arm-panel { padding: 20px; flex: 1; overflow-y: auto; }
  .servo-row { display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--border); }
  .servo-label { width: 130px; font-size: 0.8rem; }
  .servo-slider { flex: 1; -webkit-appearance: none; appearance: none; height: 4px; background: var(--border); border-radius: 2px; outline: none; }
  .servo-slider::-webkit-slider-thumb { -webkit-appearance: none; width: 16px; height: 16px; border-radius: 50%; background: var(--accent); cursor: pointer; }
  .servo-angle { width: 40px; text-align: right; font-size: 0.8rem; font-family: monospace; color: var(--accent2); }
  .servo-go { background: var(--accent); border: none; color: white; padding: 4px 10px; border-radius: 4px; cursor: pointer; font-size: 0.75rem; }
  .servo-go:hover { background: #6d28d9; }

  /* Scrollbar */
  ::-webkit-scrollbar { width: 4px; }
  ::-webkit-scrollbar-track { background: transparent; }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 2px; }
  
  @media (max-width: 768px) {
    .layout { grid-template-columns: 1fr; }
    .sidebar { display: none; }
  }
</style>
</head>
<body>
<div class="header">
  <div class="logo">🧠</div>
  <div>
    <div class="header-title">NeuroLinux Agent</div>
    <div class="header-sub">OpenClaw-style · xArm · Cosmos · NIS Protocol</div>
  </div>
  <div style="margin-left:auto;display:flex;align-items:center;gap:8px;">
    <div class="status-label" id="statusLabel">Connecting...</div>
    <div class="status-dot" id="statusDot"></div>
  </div>
</div>

<div class="layout">
  <!-- Sidebar -->
  <div class="sidebar">
    <div class="sidebar-section">
      <h3>System</h3>
      <div class="stats-grid">
        <div class="stat-card">
          <div class="stat-label">CPU</div>
          <div class="stat-value" id="statCpu">—</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Memory</div>
          <div class="stat-value" id="statMem">—</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Temp</div>
          <div class="stat-value hot" id="statTemp">—</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Disk</div>
          <div class="stat-value" id="statDisk">—</div>
        </div>
      </div>
    </div>
    
    <div class="sidebar-section">
      <h3>Hardware</h3>
      <div id="deviceList">
        <div class="device-row"><div class="device-dot" id="xarmDot"></div><div class="device-name">xArm 1S</div><div class="device-port" id="xarmPort">—</div></div>
        <div class="device-row"><div class="device-dot" id="camDot"></div><div class="device-name">Pi Camera 3</div><div class="device-port" id="camPort">—</div></div>
      </div>
    </div>
    
    <div class="sidebar-section">
      <h3>Quick Control</h3>
      <div class="btn-grid">
        <button class="btn primary" onclick="quickCmd('xarm home')">🏠 Home</button>
        <button class="btn" onclick="quickCmd('wave')">👋 Wave</button>
        <button class="btn" onclick="quickCmd('open gripper')">✋ Open</button>
        <button class="btn" onclick="quickCmd('close gripper')">🤏 Grab</button>
        <button class="btn" onclick="quickCmd('lift')">⬆ Lift</button>
        <button class="btn" onclick="quickCmd('lower')">⬇ Lower</button>
        <button class="btn cyan" onclick="quickCmd('snapshot')">📷 Snapshot</button>
        <button class="btn cyan" onclick="quickCmd('what do you see')">👁 Cosmos</button>
        <button class="btn" onclick="quickCmd('list devices')">🔌 Devices</button>
        <button class="btn" onclick="quickCmd('system status')">📊 Status</button>
      </div>
    </div>
    
    <div class="sidebar-section" style="flex:1;overflow-y:auto;">
      <h3>Services</h3>
      <div id="serviceList"></div>
    </div>
  </div>
  
  <!-- Main Panel -->
  <div class="main">
    <div class="chat-header">
      <button class="tab active" id="tabChat" onclick="switchTab('chat')">💬 Agent Chat</button>
      <button class="tab" id="tabCamera" onclick="switchTab('camera')">📷 Camera</button>
      <button class="tab" id="tabArm" onclick="switchTab('arm')">🦾 xArm Control</button>
    </div>
    
    <!-- Chat Tab -->
    <div id="panelChat" style="display:flex;flex-direction:column;flex:1;overflow:hidden;">
      <div class="chat-messages" id="chatMessages">
        <div class="msg system">
          <div class="msg-content">
            <div class="msg-text">NeuroLinux Agent v1.0 online. Ask me anything or use a quick command. I can control the xArm, capture camera frames with Cosmos vision analysis, and answer questions via NIS Protocol AI.</div>
          </div>
        </div>
      </div>
      <div class="chat-input">
        <input type="text" id="chatInput" placeholder='Try "wave", "snapshot", "xarm home", "open gripper"...' onkeydown="handleKey(event)">
        <button id="sendBtn" onclick="sendChat()">➤</button>
      </div>
    </div>
    
    <!-- Camera Tab -->
    <div id="panelCamera" style="display:none;flex:1;overflow:hidden;">
      <div class="camera-panel">
        <div class="camera-frame" id="cameraFrame">
          <span>Click "Capture" to take a photo</span>
        </div>
        <div class="camera-controls">
          <button class="btn primary" id="captureBtn" onclick="capturePhoto()">📷 Capture</button>
          <button class="btn cyan" id="cosmosBtn" onclick="cosmosVision()">🧠 Cosmos Vision</button>
          <button class="btn" id="autoBtn" onclick="toggleAuto()">▶ Auto (5s)</button>
        </div>
        <div id="cosmosResult" style="max-width:640px;width:100%;font-size:0.8rem;color:var(--muted);padding:10px;background:var(--surface);border-radius:8px;display:none;"></div>
      </div>
    </div>
    
    <!-- Arm Tab -->
    <div id="panelArm" style="display:none;flex:1;overflow:hidden;">
      <div class="arm-panel">
        <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:16px;">
          <button class="btn primary" onclick="armCmd('all',0,500)">🏠 Home All</button>
          <button class="btn" onclick="runSequence('wave')">👋 Wave</button>
          <button class="btn" onclick="runSequence('pick')">📦 Pick Pos</button>
          <button class="btn" onclick="runSequence('grab')">🤏 Grab+Lift</button>
          <button class="btn danger" onclick="armCmd('all',0,300)">⛔ STOP</button>
        </div>
        <div id="servoControls"></div>
      </div>
    </div>
  </div>
</div>

<script>
const BASE = window.location.origin; // Same host, port 8085
let isLoading = false;
let autoTimer = null;
const SERVO_LABELS = ['Base Rotate','Shoulder','Elbow','Wrist Pitch','Wrist Roll','Gripper'];
const servoAngles = [0,0,0,0,0,0];

// ── Status polling ────────────────────────────────────────────────────────
async function pollStatus() {
  try {
    const r = await fetch(`${BASE}/system`, {signal: AbortSignal.timeout(5000)});
    if (!r.ok) throw new Error('not ok');
    const d = await r.json();
    
    document.getElementById('statusDot').className = 'status-dot online';
    document.getElementById('statusLabel').textContent = 'Agent Online';
    
    document.getElementById('statCpu').textContent = `${Math.round(d.cpu_pct||0)}%`;
    document.getElementById('statMem').textContent = d.mem_str || '—';
    document.getElementById('statTemp').textContent = d.temp || '—';
    document.getElementById('statDisk').textContent = (d.disk||'—').split(' ')[0];
    
    const xarm = d.xarm || {};
    const cam = d.camera || {};
    document.getElementById('xarmDot').className = 'device-dot' + (xarm.detected?' on':'');
    document.getElementById('xarmPort').textContent = xarm.port || 'not found';
    document.getElementById('camDot').className = 'device-dot' + (cam.detected?' on':'');
    document.getElementById('camPort').textContent = cam.detected ? `/dev/video0` : 'not found';
    
    const svcs = d.services || {};
    const svcEl = document.getElementById('serviceList');
    svcEl.innerHTML = Object.entries(svcs).map(([name, status]) => {
      const cls = status==='active'?'active':status==='activating'?'idle':'error';
      return `<div class="svc-row"><div class="svc-name">${name.replace('neurolinux-','')}</div><div class="badge ${cls}">${status}</div></div>`;
    }).join('');
  } catch {
    document.getElementById('statusDot').className = 'status-dot offline';
    document.getElementById('statusLabel').textContent = 'Offline';
  }
}
pollStatus();
setInterval(pollStatus, 8000);

// ── Chat ─────────────────────────────────────────────────────────────────
function addMsg(role, text, extra={}) {
  const container = document.getElementById('chatMessages');
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  
  let inner = `<div class="msg-avatar">${role==='user'?'👤':'🧠'}</div>`;
  inner += `<div class="msg-content">`;
  inner += `<div class="msg-text">${text.replace(/</g,'&lt;').replace(/>/g,'&gt;')}</div>`;
  
  if (extra.image_base64) {
    inner += `<img class="msg-image" src="data:image/jpeg;base64,${extra.image_base64}" alt="Camera">`;
  }
  if (extra.action === 'status' && extra.data) {
    const d = extra.data;
    inner += `<div class="msg-inline-data">
      <div class="msg-inline-item"><span>CPU:</span>${Math.round(d.cpu_pct||0)}%</div>
      <div class="msg-inline-item"><span>Mem:</span>${d.mem_str||'—'}</div>
      <div class="msg-inline-item"><span>Temp:</span>${d.temp||'—'}</div>
      <div class="msg-inline-item"><span>Disk:</span>${(d.disk||'—').split(' ')[0]}</div>
    </div>`;
  }
  if (extra.action) {
    const cls = extra.ok===false?'error':extra.action.includes('xarm')||extra.action.includes('gripper')?'active':'idle';
    inner += `<div class="msg-action"><span class="badge ${cls}">${extra.action}</span></div>`;
  }
  inner += `</div>`;
  div.innerHTML = inner;
  if (role === 'system') { div.querySelector('.msg-avatar')?.remove(); }
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return div;
}

function addThinking() {
  const container = document.getElementById('chatMessages');
  const div = document.createElement('div');
  div.className = 'msg';
  div.id = 'thinking';
  div.innerHTML = `<div class="msg-avatar">🧠</div><div class="msg-content"><div class="thinking"><span></span><span></span><span></span></div></div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}
function removeThinking() { document.getElementById('thinking')?.remove(); }

async function sendChat(text) {
  const input = document.getElementById('chatInput');
  const msg = text || input.value.trim();
  if (!msg || isLoading) return;
  
  addMsg('user', msg);
  if (!text) input.value = '';
  
  isLoading = true;
  document.getElementById('sendBtn').disabled = true;
  addThinking();
  
  try {
    const r = await fetch(`${BASE}/agent/chat`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({message: msg}),
      signal: AbortSignal.timeout(30000)
    });
    removeThinking();
    if (r.ok) {
      const d = await r.json();
      addMsg('assistant', d.response||'Done.', d);
      pollStatus(); // refresh sidebar
    } else {
      addMsg('assistant', `Error: HTTP ${r.status}`);
    }
  } catch(e) {
    removeThinking();
    addMsg('assistant', `Agent unreachable: ${e}. Is port 8085 running?`);
  } finally {
    isLoading = false;
    document.getElementById('sendBtn').disabled = false;
    document.getElementById('chatInput').focus();
  }
}

function handleKey(e) { if(e.key==='Enter') sendChat(); }

function quickCmd(cmd) {
  switchTab('chat');
  setTimeout(() => sendChat(cmd), 100);
}

// ── Camera ───────────────────────────────────────────────────────────────
async function capturePhoto() {
  document.getElementById('captureBtn').textContent = '...';
  try {
    const r = await fetch(`${BASE}/agent/chat`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({message:'snapshot'}),
      signal: AbortSignal.timeout(15000)
    });
    const d = await r.json();
    if (d.image_base64) {
      const frame = document.getElementById('cameraFrame');
      frame.innerHTML = `<img src="data:image/jpeg;base64,${d.image_base64}" alt="Pi Camera">`;
    }
  } catch(e) {
    console.error(e);
  } finally {
    document.getElementById('captureBtn').textContent = '📷 Capture';
  }
}

async function cosmosVision() {
  document.getElementById('cosmosBtn').textContent = '🔄 Analyzing...';
  const resultEl = document.getElementById('cosmosResult');
  resultEl.style.display = 'block';
  resultEl.textContent = 'Capturing frame and sending to Cosmos...';
  try {
    const r = await fetch(`${BASE}/agent/chat`, {
      method: 'POST',
      headers: {'Content-Type':'application/json'},
      body: JSON.stringify({message:'what do you see'}),
      signal: AbortSignal.timeout(30000)
    });
    const d = await r.json();
    if (d.image_base64) {
      document.getElementById('cameraFrame').innerHTML = `<img src="data:image/jpeg;base64,${d.image_base64}" alt="Pi Camera">`;
    }
    resultEl.textContent = d.response || 'No response';
    if (d.recommendations?.length) {
      resultEl.textContent += '\n\nRecommendations:\n' + d.recommendations.join('\n');
    }
  } catch(e) {
    resultEl.textContent = `Error: ${e}`;
  } finally {
    document.getElementById('cosmosBtn').textContent = '🧠 Cosmos Vision';
  }
}

function toggleAuto() {
  const btn = document.getElementById('autoBtn');
  if (autoTimer) {
    clearInterval(autoTimer); autoTimer = null; btn.textContent = '▶ Auto (5s)';
  } else {
    capturePhoto();
    autoTimer = setInterval(capturePhoto, 5000);
    btn.textContent = '⏹ Stop Auto';
  }
}

// ── Arm Control ──────────────────────────────────────────────────────────
function buildServoUI() {
  const el = document.getElementById('servoControls');
  el.innerHTML = SERVO_LABELS.map((label, i) => {
    const id = i+1;
    return `<div class="servo-row">
      <div class="servo-label">${id}. ${label}</div>
      <input type="range" class="servo-slider" min="0" max="180" step="5" value="0"
        oninput="servoAngles[${i}]=this.value;document.getElementById('sa${id}').textContent=this.value+'°'">
      <div class="servo-angle" id="sa${id}">0°</div>
      <button class="servo-go" onclick="armCmd(${id},servoAngles[${i-0}])">Go</button>
    </div>`;
  }).join('');
}
buildServoUI();

async function armCmd(servoId, angle, spd=500) {
  try {
    const r = await fetch(`${BASE}/xarm/move`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({servo_id:servoId, angle:Number(angle), speed:spd}),
      signal: AbortSignal.timeout(10000)
    });
    const d = await r.json();
    console.log('xArm:', d);
  } catch(e) { console.error('xArm error:', e); }
}

async function runSequence(type) {
  const sequences = {
    wave: [{servo:2,angle:0},{servo:2,angle:90,delay:0.4},{servo:2,angle:30,delay:0.4},{servo:2,angle:90,delay:0.4},{servo:2,angle:0,delay:0.4}],
    pick: [{servo:1,angle:45},{servo:2,angle:90},{servo:3,angle:45},{servo:4,angle:0},{servo:5,angle:0},{servo:6,angle:90}],
    grab: [{servo:6,angle:0},{servo:3,angle:90,delay:0.5},{servo:1,angle:90,delay:0.5},{servo:6,angle:90,delay:0.5}],
  };
  const steps = sequences[type];
  if (!steps) return;
  try {
    const r = await fetch(`${BASE}/xarm/sequence`, {
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({steps, speed:500}),
      signal: AbortSignal.timeout(20000)
    });
    const d = await r.json();
    console.log('Sequence:', d);
  } catch(e) { console.error('Sequence error:', e); }
}

// ── Tabs ─────────────────────────────────────────────────────────────────
function switchTab(tab) {
  ['chat','camera','arm'].forEach(t => {
    document.getElementById('panel'+t.charAt(0).toUpperCase()+t.slice(1)).style.display = 'none';
    document.getElementById('tab'+t.charAt(0).toUpperCase()+t.slice(1)).className = 'tab';
  });
  document.getElementById('panel'+tab.charAt(0).toUpperCase()+tab.slice(1)).style.display = 'flex';
  document.getElementById('tab'+tab.charAt(0).toUpperCase()+tab.slice(1)).className = 'tab active';
}
</script>
</body>
</html>"""

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

print("Pushing agentic dashboard HTML...")
with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(DASHBOARD_HTML)
print("HTML written.")

# Now update the agent script to serve static files
STATIC_ADDITION = '''

# ── Serve the agentic dashboard ───────────────────────────────────────────
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
import pathlib

STATIC_DIR = pathlib.Path("/opt/neurolinux/static")
STATIC_DIR.mkdir(parents=True, exist_ok=True)

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    """Serve the agentic dashboard UI"""
    index = STATIC_DIR / "index.html"
    if index.exists():
        return HTMLResponse(content=index.read_text())
    return HTMLResponse("<h1>NeuroLinux Agent</h1><p>Dashboard loading...</p>")

'''

# Read current agent script
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent_content = f.read().decode()

# Add static serving before if __name__
if 'StaticFiles' not in agent_content and '"/", response_class' not in agent_content:
    agent_content = agent_content.replace(
        'if __name__ == "__main__":',
        STATIC_ADDITION + 'if __name__ == "__main__":'
    )
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(agent_content)
    print("Agent updated with dashboard route.")
else:
    # Just update the HTML
    print("Agent already has dashboard route (HTML updated).")

sftp.close()

# Compile check and restart
def run(cmd):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(30)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            import time; time.sleep(0.05)
        out += ch.recv(65536)
    except: pass
    ch.close()
    return out.decode(errors='replace').strip()

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo COMPILE_OK')
print("Compile:", r)

if 'COMPILE_OK' in r:
    print("Restarting agent...")
    print(run('sudo systemctl restart neurolinux-agent'))
    import time; time.sleep(4)
    print("Status:", run('systemctl is-active neurolinux-agent'))
    r2 = run('curl -s --max-time 5 http://127.0.0.1:8085/ | head -c 100')
    print("Local test:", r2[:150])

ssh.close()
print("\nDone! Dashboard at http://192.168.1.163:8085/")
