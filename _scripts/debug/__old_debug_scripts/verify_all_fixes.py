import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

passed = 0
failed = 0

def check(name, raw, validator):
    global passed, failed
    try:
        d = json.loads(raw)
        ok, detail = validator(d)
    except Exception as e:
        ok, detail = False, f"parse error: {e} | raw: {raw[:60]}"
    icon = "✅" if ok else "❌"
    print(f"  {icon} {name}: {detail}")
    if ok: passed += 1
    else: failed += 1

print("=== System Info Fixes ===")
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/system")
check("NIS reachable field", r, lambda d: (d.get('nis_reachable') is not None, f"nis_reachable={d.get('nis_reachable')} nis_url={d.get('nis_url','')}"))
check("Docker installed field", r, lambda d: ('docker_installed' in d, f"docker_installed={d.get('docker_installed')} docker_svc={d.get('services',{}).get('docker','')}"))
check("Docker not-installed label", r, lambda d: (d.get('services',{}).get('docker')=='not-installed', f"docker={d.get('services',{}).get('docker','')}"))

print("\n=== Camera ===")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
check("Camera available", r, lambda d: (d.get('available')==True, f"available={d.get('available')} type={d.get('type')}"))
r = curl("curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8085/camera/stream")
ok = r.strip() == '200'
print(f"  {'✅' if ok else '❌'} Camera stream HTTP: {r.strip()}")
if ok: passed += 1
else: failed += 1

r = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/snapshot.json")
check("Camera snapshot JSON", r, lambda d: ('image_base64' in d or d.get('ok')==False, f"ok={d.get('ok')} has_img={'image_base64' in d}"))

print("\n=== Cookoff Cosmos Reason (fixed schema) ===")
r = curl("curl -s --max-time 20 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/cosmos/reason", t=22)
check("Cosmos reason (no 422)", r, lambda d: (d.get('error') != 'http_422', f"ok={d.get('ok')} error={d.get('error','')} has_img={'image_b64' in d}"))

print("\n=== Video Capture Stop (timing fix) ===")
curl("curl -s --max-time 5 -X POST -H 'Content-Type: application/json' -d '{\"fps\":2,\"max_frames\":4}' http://127.0.0.1:8085/cookoff/video/capture/start")
time.sleep(3)
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/video/capture/stop")
check("Video capture stop", r, lambda d: (d.get('ok')==True, f"ok={d.get('ok')} frames={d.get('frame_count',0)}"))

print("\n=== NIS Protocol ===")
r = curl("curl -s --max-time 5 http://192.168.1.160:8000/health")
check("NIS health", r, lambda d: (d.get('status')=='healthy', f"status={d.get('status')} v={d.get('version')}"))

r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"task\":\"describe a robot arm scene\"}' http://192.168.1.160:8000/cosmos/reason")
check("NIS cosmos/reason task schema", r, lambda d: ('plan' in d or d.get('status')=='success', f"keys={list(d.keys())[:5]}"))

print("\n=== Full endpoint regression ===")
tests = [
    ("Health", "curl -s --max-time 5 http://127.0.0.1:8085/health", lambda d: d.get('version')=='2.1.0'),
    ("Skills", "curl -s --max-time 5 http://127.0.0.1:8085/skills", lambda d: len(d.get('skills',[]))>0),
    ("xArm status", "curl -s --max-time 5 http://127.0.0.1:8085/xarm/status", lambda d: 'connected' in d),
    ("Cookoff status", "curl -s --max-time 5 http://127.0.0.1:8085/cookoff/status", lambda d: d.get('mode')=='idle'),
    ("Agent history", "curl -s --max-time 5 http://127.0.0.1:8085/cookoff/agent/history", lambda d: 'history' in d),
    ("Live history", "curl -s --max-time 5 http://127.0.0.1:8085/cookoff/live/history", lambda d: 'history' in d),
]
for name, cmd, validator in tests:
    r = curl(cmd)
    check(name, r, lambda d, v=validator: (v(d), str(d)[:60]))
    time.sleep(0.3)

print(f"\n{'='*50}")
print(f"TOTAL: {passed}/{passed+failed} passed, {failed} failures")

ssh.close()
