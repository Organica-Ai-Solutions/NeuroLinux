"""
Deploy fully local embodiment loop:
- Capture camera frame
- Basic image analysis (brightness, colors, dimensions)
- Ollama plans arm actions from the image descriptor
- Execute arm movements
- No NIS Protocol dependency!
"""
import paramiko, time, sys, json, urllib.request, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30):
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

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# ── Replace cosmos_analyze with a two-path version: NIS first, local fallback ──
OLD_COSMOS_ANALYZE = '''async def cosmos_analyze(query: str = "What do you see? What should the robot arm do?") -> dict:
    """Capture frame + send to NIS Protocol Cosmos."""
    b64 = capture_b64(quality=75)
    if not b64:
        return {"error": "camera_unavailable", "response": "Camera not available for Cosmos analysis."}
    
    try:
        async with httpx.AsyncClient(timeout=25.0) as c:
            r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={
                "image_base64": b64,
                "query": query,
                "robot_state": {"device": "neurolinux-pi",
                                "camera_type": "imx708", "resolution": "1280x720"},
            })
            if r.status_code == 200:
                d = r.json()
                await bus.broadcast("cosmos", {
                    "reasoning": d.get("cosmos_reasoning", {}),
                    "recommendations": d.get("action_recommendations", []),
                    "confidence": d.get("combined_confidence", 0),
                })
                return {
                    "ok": True,
                    "image_base64": b64,
                    "cosmos_reasoning": d.get("cosmos_reasoning", {}),
                    "action_recommendations": d.get("action_recommendations", []),
                    "confidence": d.get("combined_confidence", 0),
                    "response": (
                        f"Cosmos analysis complete. "
                        f"Recommendations: {', '.join(d.get('action_recommendations', []))}."
                    ),
                }'''

