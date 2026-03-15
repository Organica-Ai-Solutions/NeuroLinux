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

print("=== /cookoff/status ===")
s = json.loads(get('/cookoff/status'))
print(f"  mode:          {s.get('mode')}")
print(f"  last_source:   {s.get('last_source','MISSING')}")
print(f"  nis_url:       {s.get('nis_url','MISSING')}")
print(f"  rate_limited:  {s.get('rate_limited','MISSING')}")
print(f"  agent_plan:    {s.get('agent_plan')}")
print(f"  errors:        {s.get('errors')}")
print(f"  total_frames:  {s.get('total_frames_analyzed')}")

print("\n=== /system/nis/probe (cookoff_routes format) ===")
n = json.loads(get('/system/nis/probe'))
print(f"  reachable:     {n.get('reachable')}")
print(f"  total_routes:  {n.get('total_routes')}")
routes = n.get('cookoff_routes', [])
print(f"  cookoff_routes ({len(routes)} found):")
for r in routes[:5]:
    if isinstance(r, dict):
        print(f"    [{r.get('method','?')}] {r.get('path','?')}")
    else:
        print(f"    [GET] {r}")

print("\n=== /cookoff/cosmos/reason (single shot) ===")
_, out, _ = ssh.exec_command("curl -s -X POST http://localhost:8085/cookoff/cosmos/reason -H 'Content-Type: application/json' -d '{}'")
r = out.read().decode().strip()
try:
    d = json.loads(r)
    print(f"  ok:     {d.get('ok')}")
    print(f"  source: {d.get('source','?')}")
    print(f"  scene:  {str(d.get('scene_description',''))[:80]}")
    print(f"  error:  {d.get('error','none')}")
except:
    print(f"  raw: {r[:200]}")

ssh.close()
print("\nCookoff checks done.")
