"""
ARM DANCE — NIS Protocol Choreographer
Plays a song and syncs the xArm moves to the beat.

The arm dances to "Get Lucky" by Daft Punk (100 BPM, 0.6s per beat).
PC plays the audio; Pi arm fires moves in beat-sync via HTTP.

Usage:
    python arm_dance.py              # arm dances, no audio (silent mode)
    python arm_dance.py --audio      # arm + audio (requires 'pygame' pip install)
    python arm_dance.py --sim        # simulation only (no physical arm)
"""

import time
import sys
import threading
import json
import queue
try:
    import urllib3
    _pool = urllib3.HTTPConnectionPool("192.168.1.163", port=8085,
                                       maxsize=1, retries=urllib3.Retry(3, backoff_factor=0.1))
except ImportError:
    _pool = None
import urllib.request
import urllib.error

# ── Config ────────────────────────────────────────────────────────────────────
AGENT  = "http://192.168.1.163:8085"
BPM    = 100
BEAT   = 60.0 / BPM        # 0.6s per beat
AUDIO  = "--audio" in sys.argv
SIM    = "--sim"   in sys.argv

SEP = "=" * 60

# ── Move library (each fires one HTTP call to agent) ─────────────────────────
MOVES = {
    "wave_up":       "/arm/named/wave_up",
    "wave_side":     "/arm/named/wave_side",
    "reach_left":    "/arm/named/reach_left",
    "reach_right":   "/arm/named/reach_right",
    "reach_forward": "/arm/named/reach_forward",
    "pick_table":    "/arm/named/pick_table",
    "inspect":       "/arm/named/inspect",
    "place_bin":     "/arm/named/place_bin",
    "home":          "/arm/home",
    "grip_open":     "/arm/gripper/open",
    "grip_close":    "/arm/gripper/close",
    "wave":          "/arm/wave",
}

# ── Choreography — (beat_offset, move, hold_beats) ───────────────────────────
# Beat offsets are relative to song start.
# "Get Lucky" feel: 4-beat intro, then groove
#
#   bars:   [1        ] [2        ] [3        ] [4        ]
#   beats:  1  2  3  4  5  6  7  8  9 10 11 12 13 14 15 16
#
CHOREO = [
    # ── Intro: arm wakes up ─────────────────────────────────────────────
    (0,   "home",          1),
    (2,   "grip_open",     1),
    (3,   "grip_close",    1),

    # ── Bar 1: wave hello ────────────────────────────────────────────────
    (4,   "wave_up",       1),
    (5,   "wave_side",     1),
    (6,   "wave_up",       1),
    (7,   "wave_side",     1),

    # ── Bar 2: reach groove ──────────────────────────────────────────────
    (8,   "reach_right",   2),
    (10,  "reach_left",    2),

    # ── Bar 3: pick and groove ───────────────────────────────────────────
    (12,  "pick_table",    1),
    (13,  "inspect",       1),
    (14,  "reach_forward", 1),
    (15,  "home",          1),

    # ── Bar 4: gripper clap (0.7s minimum spacing for reliable execution) ──
    (16,  "grip_open",     0.7),
    (16.7,"grip_close",    0.7),
    (17.4,"grip_open",     0.7),
    (18.1,"grip_close",    0.7),

    # ── Bar 5-6: big wave sequence ───────────────────────────────────────
    (18,  "wave_up",       1),
    (19,  "reach_right",   1),
    (20,  "wave_side",     1),
    (21,  "reach_left",    1),
    (22,  "wave_up",       1),
    (23,  "reach_right",   1),

    # ── Bar 7: drop it low ──────────────────────────────────────────────
    (24,  "pick_table",    1),
    (25,  "place_bin",     1),
    (26,  "grip_open",     1),
    (27,  "grip_close",    1),

    # ── Bar 8: big finish ───────────────────────────────────────────────
    (28,  "reach_forward", 1),
    (29,  "wave_up",       1),
    (30,  "wave_side",     1),
    (31,  "home",          2),

    # ── Outro: bow ──────────────────────────────────────────────────────
    (33,  "inspect",       1),
    (34,  "grip_open",     1),
    (35,  "home",          1),
]

TOTAL_BEATS = 36

# ── Move queue — single worker thread serializes all arm calls ───────────────
_move_q: queue.Queue = queue.Queue()

def _arm_worker():
    """Single background thread drains move queue via persistent connection pool."""
    while True:
        item = _move_q.get()
        if item is None:
            break
        name, endpoint = item
        ok = False
        for attempt in range(3):
            try:
                if _pool:
                    r = _pool.request("POST", endpoint,
                                      body=b"{}",
                                      headers={"Content-Type": "application/json"},
                                      timeout=5.0)
                    d = json.loads(r.data)
                    ok = r.status == 200 and d.get("ok", True)
                else:
                    req = urllib.request.Request(
                        f"{AGENT}{endpoint}", data=b"{}",
                        headers={"Content-Type": "application/json"})
                    resp = urllib.request.urlopen(req, timeout=5)
                    d = json.loads(resp.read())
                    ok = d.get("ok", True)
                print(f"  [PHYS] {name:16} ok={ok}")
                break
            except Exception as e:
                if attempt < 2:
                    time.sleep(0.08)
                else:
                    print(f"  [ERR]  {name:16} {str(e)[:60]}")
        _move_q.task_done()

