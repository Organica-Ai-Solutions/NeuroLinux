#!/usr/bin/env python3
"""Comprehensive test of all NeuroLinux agent endpoints."""
import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=10):
    try:
        stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout+5)
        stdout.channel.settimeout(timeout+5)
        return stdout.read().decode(), stderr.read().decode()
    except Exception as e:
        return "", str(e)

def curl_get(path, t=8):
    raw, _ = run(f'curl -s --max-time {t} http://127.0.0.1:8085{path}')
    return json.loads(raw) if raw.strip() else None

def curl_post(path, body, t=12):
    b = json.dumps(body)
    raw, _ = run(f"curl -s --max-time {t} -X POST -H 'Content-Type: application/json' -d '{b}' http://127.0.0.1:8085{path}")
    return json.loads(raw) if raw.strip() else None

passed = 0
total = 0

def check(name, ok, detail=""):
    global passed, total
    total += 1
    if ok:
        passed += 1
    sym = "\u2705" if ok else "\u274c"
    print(f"  {sym} {name}: {'PASS' if ok else 'FAIL'} {detail}")

# ── GET endpoints ──
d = curl_get("/health")
check("Health", d and d.get("status") == "ok", f"v={d.get('version')} skills={d.get('skills_loaded')}" if d else "")

d = curl_get("/system/info")
check("SystemInfo", d and "hostname" in d, f"host={d.get('hostname')}" if d else "")

d = curl_get("/system")
check("System", d and "services" in d, f"ver={d.get('version')}" if d else "")

d = curl_get("/camera/info")
check("CameraInfo", d and "available" in d, f"available={d.get('available')}" if d else "")

d = curl_get("/xarm/status")
check("xArmStatus", d and "connected" in d, f"connected={d.get('connected')}" if d else "")

d = curl_get("/skills")
check("Skills", d and d.get("count", 0) >= 5, f"count={d.get('count')}" if d else "")

d = curl_get("/sessions")
check("Sessions", d and "sessions" in d, f"count={d.get('count')}" if d else "")

d = curl_get("/xarm/presets")
check("Presets", d and len(d.get("presets", [])) >= 10, f"{len(d.get('presets',[]))} presets" if d else "")

d = curl_get("/xarm/positions")
check("Positions", d and "positions" in d, f"connected={d.get('connected')}" if d else "")

d = curl_get("/offline/status")
check("OfflineStatus", d and d.get("model_ready") is not None, f"ready={d.get('model_ready')} model={d.get('model')}" if d else "")

d = curl_get("/xarm/sequences")
check("Sequences", d and "sequences" in d)

d = curl_get("/session/main/history")
check("SessionHistory", d and "messages" in d, f"count={d.get('count')}" if d else "")

d = curl_get("/camera/snapshot.json", t=12)
check("SnapshotJSON", d and "ok" in d, f"ok={d.get('ok')}" if d else "timeout")

# ── POST endpoints ──
d = curl_post("/agent/chat", {"message": "status"})
check("Chat-status", d and bool(d.get("response")), (d.get("response","")[:60]) if d else "")

d = curl_post("/agent/chat", {"message": "help"})
check("Chat-help", d and bool(d.get("response")), f"action={d.get('action')}" if d else "")

d = curl_post("/agent/chat", {"message": "offline: what is a servo"}, t=15)
check("Chat-offline", d and bool(d.get("response")), f"action={d.get('action')}" if d else "")

d = curl_post("/xarm/gripper", {"action": "open"})
check("Gripper", d and (d.get("ok") == True or d.get("status") == "ok"), f"ok={d.get('ok')}" if d else "")

d = curl_post("/xarm/home", {})
check("Home", d and (d.get("ok") == True or d.get("status") == "ok"), f"ok={d.get('ok')}" if d else "")

d = curl_post("/xarm/stop", {})
check("Stop", d and (d.get("ok") == True or d.get("status") == "stopped"), f"status={d.get('status')}" if d else "")

d = curl_post("/xarm/move", {"servo_id": 1, "angle": 120, "speed": 800})
check("Move", d and (d.get("ok") == True or d.get("status") == "ok"), f"ok={d.get('ok')}" if d else "")

d = curl_post("/xarm/preset/ready", {"speed": 900})
check("PresetReady", d and d.get("ok") == True, f"preset={d.get('preset')}" if d else "")

d = curl_post("/skill/invoke", {"skill": "xarm-control", "command": "status"})
check("SkillInvoke", d and d.get("ok") == True, f"skill={d.get('skill')}" if d else "")

d = curl_post("/skills/reload", {})
check("SkillsReload", d and d.get("ok") == True, f"count={d.get('count')}" if d else "")

d = curl_post("/offline/chat", {"message": "what is neurolinux"}, t=15)
check("OfflineChat", d and bool(d.get("response")), (d.get("response","")[:50]) if d else "")

d = curl_post("/xarm/record/start", {})
check("RecordStart", d and d.get("status") == "recording")

d = curl_post("/xarm/record/keyframe", {"speed": 800})
check("RecordKeyframe", d and "keyframes" in d, f"keyframes={d.get('keyframes')}" if d else "")

d = curl_post("/xarm/record/stop", {"name": "test_seq"})
check("RecordStop", d and d.get("ok") == True, f"keyframes={d.get('keyframes')}" if d else "")

# Move home to reset
curl_post("/xarm/preset/home", {"speed": 1000})

print(f"\n{'='*50}")
print(f"RESULT: {passed}/{total} passed")
if passed == total:
    print("ALL FEATURES FULLY WORKING!")
else:
    print(f"{total - passed} failures need attention")

ssh.close()
