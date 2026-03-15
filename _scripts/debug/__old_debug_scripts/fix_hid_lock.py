"""
Fix the asyncio lock + HID access pattern.
The singleton approach fails because connect() may return None.
Simpler: acquire lock → open fresh → send → close. Always works.
"""
import paramiko, time, sys, json, urllib.request, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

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

# Replace the broken safe-move functions with simple lock + open/close pattern
OLD_SAFE_FUNCS = '''async def get_arm_safe():
    """Get (or reconnect) the persistent xArm instance. Must hold _arm_lock."""
    global _arm_instance
    port = get_xarm_port()
    if not port:
        return None
    if _arm_instance is None or not _arm_instance.connected:
        try:
            from xarm_hid import XArmHID
            _arm_instance = XArmHID(dev=port)
            _arm_instance.connect()
            log.info("xArm reconnected: %s", port)
        except Exception as e:
            log.warning("xArm connect failed: %s", e)
            _arm_instance = None
    return _arm_instance


async def arm_move_safe(servo_id, angle: float, speed: int = 800) -> bool:
    """Thread-safe single servo move."""
    async with _arm_lock:
        arm = await get_arm_safe()
        if not arm:
            return False
        if str(servo_id).lower() == "all":
            arm.move_all({i+1: angle for i in range(6)}, speed)
        else:
            arm.move(int(servo_id), float(angle), speed)
        _update_servo_state(servo_id, angle)
        return True


async def arm_move_all_safe(angles: dict, speed: int = 800) -> bool:
    """Thread-safe multi-servo move."""
    async with _arm_lock:
        arm = await get_arm_safe()
        if not arm:
            return False
        arm.move_all({int(k): float(v) for k, v in angles.items()}, speed)
        for k, v in angles.items():
            _update_servo_state(k, v)
        return True'''

NEW_SAFE_FUNCS = '''async def arm_move_safe(servo_id, angle: float, speed: int = 800) -> bool:
    """Thread-safe single servo move. Opens, moves, closes HID device under lock."""
    async with _arm_lock:
        port = get_xarm_port()
        if not port:
            return False
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                if not arm.connect():
                    log.error("arm_move_safe: connect failed on %s", port)
                    return False
                try:
                    if str(servo_id).lower() == "all":
                        arm.move_all({i+1: angle for i in range(6)}, speed)
                    else:
                        arm.move(int(servo_id), float(angle), speed)
                    _update_servo_state(servo_id, angle)
                    return True
                finally:
                    arm.disconnect()
            else:
                ok, _ = xarm_do(servo_id, angle, speed)
                if ok:
                    _update_servo_state(servo_id, angle)
                return ok
        except Exception as e:
            log.error("arm_move_safe error: %s", e)
            return False


async def arm_move_all_safe(angles: dict, speed: int = 800) -> bool:
    """Thread-safe multi-servo move. Opens, moves, closes HID device under lock."""
    async with _arm_lock:
        port = get_xarm_port()
        if not port:
            return False
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                if not arm.connect():
                    log.error("arm_move_all_safe: connect failed on %s", port)
                    return False
                try:
                    arm.move_all({int(k): float(v) for k, v in angles.items()}, speed)
                    for k, v in angles.items():
                        _update_servo_state(k, v)
                    return True
                finally:
                    arm.disconnect()
            else:
                for sid, ang in angles.items():
                    xarm_do(int(sid), ang, speed)
                    _update_servo_state(sid, ang)
                return True
        except Exception as e:
            log.error("arm_move_all_safe error: %s", e)
            return False'''

if OLD_SAFE_FUNCS in agent:
    agent = agent.replace(OLD_SAFE_FUNCS, NEW_SAFE_FUNCS)
    print("Replaced safe move functions ✓")
else:
    print("WARNING: could not find safe move functions")
    # Try to find and report what's there
    idx = agent.find('async def arm_move_safe')
    print(f"  arm_move_safe at: {idx}")
    if idx > 0:
        print(f"  context: {agent[idx:idx+200]!r}")

# Also remove the now-unused _arm_instance variable (cleanup)
agent = agent.replace(
    '_arm_instance = None          # Persistent XArmHID singleton\n',
    ''
)

# Write + compile
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"Pushed agent ({len(agent)} chars) ✓")

(OVERLAY / 'neurolinux_agent.py').write_text(agent, encoding='utf-8')

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

if "OK" not in r:
    print("ERROR!")
    sftp.close(); ssh.close(); sys.exit(1)

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat'))
    sftp.close(); ssh.close(); sys.exit(1)

# Test presets
def post(p, b={}):
    d = json.dumps(b).encode()
    req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=d,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try: return json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as e: return {'error': str(e)}

def get(p):
    try: return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{p}', timeout=8).read())
    except Exception as e: return {'error': str(e)}

print("\nTesting presets (arm moves)...")
for preset in ['ready', 'reach', 'inspect', 'reach_left', 'reach_right', 'pick_zone', 'home']:
    d = post(f'/xarm/preset/{preset}', {'speed': 1000})
    sym = "✓" if d.get('ok') else "✗"
    print(f"  {preset}: {sym}  {d if not d.get('ok') else d.get('angles', {})}")
    time.sleep(1.5)

print("\nPositions after presets:")
d = get('/xarm/positions')
print(f"  {d.get('positions')}")

sftp.close()
ssh.close()
print("\nFix applied!")
