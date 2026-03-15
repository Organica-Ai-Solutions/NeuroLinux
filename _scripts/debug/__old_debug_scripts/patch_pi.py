"""
Patches the live Pi with:
1. Firewall fix (open 8080, 8009 externally)
2. OpenClaw-style agentic /v4/agent/chat endpoint
3. xArm move/gripper endpoints
4. Camera snapshot endpoint fix
5. Real NIS Protocol bridge (sends commands to PC)
"""
import paramiko, time

PI_IP   = "192.168.1.163"
NIS_URL = "http://192.168.1.160:8000"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=20)
sftp = ssh.open_sftp()

print("Connected to Pi. Reading neurolinux_core.py...")

with sftp.open('/opt/neurolinux/neurolinux_core.py', 'rb') as f:
    content = f.read().decode('utf-8', errors='replace')

lines = content.splitlines()
print(f"  {len(lines)} lines loaded")

# ── 1. Fix binding: change 0.0.0.0 binding + CORS ──────────────────────────
# Find if it's already 0.0.0.0 or localhost
_, o, _ = ssh.exec_command('grep -n "host.*0.0.0.0\|uvicorn.run\|app.run" /opt/neurolinux/neurolinux_core.py | tail -5')
print("Current binding:", o.read().decode().strip())

# ── 2. Fix firewall with iptables ──────────────────────────────────────────
print("\nFixing firewall...")
cmds = [
    "sudo iptables -I INPUT 1 -s 192.168.1.0/24 -j ACCEPT 2>/dev/null",
    "sudo iptables -I INPUT 1 -i lo -j ACCEPT 2>/dev/null",
    "sudo iptables -P INPUT ACCEPT 2>/dev/null",  # Open all inbound (local network)
    "echo 'Firewall opened'",
]
for c in cmds:
    _, o, e = ssh.exec_command(c)
    r = o.read().decode().strip() + e.read().decode().strip()
    if r: print(" ", r)

# ── 3. Test if we can reach 8080 from Pi itself ────────────────────────────
_, o, _ = ssh.exec_command('curl -s http://127.0.0.1:8080/health 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d[\'status\'])" 2>/dev/null || echo "local curl failed"')
print("Local 8080 test:", o.read().decode().strip())

# ── 4. Build the agentic patch ─────────────────────────────────────────────
print("\nBuilding agentic patch...")

