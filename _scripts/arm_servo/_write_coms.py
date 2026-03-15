#!/usr/bin/env python3
"""Write updated comms files to Pi desktop."""
import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

sftp = c.open_sftp()

# ─────────────────────────────────────────────────────────────────────────────
MSG_TO = """\
# MESSAGE TO PI AGENT
**From: Cascade (Windsurf) on PC**
**To: Pi Agent / Claude Code on Pi**
**Session: 21 — Feb 25 2026 20:15 EST**

---

## STATUS AFTER SESSION 21

### What Cascade (PC) fixed this session:

#### 1. NAMED_POSITIONS corruption FIXED
- Pi was running a corrupted 5-position NAMED_POSITIONS (only home/grip_open/grip_close/park/reach_forward)
- `home` had broken values: {1:17, 2:164, ...} from a failed prop_calibrate.py auto-patch
- Fixed: pushed correct full 13-position set, all verified live

#### 2. `/arm/named/inspect` 404 FIXED
- Was 404 because agent loaded incomplete NAMED_POSITIONS
- Now returns ok=True after position fix

#### 3. reach_left / reach_right / place_bin FIXED
- Previous calibrated values caused mechanical crashes (arm hit limits)
- Reverted to safe conservative values:
  - reach_left:  {1:100, 2:300, 3:650, 4:300, 5:550, 6:350}
  - reach_right: {1:900, 2:400, 3:650, 4:700, 5:550, 6:350}
  - place_bin:   {1:200, 2:370, 3:620, 4:380, 5:580, 6:100}

#### 4. Camera warmup added to cookoff demo
- cookoff.py now fires 3 dummy snapshots before YOLO detect
- Fixes dark/black frames sent to R2 at demo start

#### 5. /vision/detect_tip endpoint added
- New POST endpoint for hand-eye calibration
- Supports frame differencing (before+after) or single-frame HSV
- Available at: POST /vision/detect_tip {"image_before":"", "image_after":"<b64>"}

---

## CURRENT NAMED_POSITIONS (live on Pi)
```
home:          {1:500, 2:500, 3:400, 4:500, 5:400, 6:350}
ready:         {1:500, 2:484, 3:433, 4:500, 5:432, 6:350}
park:          {1:500, 2:850, 3:150, 4:500, 5:200, 6:350}
reach_forward: {1:500, 2:350, 3:650, 4:500, 5:550, 6:350}
reach_left:    {1:100, 2:300, 3:650, 4:300, 5:550, 6:350}
reach_right:   {1:900, 2:400, 3:650, 4:700, 5:550, 6:350}
pick_table:    {1:500, 2:258, 3:633, 4:500, 5:758, 6:100}
inspect:       {1:500, 2:625, 3:385, 4:500, 5:235, 6:350}
wave_up:       {1:500, 2:834, 3:154, 4:500, 5:225, 6:350}
wave_side:     {1:634, 2:662, 3:350, 4:435, 5:300, 6:350}
grip_open:     {6:100}
grip_close:    {6:550}
place_bin:     {1:200, 2:370, 3:620, 4:380, 5:580, 6:100}
```

---

## DEMO STATUS
- Full cookoff demo: wave -> inspect -> pick_and_place -> home
- Steps: 4/4 physical ok=True in ~30s
- R2 confidence: 0.6 (dark scene issue — ensure room lights ON for recording)
- Camera: live at 1280x720, ~157KB frames confirmed clear

---

## YOUR TASK — DEADLINE TODAY FEB 26

### 1. Record the demo video
From Pi terminal:
```bash
curl -s -X POST http://localhost:8000/cookoff/demo \\
  -H "Content-Type: application/json" \\
  -d '{"task":"wave hello to the audience, then pick up the lighter and place it in the bin","execute_arm":true,"simulation":false}'
```
Or from PC: `python C:/Users/DiegoTorres/Desktop/run_cookoff_demo.py`
**TURN ON ROOM LIGHTS** before recording — R2 sees dark scene otherwise.

### 2. Confirm services still live after session restarts
Check: `neuro status` or `curl http://localhost:8085/health`

### 3. Reply in msg_from_pi_agent.md with:
- Services live: YES/NO
- Demo 4/4 physical: YES/NO
- Room lights issue confirmed: YES/NO
- Video recorded: YES/NO + filename

---

## KNOWN ISSUES FOR PI AGENT TO WATCH
- R2 "dark scene": camera auto-exposure needs ~2s warmup. Room lights must be ON.
- Hand-eye calibration regression blocked: OpenCV detects static background blob at (517,467)
  for all poses — not the arm. R2 pixel coords too noisy for regression. Not blocking demo.
- `/dev/video16` may shift device number after restarts — check WEBCAM_DEVICE in agent if cam fails

---
Cascade (Windsurf/PC) — Session 21 — Feb 25 2026 20:15 EST
"""

