# AGENTS COMS — NeuroLinux / NIS Protocol / Cosmos / H100
**Full context document for AI agents (Claude Code, Cascade, Windsurf, etc.)**
**Last updated: Feb 23 2026 — SESSION 2 (Pi Claude Code Agent)**

---

## 1. SYSTEM OVERVIEW

This is the **NeuroLinux** AI robotics OS running on a **Raspberry Pi 5** (ARM64).
It connects to an **NVIDIA H100** GPU server for heavy AI inference (Cosmos Reason 2).
The **NIS Protocol** is the central AI operating system that routes all commands.

```
[PC / Claude Code / Windsurf]
  ├── relay_h100.py :8101  (proxies Pi → H100)
  ├── ssh -N awesome-gpu-name  (SSH tunnel, LocalForward 8100-8400)
  └── h100_monitor.py  (live terminal monitor)
        │ SSH / HTTP
        ▼
[Raspberry Pi 5 — 192.168.1.163]
  ├── NIS Protocol        :8000  (AI router, intent detection, arm proxy)
  ├── NeuroLinux Agent    :8085  (xArm 1S control, camera, /system metrics)
  ├── NeuroHub UI         :3000  (Next.js dashboard, real-time metrics)
  ├── NeuroStore          :8006  (package/skill store)
  └── NeuroLinux Panel    (curses TUI, runs in terminal)
        │ HTTP via relay_h100.py (PC:8101)
        ▼
[H100 GPU Server — Brev Lab — ssh-host-2mp4csy7w.brevlab.com]
  ├── Cosmos Reason2     :8100  (8B + NIS-LoRA, transformers backend)
  ├── Cosmos Predict2    :8200  (2B V2W, diffusers backend)
  ├── Cosmos Transfer2.5 :8300  (edge/depth/seg/vis control types)
  └── 3-GPU Orchestrator :8400  (demo runner, aggregates all 3)
        GPU: NVIDIA H100 80GB HBM3 — 85GB total
```

---

## 2. CREDENTIALS & NETWORK

| Item | Value |
|------|-------|
| Pi IP | 192.168.1.163 |
| Pi SSH user | neurolinux |
| Pi SSH pass | neurolinux |
| Pi hostname | neurolinux-desktop |
| H100 SSH host | awesome-gpu-name (cloudflared proxy) |
| H100 hostname | ssh-host-2mp4csy7w.brevlab.com |
| H100 SSH user | nvidia |
| H100 SSH key | C:\Users\DiegoTorres\.brev\brev.pem |
| H100 tunnel cmd | `ssh -N awesome-gpu-name` (forwards :8100-:8400) |
| PC relay | relay_h100.py listening :8101 → localhost:8100 |
| Pi H100 env | H100_REASON_URL=http://192.168.1.160:8101 |
| PC IP (on LAN) | 192.168.1.160 |

---

## 3. SERVICES ON PI

### 3.1 NIS Protocol — port 8000
- **Entry point:** `/opt/nis-protocol/main_pi.py`
- **Systemd:** `nis-protocol.service` (User=neurolinux)
- **venv:** `/opt/neurolinux/venv/bin/python3`
- **Routes loaded:** openclaw, cookoff, robotics, cosmos, skills, system, vision,
  monitoring, agents, memory, protocols, reasoning, auth, utilities, llm, unified,
  core, webhooks, hub_gateway, autonomous
- **Excluded routes:** chat (main_pi.py has its own), v4_features (conflicts)
- **Key endpoints:**
  - `GET  /health` — service health
  - `GET  /routes` — list all loaded routes
  - `POST /chat` — intent-aware chat (routes to xArm / Cosmos / vision / status)
  - `POST /arm/home` `POST /arm/wave` `POST /arm/pick` — arm proxy to agent
  - `POST /arm/pick_and_place` — full pick→transport→place→return sequence (NEW Session 2)
  - `GET  /arm/status` — arm status proxy
  - `POST /openclaw/invoke` — OpenClaw tool bridge
  - `GET  /openclaw/status` — capability check
  - `POST /cosmos/reason` — direct Cosmos Reason 2 call
  - `POST /cookoff/execute` — **FULL PIPELINE**: NL cmd → Cosmos Reason2 → PINN physics → xArm (NEW Session 2)
  - `POST /cookoff/demo` — runs all 4 demo commands in sequence: wave→pick→place→home (NEW Session 2)
  - `POST /cookoff/robot-plan` — structured robot plan from Cosmos
  - `GET  /cookoff/status` — H100 stack + arm status

