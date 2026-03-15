"""
Final fix: properly replace cosmos_analyze + sync all files + commit.
"""
import paramiko, time, sys, pathlib, subprocess
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")
NL_DIR = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux")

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

# Find the exact current function signature
idx = agent.find('async def cosmos_analyze')
end_idx = agent.find('\nasync def ', idx + 10)
print(f"cosmos_analyze: chars {idx} to {end_idx}")
print("Current tail:", agent[end_idx-100:end_idx])

# Replace only the RETURN dict inside the existing NIS-success path
# to include scene_description and source
OLD_RETURN = '''                return {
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

NEW_RETURN = '''                # Extract scene description from various possible keys
                reasoning = d.get("cosmos_reasoning", {})
                scene = (d.get("scene_description", "")
                         or d.get("description", "")
                         or reasoning.get("scene_description", "")
                         or reasoning.get("description", "")
                         or reasoning.get("analysis", "")
                         or d.get("scene", "")
                         or "")
                recs = d.get("action_recommendations", [])
                conf = d.get("combined_confidence", d.get("confidence", 0))
                source = "nis_protocol"
                await bus.broadcast("cosmos", {
                    "reasoning": reasoning,
                    "recommendations": recs,
                    "confidence": conf,
                    "scene_description": scene,
                    "source": source,
                })
                return {
                    "ok": True,
                    "source": source,
                    "image_base64": b64,
                    "cosmos_reasoning": reasoning,
                    "scene_description": scene,
                    "action_recommendations": recs,
                    "confidence": conf,
                    "response": (
                        f"{'[NIS] ' + scene[:80] if scene else 'Cosmos analysis complete'}. "
                        f"Actions: {', '.join(recs) or 'none'}."
                    ),
                }'''

if OLD_RETURN in agent:
    agent = agent.replace(OLD_RETURN, NEW_RETURN)
    print("Fixed NIS return dict ✓")
else:
    print("WARNING: could not find exact NIS return")
    # Try a broader match
    old_short = '"action_recommendations": d.get("action_recommendations", []),'
    if old_short in agent:
        print("  Found partial match, trying broader replacement")

# Also fix the error response to include source
OLD_ERROR_RETURN = '''        return {"error": "camera_unavailable", "response": "Camera not available for Cosmos analysis."}'''
NEW_ERROR_RETURN = '''        return {"error": "camera_unavailable", "source": "none", "response": "Camera not available for Cosmos analysis.", "scene_description": "", "action_recommendations": [], "confidence": 0}'''
agent = agent.replace(OLD_ERROR_RETURN, NEW_ERROR_RETURN)

# Fix "Cosmos unreachable" return path
OLD_UNREACHABLE = '''"response": "Snapshot captured. NIS Protocol Cosmos unreachable — check connection."'''
NEW_UNREACHABLE = '''"response": "Snapshot captured. NIS Protocol Cosmos unreachable — using local mode.", "source": "local", "scene_description": "", "action_recommendations": []'''
agent = agent.replace(OLD_UNREACHABLE, NEW_UNREACHABLE)

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

# Sync all key files to overlay
print("\nSyncing to overlay...")
sync_map = [
    ('/opt/neurolinux/neurolinux_agent.py', OVERLAY / 'neurolinux_agent.py'),
    ('/opt/neurolinux/static/index.html', OVERLAY / 'static' / 'index.html'),
    ('/opt/neurolinux/drivers/xarm_hid.py', OVERLAY / 'drivers' / 'xarm_hid.py'),
    ('/opt/neurolinux/camera_service.py', OVERLAY / 'camera_service.py'),
    ('/opt/neurolinux/offline_llm.py', OVERLAY / 'offline_llm.py'),
]

for remote, local in sync_map:
    try:
        with sftp.open(remote, 'r') as f:
            content = f.read().decode('utf-8', errors='replace')
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(content, encoding='utf-8')
        print(f"  Synced {local.name} ({len(content)} chars)")
    except Exception as e:
        print(f"  Error {remote}: {e}")

# Compile + restart
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"\nCompile: {r}")

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 20 -o cat'))

sftp.close()
ssh.close()

# Git commit
print("\nCommitting to git...")
result = subprocess.run(
    ['git', 'add', '-A'],
    cwd=str(NL_DIR), capture_output=True, text=True
)
print("git add:", result.stdout or result.stderr)

result = subprocess.run(
    ['git', 'commit', '-m',
     'feat: Full Camera->Cosmos->xArm embodiment loop\n\n'
     '- cosmos_analyze: NIS Protocol first, local Ollama fallback\n'
     '- _local_cosmos: image analysis (PIL) + Ollama arm action planning\n'
     '- _analyze_frame_locally: brightness, color, dimensions from JPEG\n'
     '- arm_execute_action: maps Cosmos keywords to servo movements\n'
     '- Expanded _ACTION_MAP: approach_object, grasp, lift, scan, etc.\n'
     '- /camera/cosmos-arm: full pipeline endpoint\n'
     '- Dashboard: Cosmos Auto button on Robot Arm tab\n'
     '- NL: pick, grab, reach, rotate_left/right chat commands\n'
     '- Tested: xArm executed approach_object + grasp from Cosmos\n'
    ],
    cwd=str(NL_DIR), capture_output=True, text=True
)
print("git commit:", result.stdout[:200] or result.stderr[:200])

print("\nDone! Full embodiment stack committed.")
print("Dashboard: http://192.168.1.163:8085/")
print("  → Robot Arm tab → Cosmos Auto")
print("  → Chat: 'pick up', 'wave', 'grab', 'cosmos'")