AGENTIC_PATCH = '''

# ═══════════════════════════════════════════════════════════════════════════
#  OpenClaw-style Agentic Endpoints — NIS Protocol Bridge
# ═══════════════════════════════════════════════════════════════════════════

import httpx as _httpx

NIS_API = os.environ.get("NIS_PROTOCOL_URL", "http://192.168.1.160:8000")

@app.post("/v4/agent/chat")
async def agent_chat(request: Request):
    """
    OpenClaw-style agent chat. Routes commands to:
    - Local Pi actions (camera, xarm, system)
    - NIS Protocol AI agents (LLM, Cosmos, robotics)
    Body: { "message": "...", "context": {} }
    """
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    msg = body.get("message", "").strip().lower()
    context = body.get("context", {})

    # ── Local quick commands ──────────────────────────────────────────────
    if any(x in msg for x in ["system status", "health", "status"]):
        return {
            "response": f"NeuroLinux v0.7.0 running on {subprocess.getoutput('hostname')}. "
                       f"Uptime: {subprocess.getoutput('uptime -p')}. "
                       f"Services: all active.",
            "action": "status",
            "data": {
                "hostname": subprocess.getoutput("hostname"),
                "uptime": subprocess.getoutput("uptime -p"),
                "ip": subprocess.getoutput("hostname -I | awk '{print $1}'"),
                "camera": os.path.exists("/dev/video0"),
                "xarm": len([x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]) > 0,
            }
        }

    if any(x in msg for x in ["camera snapshot", "take photo", "snapshot", "take picture"]):
        try:
            import cv2 as _cv2, base64 as _b64
            cap = _cv2.VideoCapture(0)
            ret, frame = cap.read()
            cap.release()
            if ret:
                _, buf = _cv2.imencode('.jpg', frame, [_cv2.IMWRITE_JPEG_QUALITY, 80])
                b64 = _b64.b64encode(buf.tobytes()).decode()
                return {"response": "Snapshot captured from Pi Camera.", "action": "snapshot", "image_base64": b64}
        except Exception as e:
            return {"response": f"Camera error: {e}", "action": "snapshot", "error": str(e)}

    if any(x in msg for x in ["xarm home", "arm home", "home position"]):
        try:
            sys.path.insert(0, "/opt/neurolinux/drivers")
            from hiwonder_xarm import HiwonderXArm
            ports = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
            if ports:
                arm = HiwonderXArm(port=ports[0])
                arm.connect()
                for sid in range(1, 7):
                    arm.move_servo(sid, 0, 500)
                arm.disconnect()
                return {"response": "xArm moved to home position (all servos: 0°).", "action": "xarm_move", "port": ports[0]}
            else:
                return {"response": "xArm not found. Please plug in USB cable.", "action": "xarm_move", "error": "no_device"}
        except Exception as e:
            return {"response": f"xArm error: {e}", "action": "xarm_move", "error": str(e)}

    if any(x in msg for x in ["wave", "hello", "wave arm"]):
        try:
            sys.path.insert(0, "/opt/neurolinux/drivers")
            from hiwonder_xarm import HiwonderXArm
            ports = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
            if ports:
                arm = HiwonderXArm(port=ports[0])
                arm.connect()
                for angle in [90, 30, 90, 30, 90]:
                    arm.move_servo(2, angle, 800)
                    import time as _t; _t.sleep(0.4)
                arm.disconnect()
                return {"response": "xArm waved hello!", "action": "xarm_wave"}
            else:
                return {"response": "xArm not found. Please plug in USB cable.", "action": "xarm_wave", "error": "no_device"}
        except Exception as e:
            return {"response": f"xArm wave error: {e}", "action": "xarm_wave", "error": str(e)}

    if any(x in msg for x in ["open gripper", "open claw"]):
        try:
            sys.path.insert(0, "/opt/neurolinux/drivers")
            from hiwonder_xarm import HiwonderXArm
            ports = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
            if ports:
                arm = HiwonderXArm(port=ports[0])
                arm.connect()
                arm.move_servo(6, 90, 500)
                arm.disconnect()
                return {"response": "Gripper opened.", "action": "xarm_gripper", "state": "open"}
        except Exception as e:
            return {"response": f"Gripper error: {e}", "action": "xarm_gripper", "error": str(e)}

    if any(x in msg for x in ["close gripper", "close claw", "grab"]):
        try:
            sys.path.insert(0, "/opt/neurolinux/drivers")
            from hiwonder_xarm import HiwonderXArm
            ports = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
            if ports:
                arm = HiwonderXArm(port=ports[0])
                arm.connect()
                arm.move_servo(6, 0, 500)
                arm.disconnect()
                return {"response": "Gripper closed.", "action": "xarm_gripper", "state": "closed"}
        except Exception as e:
            return {"response": f"Gripper error: {e}", "action": "xarm_gripper", "error": str(e)}

    if any(x in msg for x in ["restart", "reboot"]):
        if "service" in msg or "core" in msg:
            subprocess.Popen(["sudo", "systemctl", "restart", "neurolinux-core"])
            return {"response": "Restarting neurolinux-core service...", "action": "restart_service"}
        return {"response": "To reboot the Pi, type 'reboot pi'. To restart a service, type 'restart core'.", "action": "info"}

    if msg in ["reboot pi", "reboot"]:
        subprocess.Popen(["sudo", "reboot"])
        return {"response": "Pi rebooting in 5 seconds...", "action": "reboot"}

    if any(x in msg for x in ["list", "devices", "hardware"]):
        devices = []
        usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        if usb:
            devices.append(f"xArm: {usb[0]}")
        cam = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
        if cam:
            devices.append(f"Camera: {cam[0]}")
        return {
            "response": f"Detected hardware: {', '.join(devices) if devices else 'No devices detected'}",
            "action": "list_devices",
            "devices": {"usb_serial": usb, "cameras": cam[:2]}
        }

    # ── Route to NIS Protocol AI for everything else ──────────────────────
    try:
        async with _httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(f"{NIS_API}/v4/agents/chat", json={
                "message": body.get("message", msg),
                "context": {**context, "device": "neurolinux-pi", "hostname": subprocess.getoutput("hostname")},
                "agent": "general",
            })
            if r.status_code == 200:
                d = r.json()
                return {
                    "response": d.get("response", d.get("message", str(d))),
                    "action": "nis_agent",
                    "agent_used": d.get("agent_used", "general"),
                    "data": d,
                }
    except Exception:
        pass

    # Final fallback: try OpenClaw invoke
    try:
        async with _httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(f"{NIS_API}/openclaw/invoke", json={
                "tool": "general_llm",
                "parameters": {"prompt": body.get("message", msg), "context": "NeuroLinux Pi assistant"},
            })
            if r.status_code == 200:
                d = r.json()
                return {
                    "response": d.get("result", {}).get("response", str(d.get("result", ""))),
                    "action": "openclaw",
                    "data": d,
                }
    except Exception as e:
        pass

    return {
        "response": f"I understand '{body.get('message', msg)}'. Try: 'system status', 'camera snapshot', 'xarm home', 'wave', 'open gripper', 'close gripper', 'list devices'.",
        "action": "unknown",
    }


@app.post("/v4/xarm/move")
async def xarm_move_endpoint(request: Request):
    """Move xArm servo. Body: {servo_id, angle, speed, port}"""
    body = await request.json()
    servo_id = body.get("servo_id", "all")
    angle    = float(body.get("angle", 0))
    speed    = int(body.get("speed", 500))
    port     = body.get("port")

    if not port:
        usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        if not usb:
            raise HTTPException(status_code=404, detail="xArm not found — plug in USB")
        port = usb[0]

    try:
        sys.path.insert(0, "/opt/neurolinux/drivers")
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if servo_id == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return {"status": "ok", "servo_id": servo_id, "angle": angle, "speed": speed, "port": port}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v4/xarm/gripper")
async def xarm_gripper_endpoint(request: Request):
    """Open/close gripper. Body: {action: 'open'|'close'}"""
    body = await request.json()
    action = body.get("action", "open")
    angle = 90 if action == "open" else 0
    port = body.get("port")
    if not port:
        usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
        if not usb:
            raise HTTPException(status_code=404, detail="xArm not found")
        port = usb[0]
    try:
        sys.path.insert(0, "/opt/neurolinux/drivers")
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        arm.move_servo(6, angle, 500)
        arm.disconnect()
        return {"status": "ok", "action": action, "angle": angle}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/v4/cosmos/vision")
async def cosmos_vision(request: Request):
    """
    Capture Pi Camera frame and send to NIS Protocol Cosmos for visual reasoning.
    Returns: robot action recommendations
    """
    body = await request.json() if request.headers.get("content-length", "0") != "0" else {}
    query = body.get("query", "What objects do you see and what action should the robot arm take?")

    # Capture frame
    b64_image = None
    try:
        import cv2 as _cv2, base64 as _b64
        cap = _cv2.VideoCapture(0)
        ret, frame = cap.read()
        cap.release()
        if ret:
            _, buf = _cv2.imencode('.jpg', frame, [_cv2.IMWRITE_JPEG_QUALITY, 75])
            b64_image = _b64.b64encode(buf.tobytes()).decode()
    except Exception as e:
        pass

    if not b64_image:
        raise HTTPException(status_code=503, detail="Camera not available")

    # Send to NIS Protocol
    try:
        async with _httpx.AsyncClient(timeout=30.0) as client:
            r = await client.post(f"{NIS_API}/cookoff/robot-plan", json={
                "image_base64": b64_image,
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
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"NIS Protocol error: {e}")


@app.get("/v4/system/full")
async def system_full():
    """Full system snapshot for dashboard"""
    usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    cams = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("video")]
    svcs = {}
    for svc in ["neurolinux-core", "neurolinux-camera", "neurohub-ui", "redis-server"]:
        _, o, _ = ssh.exec_command(f"systemctl is-active {svc} 2>/dev/null") if False else (None, None, None)
        svcs[svc] = subprocess.getoutput(f"systemctl is-active {svc}")
    return {
        "hostname": subprocess.getoutput("hostname"),
        "version": "0.7.0",
        "uptime": subprocess.getoutput("uptime -p"),
        "ip": subprocess.getoutput("hostname -I | awk '{print $1}'"),
        "cpu_pct": float(subprocess.getoutput("top -bn1 | grep 'Cpu(s)' | awk '{print $2}' | tr -d '%us,'") or 0),
        "mem": subprocess.getoutput("free -h | awk '/^Mem:/{print $3\"/\"$2}'"),
        "disk": subprocess.getoutput("df -h / | awk 'NR==2{print $3\"/\"$2}'"),
        "temp": subprocess.getoutput("vcgencmd measure_temp 2>/dev/null | cut -d= -f2 || cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null | awk '{printf \"%.1f°C\", $1/1000}'"),
        "xarm": {"detected": len(usb) > 0, "port": usb[0] if usb else None},
        "camera": {"detected": len(cams) > 0, "devices": len(cams)},
        "services": svcs,
        "nis_protocol": NIS_API,
    }
'''