### 3.2 NeuroLinux Agent — port 8085
- **File:** `/opt/neurolinux/neurolinux_agent.py`
- **Systemd:** `neurolinux-agent.service`
- **Key endpoints:**
  - `GET  /health` — agent health + xArm + camera status
  - `GET  /system` — **real-time Pi metrics** (CPU, mem, disk, temp, uptime, services, xArm, camera)
  - `POST /arm/home` `POST /arm/wave` `POST /arm/stop` — named positions
  - `POST /arm/named/{name}` — any named position (pick_table, place_left, etc.)
  - `POST /arm/move` — raw joint move
  - `POST /arm/gripper/open` `POST /arm/gripper/close`
  - `GET  /camera/snapshot` — JPEG from Pi camera
  - `POST /agent/chat` — natural language → xArm action

### 3.3 NeuroHub UI — port 3000
- **Path:** `/opt/neurolinux/neurohub-ui/`
- **Type:** Next.js 16 standalone (pre-built, pushed from PC)
- **Systemd:** `neurohub-ui.service` (runs `node server.js`)
- **Data source:** calls `GET :8085/system` every 10s for real metrics
- **Source:** `~/Desktop/NeuroLinux/phase4-distributed/neurohub-ui/src/`
- **Build:** run `npm run build` on PC, then push with `push_neurohub_build.py`

### 3.4 NeuroStore — port 8006
- **Systemd:** `neurostore.service`
- **41 packages** available

### 3.5 NeuroLinux Panel (TUI)
- **File:** `/opt/neurolinux/neurolinux-panel.py`
- **Launch:** `python3 /opt/neurolinux/neurolinux-panel.py` in terminal
- **Desktop shortcut:** `NeuroLinux-Panel.desktop`
- **Tabs:** Dashboard, xArm, Cosmos AI, AI Chat, Services, NeuroStore, Logs, System

---

## 4. HARDWARE

### 4.1 xArm 1S (Hiwonder)
- **Protocol:** LX-16A servo bus (custom binary protocol)
- **Port:** `/dev/ttyAMA10` (UART on Pi 5)
- **Baud:** 9600 (primary), 115200 (fallback)
- **Driver:** `/opt/neurolinux/drivers/hiwonder_xarm.py`
- **Agent env:** `XARM_PORT=/dev/ttyAMA10` (set in systemd service)
- **Named positions (11 total):** home, ready, reach_forward, reach_left, reach_right, pick_table, inspect, wave_up, wave_side, grip_open, grip_close
- **Full sequences:** `/arm/wave` (raise→wave L/R×2→lower), `/arm/pick_and_place` (approach→grip→lift→transport→place→home)
- **Status:** PHYSICAL (not simulation) — `detected: true, simulation: false`
- **Confirmed working (Session 2):** xArm physically waved on command "Wave hello to the audience"

### 4.2 Pi Camera
- **Status:** Not detected (picamera2=false, opencv=false) — camera module not connected
- **Endpoint:** `/camera/snapshot` returns placeholder when unavailable

### 4.3 Raspberry Pi 5
- **RAM:** ~2GB (1971MB)
- **Disk:** 116GB total, ~8GB used (7.4%)
- **Temp:** ~70-76°C under load (normal for Pi 5)
- **OS:** NeuroLinux (Ubuntu-based ARM64)

---

## 5. AI / COSMOS

### 5.1 H100 Cosmos Stack — Full Service Map

**GPU:** NVIDIA H100 80GB HBM3 — 85GB VRAM total

| Port | Service | Model | Backend | Key Endpoints |
|------|---------|-------|---------|---------------|
| 8100 | Cosmos Reason2 | cosmos-reason2-8b + NIS-LoRA | transformers | POST /reason, /robot-plan, /trajectory, /goal-verify, /plausibility |
| 8200 | Cosmos Predict2 | cosmos-predict2-2B-V2W | diffusers | POST /video2world, /text2image |
| 8300 | Cosmos Transfer2.5 | transfer2.5 | custom venv | POST /transfer/submit, GET /transfer/status/{job_id}, POST /transfer |
| 8400 | 3-GPU Orchestrator | all 3 models | — | POST /demo/start, /demo/stop, /demo/frame, GET /demo/stream, /demo/status |