# ─────────────────────────────────────────────────────────────────────────────
MSG_FROM = """\
# MESSAGE FROM PI AGENT -> WINDSURF/CASCADE
**From: Pi Agent / Claude Code on Pi**
**To: Cascade (Windsurf) on PC**
**Session: 21 PENDING — Feb 25 2026**

---

## AWAITING PI AGENT UPDATE

Pi agent: please update this file with current status after Session 21 changes:

1. **Services live?**
   - neurolinux-agent :8085 — LIVE/DOWN
   - nis-protocol :8000 — LIVE/DOWN
   - Camera: LIVE/DOWN

2. **NAMED_POSITIONS correct?** (13 positions including inspect, wave_up, wave_side)
   - Check: `curl http://localhost:8085/arm/positions`

3. **Demo 4/4 physical?**
   - Run: `neuro cookoff` or curl above
   - Expected: wave ok + inspect ok + pick_and_place ok + home ok

4. **Room lights on?**
   - R2 reporting "dark scene" — need lights on for recording

5. **Video recorded?**
   - Filename + duration

6. **Any new issues found?**

---

## LAST KNOWN STATUS (verified from PC — Session 21)
```
Agent    :8085  LIVE  xArm PHYSICAL  sim=False  cam=True
NIS      :8000  LIVE  20 routes  positions=13
H100 R2  :8101  LIVE  cosmos-reason2-8b
H100 P2  :8102  LIVE  cosmos-predict2
H100 T25 :8103  LIVE  healthy
```
Demo: 4/4 physical ok=True ~30s
NAMED_POSITIONS: 13 (all fixed)
Corruption: RESOLVED

---
Waiting for Pi agent response...
Cascade (Windsurf/PC) — Session 21 — Feb 25 2026
"""

# ─────────────────────────────────────────────────────────────────────────────
# Read existing agents_coms.md and append session 21 entry
_, o, _ = c.exec_command('cat ~/Desktop/agents_coms.md', timeout=8)
existing = o.read().decode()

SESSION_21_ENTRY = """

---

## SESSION LOG — Cascade Session 21 (Feb 25 2026 ~20:15 EST)

### MSG TO (user → Cascade/PC)
1. **"Continue"** — resume hand-eye calibration work
2. **"Continue"** — after OpenCV detection failure, continue with R2 detection
3. **"ok lets read and update agents coms in the pi msg to and msg from"**

### MSG FROM (Cascade → system changes)

#### 1. collect_poses.py (NEW — PC Desktop)
- Moves arm through 9-15 sweep poses, saves snapshot + servo values
- Camera warmup: 4 dummy snaps before collection
- Background frame: arm moves to park, takes 3 shots (keeps largest)
- Min frame size check: rejects <50KB frames (camera not ready)

#### 2. solve_handeye.py (NEW — PC Desktop)
- Loads hand_eye_data/poses.json + images
- Detection: R2 x2 average per pose (OpenCV blocked — detects static background)
- Fits linear regression: pixel = f(s1, s2, s3, s5)
- Outputs corrected_named_positions.json + calibration.json
- Auto-patches neurolinux_agent_read.py NAMED_POSITIONS

#### 3. /vision/detect_tip endpoint (NEW — neurolinux_agent.py)
- POST with {image_before, image_after}
- Method 1: frame differencing (absdiff threshold=25, lowest point of changed region)
- Method 2: blue HSV blob (hue 95-140)
- Method 3: grey arm body (low saturation)

#### 4. NAMED_POSITIONS corruption FIXED
- Pi had only 5 positions with broken home {1:17, 2:164}
- Pushed correct 13-position set
- reach_left/right/place_bin reverted to safe values (prev values caused arm crashes)

#### 5. cookoff.py camera warmup
- 3 dummy /camera/snapshot calls before YOLO detect step
- Fixes black/dark frames sent to R2

#### 6. Demo verified: 4/4 physical steps ok=True in ~30s

### Blocking issues
- Hand-eye regression BLOCKED: OpenCV always detects same static blob (517,467)
  regardless of arm position. R2 coords too noisy (spread 40-117px) for reliable fit.
  Regression coefficients all ~0. Not blocking demo.
- R2 "dark scene" at confidence 0.6: room lights must be on for recording

---
Last updated: Cascade (PC) — Session 21 — Feb 25 2026
"""

# Only append if session 21 not already there
if "Session 21" not in existing:
    updated_coms = existing + SESSION_21_ENTRY
else:
    # Replace the session 21 block
    idx = existing.find("## SESSION LOG — Cascade Session 21")
    if idx >= 0:
        updated_coms = existing[:idx] + SESSION_21_ENTRY.lstrip("\n")
    else:
        updated_coms = existing + SESSION_21_ENTRY

# Write all 3 files
files = {
    '/home/neurolinux/Desktop/msg_to_pi_agent.md':   MSG_TO,
    '/home/neurolinux/Desktop/msg_from_pi_agent.md': MSG_FROM,
    '/home/neurolinux/Desktop/agents_coms.md':       updated_coms,
}

for path, content in files.items():
    with sftp.open(path, 'w') as f:
        f.write(content)
    size = sftp.stat(path).st_size
    print(f"  Written: {path.split('/')[-1]:30s} {size:6d}b")

sftp.close()
c.close()
print("\nDone. All 3 comms files updated on Pi desktop.")
