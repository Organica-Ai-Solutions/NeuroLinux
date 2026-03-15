"""Patch Pi via SFTP - write files and restart service"""
import paramiko, time

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

# ── Write a fast agentic API as a SEPARATE microservice ───────────────────
# Rather than patching the big neurolinux_core.py, add a sidecar on port 8085
# that handles AI chat, xArm, camera — fast to deploy, no service restart needed

AGENT_SERVICE = '''#!/usr/bin/env python3
"""
NeuroLinux Agent API - OpenClaw-style agentic microservice
Runs on port 8085. Handles: AI chat, xArm control, camera, system commands.
Bridges to NIS Protocol at 192.168.1.160:8000
"""
import os, sys, subprocess, base64, time
sys.path.insert(0, "/opt/neurolinux/drivers")

from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import httpx

NIS_URL = os.environ.get("NIS_PROTOCOL_URL", "http://192.168.1.160:8000")

app = FastAPI(title="NeuroLinux Agent API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def get_xarm_port():
    devs = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    return devs[0] if devs else None

def xarm_do(servo_id, angle, speed=500):
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - plug in USB"
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if servo_id == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return True, port
    except Exception as e:
        return False, str(e)

def camera_snapshot_b64():
    try:
        import cv2, base64
        cap = cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        if ret:
            _, buf = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            return base64.b64encode(buf.tobytes()).decode()
    except:
        pass
    return None

@app.get("/health")
def health():
    usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = [x for x in os.listdir("/dev") if x.startswith("video")]
    return {
        "status": "ok",
        "version": "1.0.0",
        "nis_url": NIS_URL,
        "xarm": usb[0] if usb else None,
        "camera": len(cams) > 0,
    }

@app.get("/system")
def system_status():
    usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("video")]
    svcs = {}
    for s in ["neurolinux-core","neurolinux-camera","neurohub-ui","redis-server","neurolinux-agent"]:
        svcs[s] = subprocess.getoutput(f"systemctl is-active {s}")
    mem_raw = subprocess.getoutput("free | awk '/^Mem:/{print $3,$2}'").split()
    mem_pct = round(int(mem_raw[0])/int(mem_raw[1])*100) if len(mem_raw)==2 else 0
    cpu_pct = float(subprocess.getoutput("top -bn1 | grep 'Cpu' | awk '{print $2}'").replace('%us,','').strip() or 0)
    temp = subprocess.getoutput("vcgencmd measure_temp 2>/dev/null | cut -d= -f2 || cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null | awk '{printf \"%.1fC\", $1/1000}'")
    return {
        "hostname": subprocess.getoutput("hostname"),
        "version": "0.7.0",
        "uptime": subprocess.getoutput("uptime -p"),
        "ip": subprocess.getoutput("hostname -I | awk '{print $1}'"),
        "cpu_pct": cpu_pct,
        "mem_pct": mem_pct,
        "mem_str": subprocess.getoutput("free -h | awk '/^Mem:/{print $3\"/\"$2}'"),
        "disk": subprocess.getoutput("df -h / | awk 'NR==2{print $3\"/\"$2\" (\"$5\")\"}'"),
        "temp": temp,
        "xarm": {"detected": len(usb)>0, "port": usb[0] if usb else None},
        "camera": {"detected": len(cams)>0, "count": len(cams)},
        "services": svcs,
    }

@app.post("/agent/chat")
async def agent_chat(request: Request):
    """OpenClaw-style agent chat. Routes to local actions or NIS Protocol AI."""
    body = await request.json()
    msg = body.get("message", "").strip()
    msg_l = msg.lower()

    # ── Local hardware commands ──
    if any(x in msg_l for x in ["status", "health check", "how are you"]):
        d = system_status()
        return {"response": f"NeuroLinux {d['version']} on {d['hostname']}. CPU: {d['cpu_pct']:.0f}%, Mem: {d['mem_str']}, Temp: {d['temp']}. Services: {sum(1 for v in d['services'].values() if v=='active')}/{len(d['services'])} active.", "action": "status", "data": d}

    if any(x in msg_l for x in ["snapshot", "photo", "picture", "what do you see", "look"]):
        b64 = camera_snapshot_b64()
        if b64:
            # Also send to Cosmos
            try:
                async with httpx.AsyncClient(timeout=20) as c:
                    r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={"image_base64": b64, "query": msg or "Describe the scene."})
                    cosmos = r.json()
                    recs = cosmos.get("action_recommendations", [])
                    return {
                        "response": f"Captured frame + Cosmos analysis: {cosmos.get('cosmos_reasoning','')[:200]}",
                        "action": "camera_cosmos",
                        "image_base64": b64,
                        "recommendations": recs,
                        "confidence": cosmos.get("combined_confidence", 0),
                    }
            except:
                pass
            return {"response": "Camera snapshot captured.", "action": "snapshot", "image_base64": b64}
        return {"response": "Camera not available.", "action": "snapshot", "error": "no_camera"}

    if any(x in msg_l for x in ["home", "reset arm", "arm home", "xarm home"]):
        ok, result = xarm_do("all", 0, 500)
        return {"response": f"xArm {'moved to home position' if ok else 'error: '+result}.", "action": "xarm_home", "ok": ok}

    if any(x in msg_l for x in ["wave", "hello arm", "say hello"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found - plug in USB cable.", "action": "xarm_wave", "ok": False}
        try:
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            for angle in [0, 90, 30, 90, 30, 90, 0]:
                arm.move_servo(2, angle, 800)
                time.sleep(0.4)
            arm.disconnect()
            return {"response": "xArm waved hello! The first robot gesture.", "action": "xarm_wave", "ok": True}
        except Exception as e:
            return {"response": f"Wave error: {e}", "action": "xarm_wave", "ok": False}

    if any(x in msg_l for x in ["open gripper", "open claw", "release"]):
        ok, result = xarm_do(6, 90, 500)
        return {"response": f"Gripper {'opened' if ok else 'error: '+result}.", "action": "gripper_open", "ok": ok}

    if any(x in msg_l for x in ["close gripper", "close claw", "grab", "grasp"]):
        ok, result = xarm_do(6, 0, 500)
        return {"response": f"Gripper {'closed' if ok else 'error: '+result}.", "action": "gripper_close", "ok": ok}

    if any(x in msg_l for x in ["lift", "raise arm", "arm up"]):
        ok, result = xarm_do(3, 90, 600)
        return {"response": f"Arm {'raised' if ok else 'error: '+result}.", "action": "xarm_lift", "ok": ok}

    if any(x in msg_l for x in ["lower", "arm down"]):
        ok, result = xarm_do(3, 0, 600)
        return {"response": f"Arm {'lowered' if ok else 'error: '+result}.", "action": "xarm_lower", "ok": ok}

    if any(x in msg_l for x in ["devices", "list hardware", "what devices"]):
        usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        cams = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("video")]
        devs = (["xArm on "+usb[0]] if usb else []) + (["Pi Camera on "+cams[0]] if cams else [])
        return {"response": f"Hardware: {', '.join(devs) if devs else 'No devices detected. Plug in xArm USB.'}", "action": "list_devices", "xarm": usb, "cameras": cams[:3]}

    # ── Route to NIS Protocol AI ──
    try:
        async with httpx.AsyncClient(timeout=25) as c:
            # Try direct agent chat
            r = await c.post(f"{NIS_URL}/v4/agents/chat", json={"message": msg, "context": {"device": "neurolinux-pi"}})
            if r.status_code == 200:
                d = r.json()
                return {"response": d.get("response", str(d)[:300]), "action": "nis_agent", "data": d}
    except:
        pass

    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.post(f"{NIS_URL}/openclaw/invoke", json={"tool": "general_llm", "parameters": {"prompt": msg}})
            if r.status_code == 200:
                d = r.json()
                resp = d.get("result", {})
                if isinstance(resp, dict):
                    resp = resp.get("response", str(resp))
                return {"response": str(resp)[:500], "action": "openclaw_llm"}
    except:
        pass

    return {
        "response": f"I can do: 'status', 'snapshot', 'wave', 'xarm home', 'open gripper', 'close gripper', 'lift', 'lower', 'devices'. Or ask me anything and I'll route to the NIS Protocol AI.",
        "action": "help",
        "available_commands": ["status", "snapshot", "wave", "xarm home", "open gripper", "close gripper", "lift", "lower", "devices"]
    }

@app.post("/xarm/move")
async def xarm_move(request: Request):
    body = await request.json()
    ok, result = xarm_do(body.get("servo_id","all"), float(body.get("angle",0)), int(body.get("speed",500)))
    if not ok: raise HTTPException(status_code=500, detail=result)
    return {"status": "ok", "servo_id": body.get("servo_id"), "angle": body.get("angle"), "port": result}

@app.post("/xarm/sequence")
async def xarm_sequence(request: Request):
    body = await request.json()
    port = get_xarm_port()
    if not port: raise HTTPException(status_code=404, detail="xArm not found")
    steps = body.get("steps", [])
    results = []
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        for step in steps:
            arm.move_servo(step.get("servo",1), step.get("angle",0), step.get("speed",500))
            time.sleep(step.get("delay", 0.3))
            results.append({"servo": step.get("servo"), "angle": step.get("angle"), "ok": True})
        arm.disconnect()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {"status": "ok", "steps_executed": len(results), "results": results}

@app.post("/camera/cosmos")
async def camera_cosmos(request: Request):
    body = await request.json() if int(request.headers.get("content-length","0")) > 0 else {}
    query = body.get("query", "What objects do you see? What should the robot arm do?")
    b64 = camera_snapshot_b64()
    if not b64: raise HTTPException(status_code=503, detail="Camera not available")
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={"image_base64": b64, "query": query, "robot_state": {"device": "neurolinux-pi"}})
        d = r.json()
    return {"status": "ok", "cosmos_reasoning": d.get("cosmos_reasoning",""), "action_recommendations": d.get("action_recommendations",[]), "confidence": d.get("combined_confidence",0), "image_captured": True}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8085, log_level="info")
'''