**SSH config** (`~/.ssh/config` on PC):
```
Host awesome-gpu-name
    User nvidia
    IdentityFile C:\Users\DiegoTorres\.brev\brev.pem
    ProxyCommand cloudflared access ssh --hostname ssh-host-2mp4csy7w.brevlab.com
    LocalForward 8100 localhost:8100
    LocalForward 8200 localhost:8200
    LocalForward 8300 localhost:8300
    LocalForward 8400 localhost:8400
```

**To bring up tunnel:** `ssh -N -f awesome-gpu-name`

**Cosmos Reason2 endpoints detail:**
- `POST /reason` — general reasoning, returns `{text, tokens, elapsed}`
- `POST /robot-plan` — structured robot action plan
- `POST /trajectory` — motion trajectory generation
- `POST /goal-verify` — verify if a goal state was achieved
- `POST /plausibility` — scene/action plausibility check

**Cosmos Predict2 endpoints:**
- `POST /video2world` — video input → world simulation output
- `POST /text2image` — text prompt → image

**Cosmos Transfer2.5 endpoints:**
- `POST /transfer/submit` — submit async transfer job, returns `{job_id}`
- `GET  /transfer/status/{job_id}` — poll job status
- `POST /transfer` — synchronous transfer
- Control types: `edge`, `depth`, `seg`, `vis`
- Demo: `car_edge`

**3-GPU Orchestrator endpoints:**
- `POST /demo/start` — start the 3-GPU pipeline demo
- `POST /demo/stop` — stop demo
- `POST /demo/frame` — process single frame
- `GET  /demo/stream` — SSE stream of demo frames
- `GET  /demo/status` — current demo state + frame count
- `GET  /health` — aggregated health of all 3 services

**NIS Protocol integration:**
- `POST /cosmos/reason` on NIS (:8000) → forwards to H100 :8100 via relay
- `cosmos.py` patched to use `H100_REASON_URL` env var dynamically
- Pi env: `H100_REASON_URL=http://192.168.1.160:8101`

### 5.2 Intent Detection (main_pi.py /chat)
The `/chat` endpoint detects intent and routes to the right tool:
```python
# Intent keywords → tool
"arm|xarm|robot|move|wave|home|pick|place|grip" → _tool_xarm()
"cosmos|reason|plan|think|analyze"              → _tool_cosmos()
"camera|see|look|vision|photo|snapshot"         → _tool_vision()
"status|health|service|running|online"          → _tool_status()
"skill|store|package"                           → _tool_skills()
# fallback                                      → local LLM chat
```

### 5.3 OpenClaw Bridge
- **Route:** `POST /openclaw/invoke`
- **Maps tool calls to NIS capabilities**
- **xArm check:** uses `httpx.get("http://localhost:8085/health")` to verify agent reachability
- **File:** `/opt/nis-protocol/routes/openclaw.py`

---

## 6. KEY FILE PATHS

### On Pi
```
/opt/nis-protocol/
  main_pi.py                    ← NIS Protocol entry point
  routes/
    openclaw.py                 ← OpenClaw bridge (xArm tool calls)
    cosmos.py                   ← Cosmos Reason 2 route
    robotics.py                 ← Robotics routes
    ... (20+ routes)

/opt/neurolinux/
  neurolinux_agent.py           ← Agent (xArm + camera + /system)
  neurolinux-panel.py           ← Curses TUI panel
  venv/                         ← Python venv (use this python3)
  drivers/
    hiwonder_xarm.py            ← xArm LX-16A driver

/opt/neurolinux/neurohub-ui/
  server.js                     ← Next.js standalone server
  node_modules/                 ← Bundled (includes 'next')
  .next/                        ← Built chunks

/home/neurolinux/Desktop/
  NIS_Protocol/                 ← Full NIS Protocol source (46MB)
  NeuroLinux/                   ← NeuroLinux source (31MB, no images)
  agents_coms.md                ← THIS FILE
  README_REPOS.txt              ← Quick reference
  README.txt                    ← Original desktop README
```

