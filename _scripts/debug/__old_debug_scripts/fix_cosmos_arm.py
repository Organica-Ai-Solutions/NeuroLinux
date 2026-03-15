"""
Fix the Camera→Cosmos→xArm loop:
1. Use a better Cosmos query that asks for physical robot actions
2. Add local LLM (Ollama) to interpret scene and plan arm movements
3. Expand action map to handle generic NIS protocol responses
"""
import paramiko, time, sys, json, urllib.request
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY_AGENT = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\neurolinux_agent.py"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=25):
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

# ── 1. Upgrade arm_execute_action to use Ollama for smart action mapping ──────
OLD_ACTION_MAP = '''# ── Cosmos → xArm action mapping ──────────────────────────────────────────────
# Maps Cosmos action_recommendations keywords to xArm servo sequences
_ACTION_MAP = {'''

NEW_ACTION_PREFIX = '''# ── Cosmos → xArm action mapping ──────────────────────────────────────────────
# Maps Cosmos action_recommendations keywords to xArm servo sequences
_ACTION_MAP = {
    # Generic NIS pipeline words → sensible arm movements
    "analyze":       [{"servo_id": 2, "angle": 45}, {"servo_id": 3, "angle": 60}],  # look position
    "inspect":       [{"servo_id": 2, "angle": 45}, {"servo_id": 3, "angle": 60}],
    "observe":       [{"servo_id": 1, "angle": 120}, {"servo_id": 2, "angle": 30}],
    "execute":       [{"servo_id": 2, "angle": 60}, {"servo_id": 3, "angle": 90}],  # reach
    "verify":        [{"servo_id": 1, "angle": 60}, {"servo_id": 1, "angle": 180}, {"servo_id": 1, "angle": 120}],  # scan
    "approach":      [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90}],
    "navigate":      [{"servo_id": 1, "angle": 60}, {"servo_id": 1, "angle": 120}],
    "interact":      [{"servo_id": 2, "angle": 90}, {"servo_id": 6, "angle": 0}],   # reach + grip
    "manipulate":    [{"servo_id": 2, "angle": 60}, {"servo_id": 3, "angle": 90}, {"servo_id": 6, "angle": 0}],
    "detect":        [{"servo_id": 1, "angle": 60}, {"servo_id": 2, "angle": 30}],  # scan left
    "move_to":       [{"servo_id": 2, "angle": 90}, {"servo_id": 3, "angle": 90}],
    "avoid":         [{"servo_id": 2, "angle": 0}, {"servo_id": 3, "angle": 0}],    # retract
    "stop":          "home",'''

if OLD_ACTION_MAP in agent:
    # Replace just the opening of _ACTION_MAP
    agent = agent.replace(OLD_ACTION_MAP, NEW_ACTION_PREFIX, 1)
    print("Expanded action map ✓")
else:
    print("WARNING: Could not find _ACTION_MAP")

# ── 2. Add Ollama scene→action planner function before camera_cosmos_arm ep ────
OLD_COSMOS_ARM_EP = '''@app.post("/camera/cosmos-arm")
async def camera_cosmos_arm(request: Request):'''

OLLAMA_PLANNER = '''
async def _ollama_plan_arm_actions(scene_desc: str, cosmos_recs: list) -> list:
    """
    Use local Ollama to convert a scene description into physical arm actions.
    Returns a list of action strings from _ACTION_MAP.
    """
    if not scene_desc and not cosmos_recs:
        return []
    
    valid_actions = list(_ACTION_MAP.keys())
    prompt = f"""You control a 6-DOF robot arm. Given this scene, return ONLY a JSON list of 1-3 arm actions.

Scene: {scene_desc or 'unknown scene'}
Cosmos suggests: {cosmos_recs}

Valid actions: {valid_actions[:20]}

Return ONLY valid JSON like: ["reach", "grab", "lift"]
Do not explain. Return only the JSON array."""
    
    try:
        data = json.dumps({"model": "qwen2.5:0.5b", "prompt": prompt,
                           "stream": False, "options": {"temperature": 0.1}}).encode()
        req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                      data=data, headers={"Content-Type": "application/json"})
        r = urllib.request.urlopen(req, timeout=12)
        resp = json.loads(r.read())
        text = resp.get("response", "").strip()
        # Extract JSON array from response
        import re
        match = re.search(r'\\[.*?\\]', text, re.DOTALL)
        if match:
            actions = json.loads(match.group())
            # Filter to only valid actions
            return [a for a in actions if isinstance(a, str) and _normalize_action(a)]
    except Exception as e:
        log.debug("Ollama arm planner: %s", e)
    return []


'''

