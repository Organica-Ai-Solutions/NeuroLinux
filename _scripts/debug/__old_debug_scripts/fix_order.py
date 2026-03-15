"""
Fix handle_chat keyword ordering:
- Move "offline:" prefix check to VERY TOP of handle_chat
- Strip "offline:" from message before routing to Ollama
"""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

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
    content = f.read().decode('utf-8', errors='replace')

# Find the start of handle_chat body (after the def line)
CHAT_DEF = "async def handle_chat(message: str, session_id: str"
idx_def = content.find(CHAT_DEF)
# Find where the body starts (after the first line with "ml = message.lower()")
idx_ml = content.find("    ml = message.lower()", idx_def)
idx_ml_end = content.find("\n", idx_ml) + 1

print(f"handle_chat starts at char {idx_def}, ml= at {idx_ml}")

# Insert offline prefix handler right after ml = message.lower().strip()
OFFLINE_PREFIX_HANDLER = '''
    # ── Explicit offline prefix: "offline: <question>" ──────────────────────
    if ml.startswith("offline:") or ml.startswith("offline "):
        _q = message.split(":", 1)[-1].strip() if ":" in message else message[7:].strip()
        if not _q:
            _q = message
        if OFFLINE_LLM_OK:
            _oresp = await offline_chat(_q)
            if _oresp:
                return {
                    "response": _oresp,
                    "action": "offline_llm",
                    "skill": "nis-protocol",
                    "source": "ollama+kb",
                }
        return {
            "response": "Offline LLM not ready. Try 'offline status' for details.",
            "action": "offline_status",
        }

'''

# Insert after the ml= line
new_content = content[:idx_ml_end] + OFFLINE_PREFIX_HANDLER + content[idx_ml_end:]

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(new_content)
print("Pushed: offline prefix handler added at top of handle_chat")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo COMPILE_OK', timeout=15)
print(f"Compile: {r[:80]}")

if 'COMPILE_OK' not in r:
    print("ERROR:", r)
    ssh.close()
    exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
print("Agent:", run('systemctl is-active neurolinux-agent'))

# Also pull the final file to overlay
time.sleep(2)
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    final_content = f.read()

import pathlib
overlay = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux\neurolinux_agent.py")
overlay.write_bytes(final_content)
print("Synced overlay agent.py")

# Final test
print("\n=== Final Tests ===")
tests = [
    ("System status", "status"),
    ("Ollama AI", "what is forward kinematics in robotics"),
    ("Offline prefix", "offline: how do I grip an object with the xarm"),
    ("Camera snapshot", "take a snapshot"),
    ("Cosmos vision", "what do you see through the camera"),
    ("xArm info", "what can the gripper do"),
]

for label, msg in tests:
    r = run(
        'curl -s --max-time 35 http://127.0.0.1:8085/agent/chat -X POST '
        '-H "Content-Type: application/json" '
        f'-d \'{{"message":"{msg}","session":"final"}}\' 2>/dev/null',
        timeout=40
    )
    try:
        d = json.loads(r)
        action = d.get('action','?')
        resp = d.get('response','')[:110]
        has_img = bool(d.get('image_base64'))
        img_str = f" [IMAGE:{len(d.get('image_base64',''))//1024}KB]" if has_img else ""
        print(f"\n  [{label}]")
        print(f"  action={action}{img_str} | {resp}")
    except Exception:
        print(f"\n  [{label}] error: {r[:80]}")

sftp.close()
ssh.close()
print("\nAll done!")