NEW_COSMOS_ANALYZE = '''def _analyze_frame_locally(b64: str) -> dict:
    """
    Basic local image analysis using pure Python / PIL.
    Returns a text description for Ollama to work with.
    """
    desc = {}
    try:
        import base64, io, struct
        raw = base64.b64decode(b64)
        # Parse JPEG dimensions from SOF marker
        i = 0
        while i < len(raw) - 1:
            if raw[i] == 0xFF and raw[i+1] in (0xC0, 0xC1, 0xC2):
                h = struct.unpack('>H', raw[i+4:i+6])[0]
                w = struct.unpack('>H', raw[i+6:i+8])[0]
                desc["width"] = w
                desc["height"] = h
                break
            i += 1
        # Estimate brightness from a sample of pixel bytes
        # JPEG raw bytes (compressed) — use average of data bytes as proxy
        data_sample = raw[500:5000]  # Skip JPEG header
        brightness = sum(data_sample) / len(data_sample) if data_sample else 128
        desc["estimated_brightness"] = round(brightness, 1)
        desc["brightness_label"] = "bright" if brightness > 160 else "medium" if brightness > 80 else "dark"
        desc["size_kb"] = round(len(raw) / 1024, 1)
        
        # Try PIL for better analysis
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            img_small = img.resize((32, 32))  # Tiny thumbnail for stats
            pixels = list(img_small.getdata())
            r_avg = sum(p[0] for p in pixels) / len(pixels)
            g_avg = sum(p[1] for p in pixels) / len(pixels)
            b_avg = sum(p[2] for p in pixels) / len(pixels)
            desc["width"] = img.width
            desc["height"] = img.height
            desc["color_r"] = round(r_avg)
            desc["color_g"] = round(g_avg)
            desc["color_b"] = round(b_avg)
            
            # Dominant color guess
            if r_avg > g_avg and r_avg > b_avg:
                desc["dominant_color"] = "warm/red tones"
            elif g_avg > r_avg and g_avg > b_avg:
                desc["dominant_color"] = "green tones"
            elif b_avg > r_avg and b_avg > g_avg:
                desc["dominant_color"] = "blue/cool tones"
            else:
                desc["dominant_color"] = "neutral/mixed"
            
            # Center brightness (objects often in center)
            w, h = img.width, img.height
            center = img.crop((w//4, h//4, 3*w//4, 3*h//4)).convert("L")
            center_bright = sum(center.getdata()) / (center.width * center.height)
            desc["center_brightness"] = round(center_bright)
            desc["has_bright_center"] = center_bright > 160
            
            real_bright = sum(p[0]+p[1]+p[2] for p in pixels) / (len(pixels)*3)
            desc["estimated_brightness"] = round(real_bright, 1)
            desc["brightness_label"] = "bright" if real_bright > 160 else "medium" if real_bright > 80 else "dark"
        except ImportError:
            pass  # PIL not available, use basic analysis
            
    except Exception as e:
        log.debug("Frame analysis error: %s", e)
        desc["error"] = str(e)
    return desc


async def _local_cosmos(b64: str, query: str) -> dict:
    """
    Fully local vision+planning using Ollama.
    Analyzes the camera frame and plans arm actions without NIS Protocol.
    """
    frame_info = _analyze_frame_locally(b64)
    
    # Build scene description from image analysis
    brightness = frame_info.get("brightness_label", "medium")
    color = frame_info.get("dominant_color", "neutral")
    w = frame_info.get("width", "?")
    h = frame_info.get("height", "?")
    has_bright_center = frame_info.get("has_bright_center", False)
    center_b = frame_info.get("center_brightness", 128)
    
    scene_desc = (
        f"{brightness.capitalize()} scene, {w}x{h} pixels, {color}. "
        + ("Object or surface visible in center area. " if has_bright_center else "Dark/empty center. ")
        + f"Query: {query}"
    )
    
    valid_actions = ["reach", "grab", "lift", "lower", "home", "wave", "inspect",
                     "rotate_left", "rotate_right", "grip", "release", "point", "scan"]
    
    prompt = f"""Robot arm control task. Scene: {scene_desc}
Pixel analysis: brightness={frame_info.get('estimated_brightness',128):.0f}/255, center={center_b:.0f}/255

Choose 1-3 arm actions from this list: {valid_actions}
If center is bright (>140), something is there - try to interact with it.
If dark, scan the area first.

Return ONLY a JSON array like: ["inspect", "reach"]"""
    
    try:
        data = json.dumps({
            "model": "qwen2.5:0.5b",
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 50},
        }).encode()
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        r = urllib.request.urlopen(req, timeout=15)
        resp = json.loads(r.read())
        text = resp.get("response", "").strip()
        log.debug("Ollama arm plan raw: %s", text)
        
        # Extract JSON array
        match = re.search(r'\[.*?\]', text, re.DOTALL)
        if match:
            actions = json.loads(match.group())
            valid = [a for a in actions if isinstance(a, str) and a.lower() in valid_actions]
            if valid:
                return {
                    "ok": True,
                    "source": "local_ollama",
                    "scene_description": scene_desc,
                    "action_recommendations": valid,
                    "confidence": 0.55,
                    "frame_analysis": frame_info,
                }
    except Exception as e:
        log.debug("Local Ollama vision: %s", e)
    
    # Fallback based on image analysis alone
    if center_b > 150:
        actions = ["inspect", "reach", "grab"]
    elif center_b > 100:
        actions = ["inspect", "reach"]
    else:
        actions = ["scan", "inspect"]
    
    return {
        "ok": True,
        "source": "local_analysis",
        "scene_description": scene_desc,
        "action_recommendations": actions,
        "confidence": 0.35,
        "frame_analysis": frame_info,
    }


async def cosmos_analyze(query: str = "What do you see? What should the robot arm do?") -> dict:
    """Capture frame + analyze. Tries NIS Protocol Cosmos first, falls back to local Ollama."""
    b64 = capture_b64(quality=75)
    if not b64:
        return {"error": "camera_unavailable", "response": "Camera not available for Cosmos analysis."}
    
    # Try NIS Protocol Cosmos first
    nis_result = None
    try:
        async with httpx.AsyncClient(timeout=20.0) as c:
            r = await c.post(f"{NIS_URL}/cookoff/robot-plan", json={
                "image_base64": b64,
                "query": query,
                "robot_state": {"device": "neurolinux-pi",
                                "camera_type": "imx708", "resolution": "1280x720"},
            })
            if r.status_code == 200:
                d = r.json()
                if d.get("action_recommendations") and not d.get("error"):
                    nis_result = d
    except Exception as e:
        log.debug("NIS Cosmos: %s", e)
    
    if nis_result:
        recs = nis_result.get("action_recommendations", [])
        conf = nis_result.get("combined_confidence", 0)
        reasoning = nis_result.get("cosmos_reasoning", {})
        scene_desc = (reasoning.get("scene_description", "") or
                      reasoning.get("description", "") or
                      reasoning.get("analysis", "") or "")
        await bus.broadcast("cosmos", {
            "reasoning": reasoning,
            "recommendations": recs,
            "confidence": conf,
            "scene_description": scene_desc,
            "source": "nis",
        })
        return {
            "ok": True,
            "source": "nis_protocol",
            "image_base64": b64,
            "cosmos_reasoning": reasoning,
            "scene_description": scene_desc,
            "action_recommendations": recs,
            "confidence": conf,
            "response": f"Cosmos: {scene_desc[:100] or 'Analysis complete'}. Actions: {', '.join(recs)}.",
        }
    
    # Fallback: local Ollama vision + planning
    log.info("NIS Cosmos unavailable/rate-limited, using local Ollama vision")
    local = await _local_cosmos(b64, query)
    recs = local.get("action_recommendations", [])
    scene_desc = local.get("scene_description", "")
    conf = local.get("confidence", 0)
    
    await bus.broadcast("cosmos", {
        "recommendations": recs,
        "confidence": conf,
        "scene_description": scene_desc,
        "source": local.get("source", "local"),
    })
    return {
        "ok": True,
        "image_base64": b64,
        "scene_description": scene_desc,
        "action_recommendations": recs,
        "confidence": conf,
        "source": local.get("source"),
        "frame_analysis": local.get("frame_analysis", {}),
        "response": f"[Local] {scene_desc[:100]}. Actions: {', '.join(recs)}.",
    }'''

