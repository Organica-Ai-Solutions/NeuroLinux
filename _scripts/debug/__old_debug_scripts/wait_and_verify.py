import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print("Waiting 20s for services to fully start...")
time.sleep(20)

print("\n=== Service Status ===")
for svc in ['neurolinux-camera', 'neurolinux-agent']:
    print(f"  {svc}: {sh('systemctl is-active ' + svc)}")

print("\n=== Camera Proxy ===")
for ep in ['/health', '/snapshot', '/stream']:
    r = sh("curl -s -o /dev/null -w '%%{http_code}' --max-time 5 http://127.0.0.1:8009%s" % ep)
    print(f"  8009{ep}: {r}")

print("\n=== Agent Endpoints ===")
r = sh("curl -s --max-time 5 http://127.0.0.1:8085/health")
try:
    d = json.loads(r)
    print(f"  health: v={d.get('version')} skills={d.get('skills_loaded')}")
except:
    print(f"  health: {r[:80]}")

r = sh("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
try:
    d = json.loads(r)
    print(f"  camera/info: available={d.get('available')} type={d.get('type')}")
except:
    print(f"  camera/info: {r[:80]}")

r = sh("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
try:
    d = json.loads(r)
    has = bool(d.get('image_base64'))
    print(f"  snapshot.json: ok={d.get('ok')} has_image={has}")
except:
    print(f"  snapshot.json: {r[:80]}")

r = sh("curl -s --max-time 5 http://127.0.0.1:8085/system")
try:
    d = json.loads(r)
    print(f"  system: nis_reachable={d.get('nis_reachable')} docker={d.get('services',{}).get('docker')}")
except:
    print(f"  system: {r[:80]}")

print("\n=== Recent Camera Logs ===")
r = sh("sudo journalctl -u neurolinux-camera --no-pager -n 8 2>/dev/null")
for l in r.split('\n')[-6:]:
    print(f"  {l[-120:]}")

print("\n=== Recent Agent Logs ===")
r = sh("sudo journalctl -u neurolinux-agent --no-pager -n 6 2>/dev/null")
for l in r.split('\n')[-5:]:
    print(f"  {l[-120:]}")

ssh.close()
print("\nDone")