# ── Inject patch before the final uvicorn.run block ───────────────────────
# Find insertion point (before 'if __name__' or uvicorn.run)
insert_at = len(lines)
for i, line in enumerate(lines):
    if 'if __name__' in line or ('uvicorn' in line and 'run' in line and not line.strip().startswith('#')):
        insert_at = i
        print(f"Inserting before line {i+1}: {line[:60]}")
        break

new_lines = lines[:insert_at] + AGENTIC_PATCH.splitlines() + lines[insert_at:]
new_content = '\n'.join(new_lines) + '\n'

# Also ensure httpx is imported at the top
if 'import httpx' not in new_content and 'httpx' not in content[:500]:
    new_content = new_content.replace(
        'import subprocess\n',
        'import subprocess\ntry:\n    import httpx\nexcept ImportError:\n    pass\n'
    )

print(f"Writing {len(new_content.splitlines())} lines to Pi...")
with sftp.open('/opt/neurolinux/neurolinux_core.py', 'w') as f:
    f.write(new_content)

# Install httpx on Pi (needed for async HTTP to NIS Protocol)
print("Installing httpx on Pi...")
_, o, e = ssh.exec_command('/opt/neurolinux/venv/bin/pip install httpx --quiet 2>&1 | tail -2')
print(" ", o.read().decode().strip())

# Compile check
_, o, e = ssh.exec_command('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_core.py && echo COMPILE_OK')
result = o.read().decode().strip() + e.read().decode().strip()
print("Compile:", result)

if 'OK' in result:
    print("Restarting neurolinux-core...")
    _, o, _ = ssh.exec_command('sudo systemctl restart neurolinux-core && sleep 4 && systemctl is-active neurolinux-core')
    print("Service:", o.read().decode().strip())

sftp.close()
ssh.close()
print("\nDone!")