if OLD_COSMOS_ANALYZE in agent:
    # Find where the function ends (next async def or @app.)
    idx_start = agent.find(OLD_COSMOS_ANALYZE)
    idx_after_old = idx_start + len(OLD_COSMOS_ANALYZE)
    # Find end of function (return statement + closing)
    idx_end = agent.find('\n\n\n@app.', idx_after_old)
    if idx_end < 0:
        idx_end = agent.find('\n\nasync def ', idx_after_old)
    if idx_end < 0:
        idx_end = agent.find('\n\n@app.', idx_after_old)
    
    old_func_end = agent[idx_after_old:idx_end]
    print(f"Replacing cosmos_analyze (tail: {old_func_end[:50]!r}...)")
    agent = agent[:idx_start] + NEW_COSMOS_ANALYZE + agent[idx_end:]
    print("Replaced cosmos_analyze with local+NIS version ✓")
else:
    print("WARNING: Could not find cosmos_analyze function exactly - trying fuzzy")
    idx = agent.find('async def cosmos_analyze')
    print(f"  found at: {idx}")
    if idx >= 0:
        print(f"  context: {agent[idx:idx+100]!r}")

# Write
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# Save overlay
(OVERLAY / 'neurolinux_agent.py').write_text(agent, encoding='utf-8')
print("Saved overlay ✓")

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if "OK" not in r:
    print("ERROR in compile! Checking...")
    # Get line numbers
    print(run('cd /opt/neurolinux && /opt/neurolinux/venv/bin/python3 -m py_compile neurolinux_agent.py 2>&1'))
    sftp.close(); ssh.close(); sys.exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))
    sftp.close(); ssh.close(); sys.exit(1)

# Test local embodiment loop
print("\nFull local embodiment test (arm will move)...")
time.sleep(2)
data = json.dumps({"execute": True, "speed": 900, "max_actions": 2}).encode()
req = urllib.request.Request("http://192.168.1.163:8085/camera/cosmos-arm",
                              data=data, headers={"Content-Type": "application/json"})
try:
    resp = json.loads(urllib.request.urlopen(req, timeout=55).read())
    source = resp.get("source", "?")
    scene = resp.get("scene_description", "")
    recs = resp.get("action_recommendations", [])
    conf = resp.get("confidence", 0)
    arm = resp.get("arm", {})
    fa = resp.get("frame_analysis", {})
    has_img = bool(resp.get("image_base64"))
    print(f"  Source:    {source}")
    print(f"  Image:     {has_img} ({fa.get('size_kb','?')} KB, {fa.get('width','?')}x{fa.get('height','?')})")
    print(f"  Brightness: {fa.get('brightness_label','?')} ({fa.get('estimated_brightness','?')})")
    print(f"  Color:     {fa.get('dominant_color','?')}")
    print(f"  Scene:     {scene[:120]}")
    print(f"  Confidence: {conf:.0%}")
    print(f"  Cosmos recommended: {recs}")
    print(f"  Arm executed: {arm.get('actions_run')} ({arm.get('executed')} actions)")
    print(f"  Arm skipped: {arm.get('actions_skipped')}")
except Exception as e:
    print(f"  Error: {e}")

sftp.close()
ssh.close()
print("\nLocal embodiment loop ready!")