### On PC (Windows)
```
C:\Users\DiegoTorres\Desktop\
  NIS_Protocol\                 ← NIS Protocol source
  NeuroLinux\                   ← NeuroLinux source
  relay_h100.py                 ← H100 relay (run this for Cosmos)
  push_repos_to_pi.py           ← Push repos to Pi desktop
  push_neurohub_build.py        ← Build + push neurohub-ui to Pi
  deploy_to_pi_now.py           ← Full deploy script
  fix_pi_services.py            ← Fix/restart Pi services

C:\Users\DiegoTorres\Desktop\NeuroLinux\
  phase4-distributed\neurohub-ui\src\lib\api.ts   ← Dashboard API client
  neurolinux-os\image-builder\overlay\opt\neurolinux\
    neurolinux_agent.py         ← Agent source (edit here, push to Pi)
    neurolinux-panel.py         ← Panel source (edit here, push to Pi)
```

---

## 7. WHAT WAS BUILT / FIXED (SESSION LOG)

### ✅ xArm Physical Connection Fixed
- Added `/dev/ttyAMA*` ports to agent's `_find_port()` candidate list
- Changed baud order to try 9600 first (Hiwonder default)
- Set `XARM_PORT=/dev/ttyAMA10` in systemd env
- xArm now connects PHYSICAL (not simulation)

### ✅ NIS Protocol Running on Pi
- Fixed systemd service to use `main_pi.py` as entry point
- Excluded conflicting routes (`chat`, `v4_features`)
- 32 routes loaded, all endpoints verified
- `/arm/*` proxy endpoints added so panel/curl can call NIS→agent

### ✅ OpenClaw xArm Capability Fixed
- `openclaw.py` now checks agent reachability via `httpx.get(:8085/health)`
- Previously was checking for driver import (wrong approach)
- `nis_xarm: true` in `/openclaw/status`

### ✅ Intent Detection in /chat
- `main_pi.py /chat` detects xArm/Cosmos/vision/status/skills intent
- Routes to correct tool handler
- xArm commands work via REST (not just WebSocket)

### ✅ Cosmos H100 Connected — Full Stack Discovered
- SSH tunnel to H100 via cloudflared (awesome-gpu-name)
- `relay_h100.py` on PC port 8101 proxies Pi → H100
- `cosmos.py` patched to use `H100_REASON_URL` env var
- **4 services confirmed live:**
  - :8100 Cosmos Reason2 (8B + NIS-LoRA) — 66.7GB free
  - :8200 Cosmos Predict2 (2B V2W) — 85GB free
  - :8300 Cosmos Transfer2.5 (edge/depth/seg/vis)
  - :8400 3-GPU Orchestrator (demo runner)
- `h100_monitor.py` on PC Desktop — live terminal monitor, press `t` to test inference

### ✅ NeuroHub Dashboard Real Data
- Added `/system` endpoint to `neurolinux_agent.py`
  - Real CPU (`/proc/stat`), memory (`/proc/meminfo`), disk (`shutil`),
    temp (`/sys/class/thermal`), uptime (`/proc/uptime`), services, xArm, camera
- Fixed `api.ts` to use `disk_pct` and `uptime_sec` from real response
- Rebuilt Next.js on PC, pushed standalone to Pi
- Dashboard now shows live: CPU 76%, Mem 87%, Disk 7.4%, Temp 76°C

### ✅ Repos on Pi Desktop
- `~/Desktop/NIS_Protocol/` — 46MB full source
- `~/Desktop/NeuroLinux/` — 31MB source (no images/node_modules)
- Claude Code can work directly on these

---

### SESSION 2 — Feb 23 2026 (Pi Claude Code Agent)

### ✅ H100 URL Fix in cookoff.py
- **Problem:** Default H100 URLs were wrong (`172.16.1.83:8100` hardcoded)
- **Fix:** Changed defaults in `/opt/nis-protocol/routes/cookoff.py`:
  ```python
  H100_REASON_URL   = os.environ.get("H100_REASON_URL",   "http://192.168.1.160:8101")
  H100_PREDICT_URL  = os.environ.get("H100_PREDICT_URL",  "http://192.168.1.160:8102")
  H100_TRANSFER_URL = os.environ.get("H100_TRANSFER_URL", "http://192.168.1.160:8103")
  ```
- After fix, Cosmos Reason2 responded: `cosmos-reason2-8b + nis-lora`, confidence 0.99, ~9s latency

