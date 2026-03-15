#!/usr/bin/env python3
"""
NeuroLinux Pi — Full System Test
Run: python test_all_pi.py
"""
import paramiko, json, time, sys

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'
BASE = 'http://localhost:8085'
CAM  = 'http://localhost:8009'

PASS_SYM = '✅'
FAIL_SYM = '❌'
WARN_SYM = '⚠️ '

results = []

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)
print(f"Connected to {PI}\n{'='*55}")

def run(cmd, timeout=15):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    out.channel.recv_exit_status()
    return (out.read().decode().strip() + '\n' + err.read().decode().strip()).strip()

def check(name, ok, detail=''):
    sym = PASS_SYM if ok else FAIL_SYM
    results.append((name, ok, detail))
    print(f"  {sym}  {name}: {detail}")

def curl_json(path, method='GET', body=None, timeout=10, base=BASE):
    if method == 'POST':
        cmd = f"curl -s --max-time {timeout} -X POST {base}{path} -H 'Content-Type: application/json' -d '{json.dumps(body)}' 2>/dev/null"
    else:
        cmd = f"curl -s --max-time {timeout} {base}{path} 2>/dev/null"
    raw = run(cmd, timeout=timeout+5)
    try:
        return json.loads(raw), raw
    except Exception:
        return None, raw

# ── 1. Services ──────────────────────────────────────────────────────────────
print("\n── SERVICES ──")
for svc in ['neurolinux-agent', 'neurolinux-camera', 'redis-server', 'ollama']:
    st = run(f'systemctl is-active {svc}')
    check(svc, st == 'active', st)

# ── 2. Ports ─────────────────────────────────────────────────────────────────
print("\n── PORTS ──")
for port, name in [(8085, 'agent'), (8009, 'camera')]:
    listening = run(f'ss -tlnp | grep :{port} | wc -l')
    check(f'port {port} ({name})', listening != '0', 'listening' if listening != '0' else 'NOT LISTENING')

# ── 3. Agent health ──────────────────────────────────────────────────────────
print("\n── AGENT HEALTH ──")
d, raw = curl_json('/health')
check('/health', d is not None, d.get('status','?') if d else raw[:80])

# ── 4. System info (NIS, Redis, CAN) ────────────────────────────────────────
print("\n── SYSTEM INFO ──")
d, raw = curl_json('/system')
if d:
    check('NIS reachable',   d.get('nis_reachable', False),  str(d.get('nis_url','')))
    check('Redis available', d.get('redis',{}).get('available', False), '')
    check('CAN bus loaded',  d.get('can_bus',{}).get('available', False),
          d.get('can_bus',{}).get('interface','none'))
    check('xArm detected',   d.get('xarm',{}).get('detected', False),
          d.get('xarm',{}).get('port','not connected'))
    check('Camera detected', d.get('camera',{}).get('detected', False),
          d.get('camera',{}).get('type','none'))
    check('Offline LLM',     d.get('offline_llm',{}).get('model_ready', False),
          d.get('offline_llm',{}).get('model','?'))
    check('Docker',          d.get('services',{}).get('docker','?') != 'not-installed',
          d.get('services',{}).get('docker','?'))
else:
    check('system endpoint', False, raw[:100])

# ── 5. AI Chat via NIS ───────────────────────────────────────────────────────
print("\n── AI CHAT ──")
d, raw = curl_json('/agent/chat', 'POST', {'message': 'hello what can you do'}, timeout=15)
if d:
    resp = d.get('response','')
    check('chat response',  bool(resp), resp[:100])
    check('chat action',    bool(d.get('action')), d.get('action','?'))
    check('chat source',    True, d.get('skill', d.get('source','?')))
else:
    check('chat endpoint', False, raw[:100])

# ── 6. xArm open claw ───────────────────────────────────────────────────────
print("\n── XARM AGENTIC COMMANDS ──")
d, raw = curl_json('/agent/chat', 'POST', {'message': 'open claw'}, timeout=10)
if d:
    check('open claw', d.get('ok', False) or 'grip' in d.get('action',''), d.get('response','')[:80])
else:
    check('open claw', False, raw[:80])

d, raw = curl_json('/agent/chat', 'POST', {'message': 'wave'}, timeout=10)
if d:
    check('wave', d.get('ok', False), d.get('response','')[:80])
else:
    check('wave', False, raw[:80])

# ── 7. Camera snapshot ───────────────────────────────────────────────────────
print("\n── CAMERA ──")
d, raw = curl_json('/health', base=CAM)
check('camera /health', d is not None, d.get('camera_backend','?') if d else raw[:80])

snap = run(f'curl -s --max-time 8 {CAM}/snapshot 2>/dev/null | wc -c')
snap_bytes = int(snap.strip()) if snap.strip().isdigit() else 0
if snap_bytes < 1000:
    time.sleep(3)
    snap = run(f'curl -s --max-time 8 {CAM}/snapshot 2>/dev/null | wc -c')
    snap_bytes = int(snap.strip()) if snap.strip().isdigit() else 0
check('camera snapshot', snap_bytes > 1000, f'{snap_bytes} bytes')

# ── 8. NIS Protocol direct ───────────────────────────────────────────────────
print("\n── NIS PROTOCOL ──")
d, raw = curl_json('/system/nis/probe')
if d:
    check('NIS probe',   d.get('healthy', False), d.get('version','?'))
    routes = d.get('routes', [])
    check('NIS routes',  len(routes) > 0, f'{len(routes)} routes')
else:
    check('NIS probe', False, raw[:80])

# ── 9. Cookoff status ────────────────────────────────────────────────────────
print("\n── COSMOS COOKOFF ──")
d, raw = curl_json('/cookoff/status')
if d:
    check('cookoff status', True, f"phase={d.get('phase','?')} running={d.get('agent_running',False)}")
    check('cookoff nis_url', bool(d.get('nis_url')), d.get('nis_url','missing'))
else:
    check('cookoff status', False, raw[:80])

# ── 10. CAN bus ──────────────────────────────────────────────────────────────
print("\n── CAN BUS ──")
vcan = run('ip link show vcan0 2>/dev/null | head -1 || echo missing')
check('vcan0 interface', 'vcan0' in vcan, vcan[:60])
candump = run('which candump 2>/dev/null || echo missing')
check('candump tool', 'missing' not in candump, candump)

# ── Summary ──────────────────────────────────────────────────────────────────
ssh.close()
passed = sum(1 for _, ok, _ in results if ok)
total  = len(results)
print(f"\n{'='*55}")
print(f"RESULTS: {passed}/{total} passed")
failed = [(n, d) for n, ok, d in results if not ok]
if failed:
    print("\nFailed:")
    for n, d in failed:
        print(f"  {FAIL_SYM}  {n}: {d}")
else:
    print("All tests passed! 🎉")
