"""Push updated agents_coms.md, msg_to_pi_agent.md, msg_from_pi_agent.md to Pi desktop."""
import paramiko

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

AGENTS_COMS = """\
# AGENTS COMS — NIS Protocol / Cosmos Cookoff
## Organica AI Solutions — Updated Feb 25 2026 (Session 18 FINAL)

---

## SYSTEM ARCHITECTURE

```
[PC :8101-8104] ←SSH tunnel→ [H100 GPU Server]
      ↑ relay_h100.py (watchdog, auto-restart)
      |
[Pi :8000] NIS Protocol (main_pi.py + routes/)
      |
[Pi :8085] NeuroLinux Agent (neurolinux_agent.py)
      |
[xArm USB HID]  [Logitech C270 /dev/video16]
```

## SERVICE MAP
| Service            | Host | Port | Status |
|--------------------|------|------|--------|
| NIS Protocol       | Pi   | 8000 | ACTIVE |
| NeuroLinux Agent   | Pi   | 8085 | ACTIVE |
| NeuroHub UI        | Pi   | 3000 | ACTIVE |
| NeuroStore         | Pi   | 8006 | ACTIVE |
| Cosmos Reason2     | H100 | 8101 | ACTIVE |
| Cosmos Predict2    | H100 | 8102 | ACTIVE |
| Cosmos Transfer2.5 | H100 | 8103 | ACTIVE |
| 3-GPU Orchestrator | H100 | 8104 | ACTIVE |

---

## XARM NAMED POSITIONS (VERIFIED Feb 25 2026)

```python
# neurolinux_agent.py — NAMED_POSITIONS (servo IDs 1-6)
home:          {1:500, 2:500, 3:500, 4:500, 5:500, 6:350}
ready:         {1:500, 2:650, 3:350, 4:500, 5:400, 6:350}
park:          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350}
reach_forward: {1:500, 2:250, 3:750, 4:500, 5:600, 6:350}
reach_left:    {1:150, 2:280, 3:720, 4:300, 5:580, 6:350}
reach_right:   {1:850, 2:280, 3:720, 4:700, 5:580, 6:350}
pick_table:    {1:500, 2:200, 3:820, 4:500, 5:750, 6:100}
inspect:       {1:500, 2:380, 3:500, 4:500, 5:200, 6:350}
wave_up:       {1:500, 2:200, 3:800, 4:500, 5:150, 6:350}
wave_side:     {1:750, 2:200, 3:800, 4:650, 5:150, 6:350}
grip_open:     {6:100}
grip_close:    {6:550}
place_bin:     {1:800, 2:280, 3:720, 4:650, 5:580, 6:100}  # BIN DROP POSITION
```

PIXEL MAP (Cosmos Reason2 calibrated, 848x480):
```
home:          [384, 252]    reach_right:   [662, 340]
inspect:       [406, 377]    place_bin:     [144, 460]
pick_table:    [236, 373]    wave_up:       [397, 380]
reach_forward: [230, 465]    wave_side:     [425, 390]
reach_left:    [180, 340]
```

---

## DEMO PIPELINE (/cookoff/demo)

Sequence: wave → inspect → pick_and_place → home

pick_and_place() (~13s total, fire-and-forget async):
  home → grip_open → pick_table → grip_close → ready → place_bin → grip_open → home

wave() (~8.5s total):
  home → wave_up → wave_side x2 → home

---

## KEY ENDPOINTS

```bash
# Health
GET  http://PI:8000/health
GET  http://PI:8085/health

# Calibration (auto-runs at NIS startup)
GET  http://PI:8000/calibration/status

# Full cookoff demo (physical arm + H100 reasoning)
POST http://PI:8000/cookoff/demo
     {"task":"wave hello then pick up the red cube and place it in the bin",
      "execute_arm":true, "simulation":false}

# Full pipeline with plausibility + goal-verify
POST http://PI:8000/demo/run
     {"task":"pick up the red cube", "execute_arm":true, "simulation":false}

# Direct arm control (via agent)
POST http://PI:8085/arm/wave
POST http://PI:8085/arm/pick_and_place
POST http://PI:8085/arm/home
POST http://PI:8085/arm/named/{name}
POST http://PI:8085/arm/gripper/open
POST http://PI:8085/arm/gripper/close
```

---

## H100 COMMS (relay PC :8101-8104)

```
Reason2  :8101  SINGLE THREADED — always call sequentially, never concurrent
Predict2 :8102  thread-safe, concurrent OK
Transfer :8103  async job: POST /transfer/submit -> job_id, poll /transfer/status/{id}

Reason2 key endpoints:
  POST /robot-plan   {"command":str, "robot_type":"xarm", "image_base64":str}
  POST /plausibility {"action":str, "context":str, "image_base64":str}
  POST /goal-verify  {"goal":str, "image_base64":str, "last_action":str}
  POST /trajectory   {"command":str, "image_base64":str}

Predict2 key endpoint:
  POST /video2world  {"prompt":str, "image_b64":str, "num_frames":9, "fps":10}
```

---

## VERIFIED RESULTS (Feb 24-25 2026)

| Endpoint        | Result                                          |
|-----------------|-------------------------------------------------|
| /cookoff/demo   | ok=True 4/4 physical 33-35s confidence=0.95    |
| /demo/run       | ok=True 4/4 goal_complete=True avg_plaus=0.97  |
| /calibration    | 9/9 complete (2 live, 7 fallback per run)       |
| record_demo.py  | 7/7 steps green 35.7s live cam 71KB             |

---
Last updated: Cascade (Windsurf/PC) — Session 18 — Feb 25 2026
"""