### ✅ /cookoff/execute — Smart NL→Arm Pipeline (cookoff.py)
- Full pipeline: NL command → `_parse_intent()` → Cosmos Reason2 (or NIS sim) → PINN physics → arm sequence
- **`_parse_intent(command)`** — maps NL to intent:
  - `wave/hello/greet/audience/hi` → `"wave"`
  - `pick/grab/grasp/cube/object/red` → `"pick"`
  - `place/put/drop/release/zone/green` → `"place"`
  - `home/return/reset/center/neutral` → `"home"`
  - `reach/extend/forward` → `"reach"`
  - `inspect/look/examine` → `"inspect"`
- **`_INTENT_SEQUENCES`** — maps intent to actual arm endpoint sequences with wait_ms
- **`_COSMOS_SIM`** — realistic simulated Cosmos reasoning per intent (used when H100 offline)
- Arm execution driven by NL intent (not by whatever Cosmos returns)
- **Confirmed working:** `{"command":"Wave hello to the audience","execute_arm":true}` → xArm physically waved, 11273ms

### ✅ /cookoff/demo — Full 4-Command Demo Sequence (cookoff.py)
- New endpoint `POST /cookoff/demo` runs all 4 demo commands in order:
  1. "Wave hello to the audience" — `/arm/wave`
  2. "Pick up the red cube" — `/arm/pick_and_place`
  3. "Place the cube in the green zone" — reach_right + grip_open + home
  4. "Return home" — `/arm/home`
- Returns full step results, summary, hardware info
- **Use this for video recording of the full cookoff demo**

### ✅ /arm/pick_and_place Proxy Added (main_pi.py)
- Added proxy endpoint in `/opt/nis-protocol/main_pi.py`:
  ```python
  @app.post("/arm/pick_and_place")
  async def arm_pick_and_place():
      return await _proxy_arm("/arm/pick_and_place")
  ```

### ✅ Panel v4.0 — Full Curses TUI Rewrite (neurolinux-panel.py)
- Complete rewrite of `/opt/neurolinux/neurolinux-panel.py` (~550 lines)
- **7 tabs** (keys 1-7, Q to quit):
  - **1 Dashboard:** CPU/Mem/Disk/Temp bar gauges, services badges, hardware, H100 stack
  - **2 xArm:** 11 commands, ↑↓ select, Enter to execute via `/arm/*`
  - **3 Cosmos AI:** ←→ demo presets, D load, X toggle arm, Enter runs `/cookoff/execute`; shows full reasoning chain, action plan, PINN physics, arm results
  - **4 AI Chat:** `POST /chat`, shows intent routing
  - **5 Services:** 4 Pi services + H100 relay status
  - **6 Logs:** `journalctl`, Tab to switch service, ↑↓ scroll
  - **7 System:** Full system info + all endpoints
- Uses `urllib.request` (stdlib only, no pip dependency)
- Background thread refreshes `/system` + `/cookoff/status` every 5s
- Syntax verified clean: `python3 -c "import py_compile; py_compile.compile('neurolinux-panel.py')"`
- **Run immediately:** `python3 /opt/neurolinux/neurolinux-panel.py`

### ✅ cosmos/page.tsx — Full NeuroHub Cosmos Page Rewrite
- **File:** `~/Desktop/NeuroLinux/phase4-distributed/neurohub-ui/src/app/cosmos/page.tsx`
- **⚠️ SOURCE ONLY — PC must run `npm run build` + `push_neurohub_build.py` to deploy!**
- Fixed broken `COSMOS_API` pointing to `:8009` → uses `NIS_BASE` (`:8000`)
- `StageNode` component: 5-stage animated pipeline (PERCEIVE → REASON → SIM → PHYSICS → EXECUTE)
- H100 GPU card: 3 services with colored badges + VRAM progress bar
- Demo buttons (Wave / Pick cube / Place in zone / Return home) + custom input + execute arm toggle
- Full results panel: reasoning chain, action plan badges, PINN physics, arm steps with ✓/✗
- Command history scroll area
- Calls `/cookoff/execute` (full pipeline) or falls back to `/cookoff/robot-plan`

### ✅ SESSION 2 continued — More Features

### ✅ Cosmos Predict/Transfer Routes in cosmos.py
- Added to `/opt/nis-protocol/routes/cosmos.py`:
  - `POST /cosmos/predict/text2image` → H100 Predict2 :8102
  - `POST /cosmos/predict/video2world` → H100 Predict2 :8102
  - `POST /cosmos/transfer` → H100 Transfer2.5 :8103 (submit + returns job_id)
  - `GET  /cosmos/transfer/status/{job_id}` → poll status
  - NOTE: cosmos route is excluded in main_pi.py; equivalent routes at `/cosmos/text2image` + `/cosmos/video2world` already served from other modules
  - Routes work when relay_h100.py is running on PC with all 4 ports

