"""Fix agent script syntax error and restart neurolinux-core to clear backlog"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

# ── Fixed agent script (no f-strings with backslashes) ────────────────────
AGENT_SCRIPT = r'''#!/usr/bin/env python3
"""NeuroLinux Agent API - OpenClaw-style, port 8085"""
import os, sys, subprocess, base64, time as _time
sys.path.insert(0, "/opt/neurolinux/drivers")

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import httpx

NIS_URL = os.environ.get("NIS_PROTOCOL_URL", "http://192.168.1.160:8000")

app = FastAPI(title="NeuroLinux Agent", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def sh(cmd):
    try:
        return subprocess.getoutput(cmd)
    except Exception:
        return ""


def get_xarm_port():
    devs = ["/dev/" + x for x in os.listdir("/dev")
            if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    return devs[0] if devs else None


def xarm_do(servo_id, angle, speed=500):
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - plug in USB"
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if str(servo_id) == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return True, port
    except Exception as e:
        return False, str(e)


def camera_snap():
    try:
        import cv2 as _cv2
        cap = _cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        if ret:
            _, buf = _cv2.imencode('.jpg', frame, [_cv2.IMWRITE_JPEG_QUALITY, 80])
            return base64.b64encode(buf.tobytes()).decode()
    except Exception:
        pass
    return None


def sysinfo():
    usb = ["/dev/" + x for x in os.listdir("/dev")
           if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
    svcs = {}
    for s in ["neurolinux-core", "neurolinux-camera", "neurohub-ui",
              "redis-server", "neurolinux-agent"]:
        svcs[s] = sh("systemctl is-active " + s)
    mem = sh("free | awk '/^Mem:/{print $3,$2}'").split()
    mem_pct = round(int(mem[0]) / int(mem[1]) * 100) if len(mem) == 2 else 0
    cpu_raw = sh("top -bn1 | grep Cpu").split()
    cpu_pct = float(cpu_raw[1].replace(",", "").replace("%", "")) if len(cpu_raw) > 1 else 0.0
    temp = sh("vcgencmd measure_temp 2>/dev/null").replace("temp=", "") or \
           sh("cat /sys/class/thermal/thermal_zone0/temp")
    try:
        if temp and temp.isdigit():
            temp = str(round(int(temp) / 1000, 1)) + "C"
    except Exception:
        pass
    return {
        "hostname": sh("hostname"),
        "version": "0.7.0",
        "uptime": sh("uptime -p"),
        "ip": sh("hostname -I").split()[0] if sh("hostname -I").strip() else "unknown",
        "cpu_pct": cpu_pct,
        "mem_pct": mem_pct,
        "mem_str": sh("free -h | awk '/^Mem:/{print $3\"/\"$2}'"),
        "disk": sh("df -h / | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}' "),
        "temp": temp,
        "xarm": {"detected": len(usb) > 0, "port": usb[0] if usb else None},
        "camera": {"detected": len(cams) > 0, "count": len(cams)},
        "services": svcs,
    }


@app.get("/health")
def health():
    usb = ["/dev/" + x for x in os.listdir("/dev")
           if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = [x for x in os.listdir("/dev") if x.startswith("video")]
    return {
        "status": "ok",
        "version": "1.0.0",
        "service": "neurolinux-agent",
        "nis_url": NIS_URL,
        "xarm": usb[0] if usb else None,
        "camera": len(cams) > 0,
    }


@app.get("/system")
def system_status():
    return sysinfo()


@app.post("/agent/chat")
async def agent_chat(request: Request):
    body = await request.json()
    msg = body.get("message", "").strip()
    ml = msg.lower()

    # ── System status ──
    if any(x in ml for x in ["status", "health", "how are you", "info"]):
        d = sysinfo()
        active = sum(1 for v in d["services"].values() if v == "active")
        return {
            "response": (
                "NeuroLinux " + d["version"] + " on " + d["hostname"] +
                ". CPU: " + str(round(d["cpu_pct"])) + "%" +
                ", Mem: " + d["mem_str"] +
                ", Temp: " + str(d["temp"]) +
                ". Services: " + str(active) + "/" + str(len(d["services"])) + " active."
            ),
            "action": "status",
            "data": d,
        }

    # ── Camera / Cosmos ──
    if any(x in ml for x in ["snapshot", "photo", "picture", "see", "look", "vision"]):
        b64 = camera_snap()
        if not b64:
            return {"response": "Camera not available.", "action": "snapshot", "ok": False}
        # Try Cosmos vision analysis
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post(NIS_URL + "/cookoff/robot-plan", json={
                    "image_base64": b64,
                    "query": msg or "Describe the scene and suggest robot action.",
                    "robot_state": {"device": "neurolinux-pi"},
                })
                if r.status_code == 200:
                    d = r.json()
                    return {
                        "response": "Captured + Cosmos: " + str(d.get("cosmos_reasoning", ""))[:300],
                        "action": "camera_cosmos",
                        "image_base64": b64,
                        "recommendations": d.get("action_recommendations", []),
                        "confidence": d.get("combined_confidence", 0),
                    }
        except Exception:
            pass
        return {"response": "Snapshot captured.", "action": "snapshot", "image_base64": b64, "ok": True}

    # ── xArm home ──
    if any(x in ml for x in ["home", "reset", "arm home", "xarm home"]):
        ok, res = xarm_do("all", 0, 500)
        return {"response": "xArm moved to home." if ok else "xArm error: " + res, "action": "xarm_home", "ok": ok}

    # ── Wave ──
    if any(x in ml for x in ["wave", "hello arm", "say hi"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found.", "action": "xarm_wave", "ok": False}
        try:
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            for a in [0, 90, 30, 90, 30, 90, 0]:
                arm.move_servo(2, a, 800)
                _time.sleep(0.4)
            arm.disconnect()
            return {"response": "xArm waved! First robot gesture!", "action": "xarm_wave", "ok": True}
        except Exception as e:
            return {"response": "Wave error: " + str(e), "action": "xarm_wave", "ok": False}

    # ── Gripper ──
    if any(x in ml for x in ["open gripper", "open claw", "release"]):
        ok, res = xarm_do(6, 90, 500)
        return {"response": "Gripper opened." if ok else "Error: " + res, "action": "gripper_open", "ok": ok}

    if any(x in ml for x in ["close gripper", "close claw", "grab", "grasp"]):
        ok, res = xarm_do(6, 0, 500)
        return {"response": "Gripper closed." if ok else "Error: " + res, "action": "gripper_close", "ok": ok}

    # ── Lift/Lower ──
    if any(x in ml for x in ["lift", "raise", "arm up"]):
        ok, res = xarm_do(3, 90, 600)
        return {"response": "Arm raised." if ok else "Error: " + res, "action": "xarm_lift", "ok": ok}

    if any(x in ml for x in ["lower", "arm down"]):
        ok, res = xarm_do(3, 0, 600)
        return {"response": "Arm lowered." if ok else "Error: " + res, "action": "xarm_lower", "ok": ok}

    # ── Devices ──
    if any(x in ml for x in ["devices", "hardware", "list"]):
        usb = ["/dev/" + x for x in os.listdir("/dev")
               if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        cams = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
        devs = (["xArm: " + usb[0]] if usb else []) + (["Camera: " + cams[0]] if cams else [])
        return {
            "response": "Hardware: " + (", ".join(devs) if devs else "None detected"),
            "action": "list_devices",
            "xarm": usb,
            "cameras": cams[:3],
        }

    # ── NIS Protocol AI passthrough ──
    for endpoint in ["/v4/agents/chat", "/api/chat"]:
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.post(NIS_URL + endpoint, json={
                    "message": msg,
                    "context": {"device": "neurolinux-pi"},
                })
                if r.status_code == 200:
                    d = r.json()
                    resp = d.get("response") or d.get("message") or str(d)[:300]
                    return {"response": str(resp), "action": "nis_agent", "data": d}
        except Exception:
            continue

    # ── Help fallback ──
    return {
        "response": (
            "Commands: 'status', 'snapshot', 'wave', 'xarm home', "
            "'open gripper', 'close gripper', 'lift', 'lower', 'devices'. "
            "Or ask anything and I'll route to NIS Protocol AI."
        ),
        "action": "help",
        "commands": ["status", "snapshot", "wave", "xarm home",
                     "open gripper", "close gripper", "lift", "lower", "devices"],
    }


@app.post("/xarm/move")
async def xarm_move(request: Request):
    body = await request.json()
    ok, res = xarm_do(body.get("servo_id", "all"),
                      float(body.get("angle", 0)),
                      int(body.get("speed", 500)))
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    return {"status": "ok", "servo_id": body.get("servo_id"), "angle": body.get("angle"), "port": res}


@app.post("/xarm/gripper")
async def xarm_gripper(request: Request):
    body = await request.json()
    action = body.get("action", "open")
    angle = 90 if action == "open" else 0
    ok, res = xarm_do(6, angle, 500)
    if not ok:
        raise HTTPException(status_code=500, detail=res)
    return {"status": "ok", "action": action, "angle": angle}


@app.post("/xarm/sequence")
async def xarm_sequence(request: Request):
    body = await request.json()
    port = get_xarm_port()
    if not port:
        raise HTTPException(status_code=404, detail="xArm not found")
    steps = body.get("steps", [])
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        for step in steps:
            arm.move_servo(step.get("servo", 1), step.get("angle", 0), step.get("speed", 500))
            _time.sleep(step.get("delay", 0.3))
        arm.disconnect()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "ok", "steps_executed": len(steps)}


@app.post("/camera/cosmos")
async def camera_cosmos(request: Request):
    body = {}
    if int(request.headers.get("content-length", "0")) > 0:
        body = await request.json()
    query = body.get("query", "What do you see? What should the robot arm do?")
    b64 = camera_snap()
    if not b64:
        raise HTTPException(status_code=503, detail="Camera not available")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(NIS_URL + "/cookoff/robot-plan", json={
            "image_base64": b64,
            "query": query,
            "robot_state": {"device": "neurolinux-pi"},
        })
        d = r.json()
    return {
        "status": "ok",
        "cosmos_reasoning": d.get("cosmos_reasoning", ""),
        "action_recommendations": d.get("action_recommendations", []),
        "confidence": d.get("combined_confidence", 0),
        "image_captured": True,
    }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8085, log_level="info")
'''

print("Writing fixed agent script...")
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(AGENT_SCRIPT)

sftp.close()
print("Done. Restarting services...")

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    try:
        out = b""
        while True:
            if ch.exit_status_ready():
                break
            if ch.recv_ready():
                out += ch.recv(4096)
        out += ch.recv(4096)
    except Exception:
        pass
    err = b""
    try:
        while ch.recv_stderr_ready():
            err += ch.recv_stderr(4096)
    except Exception:
        pass
    ch.close()
    return (out + err).decode(errors='replace').strip()

# Compile check
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo COMPILE_OK')
print('Compile:', r)

if 'COMPILE_OK' in r:
    # Restart BOTH services
    print("Restarting neurolinux-agent...")
    print(run('sudo systemctl restart neurolinux-agent'))
    print("Restarting neurolinux-core (clear 212-connection backlog)...")
    print(run('sudo systemctl restart neurolinux-core'))
    
    import time
    time.sleep(6)
    
    print("Status check:")
    print("  agent:", run('systemctl is-active neurolinux-agent'))
    print("  core: ", run('systemctl is-active neurolinux-core'))
    print("Ports:", run('ss -tlnp | awk \'/808/ {print $4, $6}\''))
    
    # Quick local test
    r = run('curl -s --max-time 5 http://127.0.0.1:8085/health')
    print("Local agent test:", r[:200])
    
    r = run('curl -s --max-time 5 http://127.0.0.1:8080/health')
    print("Local core test: ", r[:200])
else:
    print("COMPILE FAILED. Getting logs...")
    print(run('journalctl -u neurolinux-agent -n 20 --no-pager 2>/dev/null'))

ssh.close()
print("\nAll done!")
