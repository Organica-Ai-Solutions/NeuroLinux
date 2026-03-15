"""
Find and add /xarm/status, /xarm/home, /xarm/stop endpoints.
"""
import paramiko, time, sys, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=20):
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

# Find all @app. endpoints
endpoints = re.findall(r'@app\.\w+\("(/[^"]+)"', agent)
print("Existing endpoints:", endpoints)

# Find gripper or move endpoint to insert after
insert_after = None
for ep in ['"/xarm/gripper"', '"/xarm/move"', '"/xarm/sequence"', '"/camera/info"', '"/offline/chat"']:
    if ep in agent:
        insert_after = ep
        print(f"Will insert after {ep}")
        break

if not insert_after:
    print("Fallback: insert before startup event")
    insert_after = None

NEW_ENDPOINTS = '''
@app.get("/xarm/status")
async def ep_xarm_status():
    """Return xArm connection status."""
    port = get_xarm_port()
    if port and "hidraw" in port:
        return JSONResponse({"connected": True, "device": port, "interface": "USB HID",
                "model": "Hiwonder xArm 1.6", "vid": "0x0483", "pid": "0x5750"})
    elif port:
        return JSONResponse({"connected": True, "device": port, "interface": "serial"})
    return JSONResponse({"connected": False, "device": None})


@app.post("/xarm/home")
async def ep_xarm_home(req: Request):
    """Move arm to home position."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"status": "error", "message": "xArm not found"})
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            arm.connect(); arm.home(1200); arm.disconnect()
        else:
            ok, msg = xarm_do("all", 0, 800)
            if not ok:
                return JSONResponse({"status": "error", "message": msg})
        await bus.broadcast("hardware", {"type": "xarm", "action": "home", "device": port})
        return JSONResponse({"status": "ok", "device": port})
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)})


@app.post("/xarm/stop")
async def ep_xarm_stop(req: Request):
    """Stop all servos."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"status": "error", "message": "xArm not found"})
    try:
        if "hidraw" in port:
            import os as _os
            fd = _os.open(port, _os.O_RDWR | _os.O_NONBLOCK)
            for sid in range(1, 7):
                cmd = bytes([0x55, 0x55, sid, 3, 0x09])
                ck = (~sum(cmd[2:])) & 0xFF
                pkt = cmd + bytes([ck]) + bytes(58)
                _os.write(fd, pkt)
            _os.close(fd)
        await bus.broadcast("hardware", {"type": "xarm", "action": "stop"})
        return JSONResponse({"status": "ok"})
    except Exception as e:
        return JSONResponse({"status": "error", "message": str(e)})

'''

if insert_after:
    # Find the endpoint block and insert after it
    idx_ep = agent.find(f'@app.')
    # Find the specific endpoint
    idx_target = agent.find(insert_after)
    # Find the next @app. after it
    idx_next = agent.find('\n\n\n@app.', idx_target)
    if idx_next < 0:
        idx_next = agent.find('\n\n@app.', idx_target)
    if idx_next < 0:
        idx_next = agent.find('\n@app.', idx_target + 20)

    if idx_next > 0:
        agent = agent[:idx_next] + '\n' + NEW_ENDPOINTS + agent[idx_next:]
        print(f"Inserted after position {idx_target} (before pos {idx_next}) ✓")
    else:
        print("Could not find insertion point after endpoint")
        # Fallback: insert before app startup
        idx_startup = agent.find('@app.on_event("startup")')
        if idx_startup < 0:
            idx_startup = agent.find('if __name__ == "__main__"')
        if idx_startup > 0:
            agent = agent[:idx_startup] + NEW_ENDPOINTS + '\n' + agent[idx_startup:]
            print(f"Inserted before startup at {idx_startup} ✓")
else:
    idx_startup = agent.find('@app.on_event("startup")')
    if idx_startup < 0:
        idx_startup = agent.find('if __name__ == "__main__"')
    agent = agent[:idx_startup] + NEW_ENDPOINTS + '\n' + agent[idx_startup:]
    print(f"Inserted before startup ✓")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)

# Compile
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r}")

run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")
if status != 'active':
    print(run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat'))

# Test
import urllib.request, json
def get(path):
    try:
        return json.loads(urllib.request.urlopen(f'http://192.168.1.163:8085{path}', timeout=8).read())
    except Exception as e:
        return {'error': str(e)}

def post(path, body={}):
    data = json.dumps(body).encode()
    req = urllib.request.Request(f'http://192.168.1.163:8085{path}', data=data,
                                  headers={'Content-Type':'application/json'}, method='POST')
    try:
        return json.loads(urllib.request.urlopen(req, timeout=10).read())
    except Exception as e:
        return {'error': str(e)}

print(f"\n/xarm/status: {get('/xarm/status')}")
print(f"/xarm/home: {post('/xarm/home')}")
print(f"/xarm/stop: {post('/xarm/stop')}")

sftp.close()
ssh.close()