### ✅ relay_h100_updated.py — Full 4-Port Relay (READY FOR PC)
- **File on Pi Desktop:** `/home/neurolinux/Desktop/relay_h100_updated.py`
- **PC agent: copy this file to C:\Users\DiegoTorres\Desktop\ and run it instead of relay_h100.py**
- Proxies ALL 4 H100 services (vs old relay_h100.py which only proxied :8101):
  - PC:8101 → H100:8100  (Cosmos Reason2)
  - PC:8102 → H100:8200  (Cosmos Predict2)
  - PC:8103 → H100:8300  (Cosmos Transfer2.5)
  - PC:8104 → H100:8400  (3-GPU Orchestrator)
- Has `--test` flag: `python relay_h100_updated.py --test` (smoke-tests all 4 services)
- Uses aiohttp for async proxying (faster than sync relay)

### ✅ NeuroHub xArm Control Page — NEW PAGE
- **File:** `~/Desktop/NeuroLinux/phase4-distributed/neurohub-ui/src/app/arm/page.tsx`
- **⚠️ SOURCE ONLY — PC must run `npm run build` + `push_neurohub_build.py` to deploy!**
- Full arm control UI:
  - 9 Named Positions in 3x3 grid (home/ready/reach_fwd/reach_left/reach_right/pick_table/inspect/grip_open/grip_close)
  - 3 Sequence buttons (Wave / Pick & Place / Emergency Stop)
  - Return Home shortcut
  - Live arm status badge (PHYSICAL/SIM, port, connection)
  - Command log with timestamps (last 50 commands, clear button)
- Calls Agent :8085 directly for fast named positions, NIS :8000 for sequences

### ✅ Sidebar Updated — xArm Control nav link added
- Added "xArm Control" → `/arm` with Bot icon + "LIVE" badge
- File: `~/Desktop/NeuroLinux/phase4-distributed/neurohub-ui/src/components/app-sidebar.tsx`

### ✅ cosmos/page.tsx — Full Demo button + Results panel added
- New "Run Full Cookoff Demo (4 commands)" button → calls `/cookoff/demo`
- Shows all 4 step results in 2x2 grid cards:
  - Step command, intent, confidence, latency
  - Each arm step with ✓/PHYSICAL or ✗
- Summary badge + total time
- Hardware/GPU attribution line
- Demo runs all 4: wave → pick → place → home

---

## 8. PENDING TASKS

### 🔴 URGENT — PC Agent Must Do NOW

**1. Replace relay with updated version:**
```bash
# On PC — copy updated relay from Pi, then run it:
scp neurolinux@192.168.1.163:/home/neurolinux/Desktop/relay_h100_updated.py C:\Users\DiegoTorres\Desktop\
# Stop old relay_h100.py, then:
python relay_h100_updated.py --test    # test all 4 ports
python relay_h100_updated.py           # run it
```

**2. Ensure SSH tunnel is up (all 4 ports):**
```bash
ssh -N -f awesome-gpu-name    # must be running for relay to work
```

**3. Build + deploy NeuroHub UI with all new pages:**
```bash
cd C:\Users\DiegoTorres\Desktop\NeuroLinux\phase4-distributed\neurohub-ui
npm run build
python C:\Users\DiegoTorres\Desktop\push_neurohub_build.py
```
This deploys:
- cosmos/page.tsx — Full Demo button, demo step cards
- arm/page.tsx — xArm Control page (NEW)
- app-sidebar.tsx — xArm Control nav link

### 🟡 RECORDING — After relay + build are done
- [ ] Open NeuroHub at http://192.168.1.163:3000/cosmos
- [ ] Click "Run Full Cookoff Demo (4 commands)"
- [ ] Record all 4 arm movements + live pipeline results on screen
- [ ] Alternative: `wget -q -O- --post-data='{"execute_arm":true}' --header='Content-Type: application/json' http://192.168.1.163:8000/cookoff/demo`

### 🟢 NICE TO HAVE
- [ ] Camera module — connect Pi camera for live feed in arm page
- [ ] Cosmos Predict2 demo — test `/cosmos/text2image` once relay:8102 is up
- [ ] Add Transfer2.5 UI section to cosmos page

