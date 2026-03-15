import paramiko, json, time

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)

def get(path):
    _, out, _ = ssh.exec_command(f'curl -s http://localhost:8085{path}')
    return out.read().decode().strip()

def post(path, body):
    _, out, _ = ssh.exec_command(
        f"curl -s -X POST http://localhost:8085{path} "
        f"-H 'Content-Type: application/json' -d '{body}'"
    )
    return out.read().decode().strip()

print("=== /health ===")
h = json.loads(get('/health'))
print(f"  version: {h.get('version')}  xarm: {h.get('xarm')}  skills: {h.get('skills_loaded')}")

print("\n=== /system ===")
s = json.loads(get('/system'))
print(f"  docker_version: {s.get('docker_version','MISSING')}")
print(f"  nis_reachable:  {s.get('nis_reachable','MISSING')}")
print(f"  disk:           {s.get('disk','MISSING')}")
print(f"  uptime:         {s.get('uptime','MISSING')}")
print(f"  hostname:       {s.get('hostname','MISSING')}")
print(f"  ip:             {s.get('ip','MISSING')}")

print("\n=== /system/nis/probe ===")
n = json.loads(get('/system/nis/probe'))
print(f"  reachable: {n.get('reachable')}  version: {n.get('version')}  total_routes: {n.get('total_routes')}  error: {n.get('error','')}")

print("\n=== /system/logs (5 lines) ===")
l = json.loads(get('/system/logs?service=neurolinux-agent&lines=5'))
print(f"  count: {l.get('count')}  sample: {l['lines'][0]['line'][:80] if l.get('lines') else 'none'}")

print("\n=== /system/service/start (docker status) ===")
r = json.loads(post('/system/service/start', '{"service":"docker","action":"status"}'))
print(f"  ok: {r.get('ok')}  status: {r.get('status')}  output: {r.get('output','')[:60]}")

ssh.close()
print("\nAll checks done.")