print("Writing agent service to Pi...")
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(AGENT_SERVICE)

# Write systemd service
SYSTEMD_UNIT = '''[Unit]
Description=NeuroLinux Agent API (OpenClaw-style)
After=network.target neurolinux-core.service
Wants=neurolinux-core.service

[Service]
Type=simple
User=pi
WorkingDirectory=/opt/neurolinux
Environment=NIS_PROTOCOL_URL=http://192.168.1.160:8000
ExecStart=/opt/neurolinux/venv/bin/python3 /opt/neurolinux/neurolinux_agent.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
'''

with sftp.open('/tmp/neurolinux-agent.service', 'w') as f:
    f.write(SYSTEMD_UNIT)

sftp.close()
print("Files written. Installing service...")

# Install and start service
cmds = [
    "sudo cp /tmp/neurolinux-agent.service /etc/systemd/system/neurolinux-agent.service",
    "sudo systemctl daemon-reload",
    "sudo systemctl enable neurolinux-agent",
    "sudo systemctl restart neurolinux-agent",
    "sleep 4",
    "systemctl is-active neurolinux-agent",
    "ss -tlnp | grep 8085",
]
for cmd in cmds:
    channel = ssh.get_transport().open_session()
    channel.exec_command(cmd)
    out = channel.makefile('r').read().strip()
    err = channel.makefile_stderr('r').read().strip()
    r = out or err
    if r: print(f"  {cmd[:40]}: {r}")
    channel.close()

ssh.close()
print("\nAgent service deployed! Port 8085")