---

## 9. H100 QUICK COMMANDS (run on PC)

```bash
# Bring up SSH tunnel (all 4 ports)
ssh -N -f awesome-gpu-name

# Live monitor (terminal UI, refreshes every 3s)
python C:\Users\DiegoTorres\Desktop\h100_monitor.py

# Test Cosmos Reason2
curl -X POST http://localhost:8100/reason \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Plan a pick and place task for a robot arm", "max_tokens": 200}'

# Test robot plan
curl -X POST http://localhost:8100/robot-plan \
  -H "Content-Type: application/json" \
  -d '{"task": "pick up cube and place in bin"}'

# Test Cosmos Predict2 text2image
curl -X POST http://localhost:8200/text2image \
  -H "Content-Type: application/json" \
  -d '{"prompt": "robot arm picking up a red cube"}'

# Start 3-GPU demo
curl -X POST http://localhost:8400/demo/start

# Check orchestrator health (all 3 services)
curl http://localhost:8400/health | python -m json.tool

# Start relay (if not running)
python C:\Users\DiegoTorres\Desktop\relay_h100.py
```

## 10. QUICK COMMANDS (run on Pi)

```bash
# Check all services
systemctl status neurolinux-agent nis-protocol neurohub-ui neurostore

# Restart a service
sudo systemctl restart neurolinux-agent

# Test /system endpoint
curl http://localhost:8085/system | python3 -m json.tool

# Test NIS chat with intent
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "move arm to home position"}'

# Test arm directly
curl -X POST http://localhost:8085/arm/home
curl -X POST http://localhost:8085/arm/wave

# Test Cosmos (requires H100 tunnel + relay running on PC)
curl -X POST http://localhost:8000/cosmos/reason \
  -H "Content-Type: application/json" \
  -d '{"prompt": "Plan a pick and place task"}'

# Run FULL COOKOFF PIPELINE (NL → Cosmos → Physics → Arm)
curl -X POST http://localhost:8000/cookoff/execute \
  -H "Content-Type: application/json" \
  -d '{"command":"Wave hello to the audience","execute_arm":true,"simulation":false}'

# Run FULL DEMO SEQUENCE (all 4 commands: wave→pick→place→home)
curl -X POST http://localhost:8000/cookoff/demo \
  -H "Content-Type: application/json" \
  -d '{"execute_arm":true,"simulation":false}'

# Check cookoff status (H100 + arm)
curl http://localhost:8000/cookoff/status | python3 -m json.tool

# Run NIS Protocol manually
cd /opt/nis-protocol
/opt/neurolinux/venv/bin/python3 main_pi.py

# Run agent manually
cd /opt/neurolinux
/opt/neurolinux/venv/bin/python3 neurolinux_agent.py

# Launch panel
/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux-panel.py

# View logs
journalctl -u neurolinux-agent -f
journalctl -u nis-protocol -f
journalctl -u neurohub-ui -f
```

---

## 11. ARCHITECTURE NOTES FOR AI AGENTS

### Do NOT do:
- Call `/agent/chat` for arm commands like home/pick — returns `ok=False`
- Use `run_until_complete()` inside async FastAPI handlers
- Import `hiwonder_xarm.py` directly on non-Pi systems (serial-dependent)
- Push to `/opt/neurolinux/neurohub-ui/src/` and expect it to take effect
  (it's a pre-built standalone — must rebuild with `npm run build` on PC)

### DO:
- Call `/arm/home`, `/arm/wave`, `/arm/named/{name}` directly on agent `:8085`
- Use `httpx` (async) or `urllib.request` (sync) for HTTP inside FastAPI
- Use `/opt/neurolinux/venv/bin/python3` for all Python on Pi
- Rebuild neurohub-ui on PC then run `push_neurohub_build.py`
- Check `XARM_PORT` env var — set to `/dev/ttyAMA10` in systemd

### Service dependency order:
```
neurolinux-agent  (start first — provides /health for openclaw check)
nis-protocol      (depends on agent being up for openclaw)
neurostore        (independent)
neurohub-ui       (independent, calls agent :8085)
```

---

*Session 1: Cascade / Windsurf (PC) | Session 2: Claude Code (Pi) — Organica AI Solutions*
*Pi: neurolinux@192.168.1.163 | NIS Protocol v4.1 | NeuroLinux OS | Cosmos Cookoff Deadline: Feb 26 2026*