if OLD_COSMOS_ARM_EP in agent:
    agent = agent.replace(OLD_COSMOS_ARM_EP, OLLAMA_PLANNER + OLD_COSMOS_ARM_EP)
    print("Added Ollama arm planner ✓")
else:
    print("WARNING: Could not find cosmos-arm endpoint")

# ── 3. Update camera_cosmos_arm to use Ollama fallback planning ───────────────
OLD_PLANNING = '''    # Step 3: Parse action recommendations
    recommendations = cosmos_result.get("action_recommendations", [])
    scene_desc = cosmos_result.get("scene_description", "")
    confidence = cosmos_result.get("confidence", 0)
    
    log.info("Cosmos: %d actions | conf=%.2f | scene=%s",
             len(recommendations), confidence, scene_desc[:60])
    
    # Step 4: Execute on arm (if enabled and arm connected)'''

NEW_PLANNING = '''    # Step 3: Parse action recommendations + use Ollama to improve them
    recommendations = cosmos_result.get("action_recommendations", [])
    scene_desc = cosmos_result.get("scene_description", "")
    confidence = cosmos_result.get("confidence", 0)
    
    log.info("Cosmos: %d actions | conf=%.2f | scene=%s",
             len(recommendations), confidence, scene_desc[:60])
    
    # Use Ollama to get better physical arm actions from scene description
    known_recs = [r for r in recommendations if _normalize_action(r)]
    if not known_recs:
        log.info("No recognized arm actions, asking Ollama to plan...")
        ollama_actions = await _ollama_plan_arm_actions(scene_desc, recommendations)
        if ollama_actions:
            log.info("Ollama planned: %s", ollama_actions)
            recommendations = ollama_actions
        elif not recommendations:
            # Final fallback: safe default sequence if nothing else
            recommendations = ["inspect", "reach"]
    
    # Step 4: Execute on arm (if enabled and arm connected)'''

if OLD_PLANNING in agent:
    agent = agent.replace(OLD_PLANNING, NEW_PLANNING)
    print("Added Ollama fallback planning ✓")
else:
    print("WARNING: Could not find action planning section")

# ── 4. Also improve the Cosmos query for better robot-specific results ─────────
OLD_COSMOS_QUERY = '''    query = body.get("query", "Analyze the scene. What objects are present and what should a robot arm do to interact with them?")'''

NEW_COSMOS_QUERY = '''    query = body.get("query",
        "You are controlling a 6-DOF robot arm with a camera. "
        "Describe what you see and list 2-3 specific physical actions the arm should take. "
        "Focus on: reach, grab, lift, rotate, inspect, pick_up, place, wave. "
        "Be specific and action-oriented.")'''

if OLD_COSMOS_QUERY in agent:
    agent = agent.replace(OLD_COSMOS_QUERY, NEW_COSMOS_QUERY)
    print("Improved Cosmos query ✓")
else:
    print("WARNING: Could not find Cosmos query")

# ── 5. Fix urllib import in agent (needed for Ollama planner) ─────────────────
if "import urllib.request" not in agent:
    agent = "import urllib.request\n" + agent
    print("Added urllib import ✓")
if "import re" not in agent:
    # Add after imports
    idx = agent.find("import json")
    if idx >= 0:
        agent = agent[:idx + len("import json")] + "\nimport re" + agent[idx + len("import json"):]
    print("Added re import ✓")

# Write back
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# Save to overlay
import pathlib
pathlib.Path(OVERLAY_AGENT).write_text(agent, encoding='utf-8')
print("Saved overlay ✓")

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))

# Quick test
print("\nTesting cosmos-arm (analyze only)...")
time.sleep(2)
data = json.dumps({"execute": False}).encode()
req = urllib.request.Request("http://192.168.1.163:8085/camera/cosmos-arm",
                              data=data, headers={"Content-Type": "application/json"})
try:
    resp = json.loads(urllib.request.urlopen(req, timeout=50).read())
    recs = resp.get("action_recommendations", [])
    scene = resp.get("scene_description", "")
    conf = resp.get("confidence", 0)
    print(f"  Scene: {scene[:100]}")
    print(f"  Confidence: {conf:.0%}")
    print(f"  Recommendations: {recs}")
    arm = resp.get("arm", {})
    print(f"  Arm: connected={arm.get('connected')} device={arm.get('device')}")
except Exception as e:
    print(f"  Error: {e}")

sftp.close()
ssh.close()
print("\nDone!")
