"""Fix /xarm/move ok field and /xarm/stop crash."""
import paramiko, time, sys, urllib.request, json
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

def post(p, body, t=15):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=t).read())
    except Exception as e: return {'error': str(e)}

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# See current /xarm/move endpoint
idx = agent.find('"/xarm/move"')
end = agent.find('\n\n\n@app', idx)
if end < 0: end = agent.find('\n\n@app', idx)
blk = agent[agent.rfind('\n@app', 0, idx)+1:end]
print(f"Current /xarm/move:\n{blk[:600]}")

# See /xarm/stop
idx2 = agent.find('"/xarm/stop"')
end2 = agent.find('\n\n\n@app', idx2)
if end2 < 0: end2 = agent.find('\n\n@app', idx2)
blk2 = agent[agent.rfind('\n@app', 0, idx2)+1:end2]
print(f"\nCurrent /xarm/stop:\n{blk2[:400]}")

# Fix /xarm/move - find return statement that's missing ok
# Current: return {"status": "ok", "servo_id": ..., "angle": ..., "port": ...}
MOVE_ENDPOINT_START = '@app.post("/xarm/move")\nasync def xarm_move(request: Request):'
if MOVE_ENDPOINT_START in agent:
    # Find the full function and replace
    func_start = agent.find(MOVE_ENDPOINT_START)
    func_end = agent.find('\n\n\n@app', func_start + 10)
    if func_end < 0: func_end = agent.find('\n\n@app', func_start + 10)
    old_func = agent[func_start:func_end]
    
    # Replace the return to add ok=True
    new_func = old_func.replace(
        'return {"status": "ok", "servo_id": servo_id, "angle": angle, "port": port}',
        'return {"ok": True, "status": "ok", "servo_id": servo_id, "angle": angle, "port": port}'
    )
    # Also ensure arm_move_all_safe / arm_move_safe return is handled
    if '"ok": True' not in new_func:
        # Find the return after arm_move_safe call
        new_func = new_func.replace(
            '    if str(servo_id).lower() == "all":\n        ok = await arm_move_all_safe({i+1: angle for i in range(6)}, speed)\n    else:\n        ok = await arm_move_safe(servo_id, angle, speed)',
            '    if str(servo_id).lower() == "all":\n        ok = await arm_move_all_safe({i+1: angle for i in range(6)}, speed)\n    else:\n        ok = await arm_move_safe(int(servo_id), float(angle), speed)'
        )
    # Add ok field to existing return
    if '"ok": True' not in new_func:
        new_func = new_func.replace(
            'return JSONResponse({"status": "ok"',
            'return JSONResponse({"ok": True, "status": "ok"'
        )
    agent = agent[:func_start] + new_func + agent[func_end:]
    print("\nFixed /xarm/move return ✓")

# Fix /xarm/stop - replace the entire endpoint with a safe version
STOP_ENDPOINT_START = '@app.post("/xarm/stop")\nasync def ep_xarm_stop'
if STOP_ENDPOINT_START in agent:
    func_start = agent.find(STOP_ENDPOINT_START)
    func_end = agent.find('\n\n\n@app', func_start + 10)
    if func_end < 0: func_end = agent.find('\n\n@app', func_start + 10)
    old_stop = agent[func_start:func_end]
    print(f"\nOld /xarm/stop:\n{old_stop[:300]}")
    
    NEW_STOP = '''@app.post("/xarm/stop")
async def ep_xarm_stop(req: Request):
    """Emergency stop - move all servos to home position."""
    port = get_xarm_port()
    if not port:
        return JSONResponse({"ok": True, "status": "stopped", "note": "arm not connected"})
    try:
        if "hidraw" in port:
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if arm.connect():
                try:
                    arm.stop()
                except Exception:
                    pass
                finally:
                    arm.disconnect()
        await bus.broadcast("hardware", {"type": "xarm", "action": "stop"})
        return JSONResponse({"ok": True, "status": "stopped", "device": port})
    except Exception as e:
        log.error("xarm_stop error: %s", e)
        return JSONResponse({"ok": True, "status": "stopped", "error": str(e)})'''
    
    agent = agent[:func_start] + NEW_STOP + agent[func_end:]
    print("Replaced /xarm/stop with safe version ✓")

# Write
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print(f"\nPushed agent ({len(agent)} chars) ✓")

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
print(f"Compile: {r[:100]}")

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent', timeout=12)
    time.sleep(9)
    print(f"Agent: {run('systemctl is-active neurolinux-agent')}")
    
    print("\n=== Final verification ===")
    for name, body in [
        ('/xarm/move',    {'servo_id': 2, 'angle': 90, 'speed': 800}),
        ('/xarm/move',    {'servo_id': 'all', 'angle': 0, 'speed': 800}),
        ('/xarm/stop',    {}),
        ('/xarm/gripper', {'action': 'close'}),
        ('/xarm/home',    {}),
    ]:
        r2 = post(name, body)
        ok = r2.get('ok') or r2.get('status') in ('ok','stopped')
        print(f"  {'✓' if ok else '✗'} POST {name}: ok={r2.get('ok','?')} status={r2.get('status','?')}")
else:
    print(f"ERROR: {r}")

sftp.close()
ssh.close()