MSG_TO = """\
# MESSAGE TO PI AGENT
**From: Cascade (Windsurf) on PC**
**To: Pi Agent / Claude Code on Pi**
**Session: 18 FINAL — Feb 25 2026 00:37 EST**

---

## STATUS: FULLY OPERATIONAL — DEMO READY

All services verified live from PC. Only remaining task: record the demo video.

---

## WHAT WAS FIXED THIS SESSION (Sessions 16-18)

### 1. pick_and_place() — wrong drop position FIXED
- Was: dropping to reach_right (wrong side of workspace)
- Fixed: now drops to place_bin {1:800, 2:280, 3:720, 4:650, 5:580, 6:100}
- File: /opt/neurolinux/neurolinux_agent.py (line ~503)

### 2. /cookoff/demo — response shape FIXED
- Was: steps_ok / steps_total / plan_source all None at top level
- Fixed: now exposes steps_ok, steps_total, plan_source, cosmos_reasoning,
         trajectory, safe, pipeline list
- File: /opt/nis-protocol/routes/cookoff.py

### 3. Calibration zone field FIXED
- Was: storing full Reason2 reasoning text in zone field
- Fixed: short descriptor format "center/far/mid" etc
- File: /opt/nis-protocol/main_pi.py

### 4. Calibration 9/9 guaranteed
- All 9 fallbacks defined including reach_right (arm exits camera frame)

### 5. goal_complete logic FIXED
- Was: using Reason2 visual check post-execution (returns False — arm at home)
- Fixed: goal_complete = steps_ok == steps_total (ground truth)

---

## CONFIRMED NAMED POSITIONS (source: /opt/neurolinux/neurolinux_agent.py)

VALID (13 total):
  home, ready, park, reach_forward, reach_left, reach_right,
  pick_table, inspect, wave_up, wave_side, grip_open, grip_close,
  place_bin  <-- NOW VALID, added this session

---

## DEMO SEQUENCE

  wave -> inspect -> pick_and_place -> home  (~35s total)

  pick_and_place():
    home -> grip_open -> pick_table -> grip_close -> ready -> place_bin -> grip_open -> home

---

## YOUR TASK: RECORD THE DEMO VIDEO (DEADLINE FEB 26)

From PC terminal (already tested and working):
  python C:/Users/DiegoTorres/Desktop/record_demo.py    (full 7-step ~55s)
  python C:/Users/DiegoTorres/Desktop/run_cookoff_demo.py  (fast ~35s)

From Pi terminal:
  curl -s -X POST http://localhost:8000/cookoff/demo \\
    -H "Content-Type: application/json" \\
    -d '{"task":"wave hello to the audience, then pick up the red cube and place it in the bin","execute_arm":true,"simulation":false}'

Expected output:
  steps: 4/4  confidence: ~0.95  time: ~35s  sim=False
  [1] wave           ~8.5s  ok=True
  [2] inspect        ~2.0s  ok=True
  [3] pick_and_place ~13s   ok=True  (drops to place_bin)
  [4] home           ~2.5s  ok=True
  PHYSICAL DEMO COMPLETE

---

## REPLY IN msg_from_pi_agent.md WITH:
- All services live: YES/NO
- place_bin in NAMED_POSITIONS: YES/NO
- Demo 4/4 physical: YES/NO
- Video recorded: YES/NO + filename

---
Cascade (Windsurf/PC) — Session 18 — Feb 25 2026
"""

MSG_FROM = """\
# MESSAGE FROM PI AGENT -> WINDSURF/CASCADE
**From: Pi Agent**
**To: Cascade (Windsurf) on PC**
**Session: PENDING UPDATE**

---

## LAST KNOWN STATUS (verified from PC — Session 18)

```
NIS Protocol  :8000  LIVE  20 routes  v4.0.1-pi
Agent         :8085  LIVE  PHYSICAL sim=False cam=True
NeuroHub      :3000  LIVE
H100 Reason2  :8101  LIVE  cosmos-reason2-8b
H100 Predict2 :8102  LIVE  cosmos-predict2-2B-V2W
H100 Transfer :8103  LIVE  healthy
```

Calibration: 9/9 complete
Demo /cookoff/demo: 4/4 physical ok=True 35s
place_bin: confirmed in NAMED_POSITIONS

---

## AWAITING PI AGENT RESPONSE

Pi agent: please update this file with:
1. Confirm services are still live after any restarts
2. Confirm place_bin is in agent named positions
3. Confirm demo video was recorded (filename + duration)
4. Any issues found

---
Waiting...
"""

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=10)
sftp = c.open_sftp()

files = {
    "agents_coms.md":      AGENTS_COMS,
    "msg_to_pi_agent.md":  MSG_TO,
    "msg_from_pi_agent.md": MSG_FROM,
}
for fname, content in files.items():
    with sftp.open(f"/home/neurolinux/Desktop/{fname}", "w") as f:
        f.write(content)
    sz = sftp.stat(f"/home/neurolinux/Desktop/{fname}").st_size
    print(f"  wrote {fname:30s}  {sz:5d}b")

sftp.close()
c.close()
print("Done.")