# ── HTTP helper ──────────────────────────────────────────────────────────────
def fire_move(name: str, endpoint: str):
    if SIM:
        print(f"  [SIM] {name}")
        return
    _move_q.put((name, endpoint))

# ── Audio thread (optional) ───────────────────────────────────────────────────
def play_audio():
    """
    Generates a simple metronome beat using pygame if available.
    Or download an mp3 and play it — replace AUDIO_FILE path.
    """
    AUDIO_FILE = r"C:\Users\DiegoTorres\Desktop\dance_song.mp3"
    import os
    if not os.path.exists(AUDIO_FILE):
        print(f"\n  ⚠️  Audio file not found: {AUDIO_FILE}")
        print("      Download any mp3 to that path, or run without --audio\n")
        return
    try:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(AUDIO_FILE)
        pygame.mixer.music.play()
        print("  🎵 Music started!")
    except ImportError:
        import subprocess, platform
        if platform.system() == "Windows":
            subprocess.Popen(["start", AUDIO_FILE], shell=True)
        elif platform.system() == "Darwin":
            subprocess.Popen(["afplay", AUDIO_FILE])
        else:
            subprocess.Popen(["mpg123", "-q", AUDIO_FILE])
        print("  🎵 Music started (system player)!")
    except Exception as e:
        print(f"  ⚠️  Audio error: {e}")

# ── Preflight ────────────────────────────────────────────────────────────────
def preflight():
    try:
        r = urllib.request.urlopen(f"{AGENT}/health", timeout=5)
        d = json.loads(r.read())
        sim_mode = d.get("xarm_simulation", True)
        print(f"  Agent :8085  ok={d.get('status')=='ok'}  sim={sim_mode}  cam={d.get('camera')}")
        if sim_mode and not SIM:
            print("  ⚠️  xArm is in SIMULATION mode — add --sim flag or reconnect USB HID")
        return True
    except Exception as e:
        print(f"  ❌ Agent unreachable: {e}")
        return False

# ── Main dance loop ───────────────────────────────────────────────────────────
def dance():
    print(SEP)
    print("🎵  NIS PROTOCOL — ARM DANCE  🤖")
    print(f"    BPM={BPM}  beat={BEAT:.3f}s  total={TOTAL_BEATS} beats  ({TOTAL_BEATS*BEAT:.1f}s)")
    print(f"    mode={'SIMULATION' if SIM else 'PHYSICAL'}")
    print(SEP)

    print("\n[1] Preflight...")
    if not SIM:
        ok = preflight()
        if not ok:
            print("    Arm unreachable. Add --sim to run in simulation.\n")
            return
    else:
        print("  [SIM mode — no arm connection needed]")

    if AUDIO:
        print("\n[2] Starting music...")
        t = threading.Thread(target=play_audio, daemon=True)
        t.start()
        time.sleep(0.3)  # let audio spin up

    print(f"\n[3] Starting dance in 3...")
    time.sleep(1); print("    2...")
    time.sleep(1); print("    1...")
    time.sleep(1); print("    GO! 🎶\n")

    # Start single serialized arm worker (prevents connection resets)
    worker = threading.Thread(target=_arm_worker, daemon=True)
    worker.start()

    t_start = time.time()

    # Schedule all moves
    for beat_offset, move_name, _hold in CHOREO:
        t_fire = t_start + beat_offset * BEAT
        now = time.time()
        wait = t_fire - now
        if wait > 0:
            time.sleep(wait)
        elapsed = time.time() - t_start
        bar   = int(elapsed / (BEAT * 4)) + 1
        beat  = int((elapsed % (BEAT * 4)) / BEAT) + 1
        print(f"  bar={bar} beat={beat} t={elapsed:.2f}s  → {move_name}")
        endpoint = MOVES.get(move_name)
        if endpoint:
            # Fire async so we don't block the beat clock
            threading.Thread(
                target=fire_move, args=(move_name, endpoint), daemon=True
            ).start()

    # Wait for last move to land then drain queue
    total_time = TOTAL_BEATS * BEAT
    remaining = (t_start + total_time) - time.time()
    if remaining > 0:
        time.sleep(remaining)
    _move_q.join()       # wait for all queued moves to execute
    _move_q.put(None)    # stop worker thread
    worker.join(timeout=3)

    elapsed = time.time() - t_start
    print(f"\n{SEP}")
    print(f"🎉  Dance complete! ({elapsed:.1f}s)")
    print(f"    Moves fired: {len(CHOREO)}")
    print(SEP)

if __name__ == "__main__":
    dance()
