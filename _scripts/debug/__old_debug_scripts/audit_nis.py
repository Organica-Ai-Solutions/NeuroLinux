import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

# Probe NIS Protocol server endpoints
endpoints = [
    '/health', '/docs', '/openapi.json',
    '/cookoff/robot-plan', '/cosmos/status',
    '/cosmos/analyze', '/cosmos/generate',
    '/cosmos/transfer', '/cosmos/reason',
    '/video/status', '/video/generate',
    '/chat/simple', '/chat/fixed',
]
print("=== NIS Protocol Endpoint Probe ===")
for ep in endpoints:
    cmd = "curl -s -o /dev/null -w '%%{http_code}' --max-time 3 http://192.168.1.160:8000%s" % ep
    stdin, stdout, stderr = ssh.exec_command(cmd)
    stdout.channel.settimeout(6)
    code = stdout.read().decode().strip()
    print("  %s -> %s" % (ep, code))

# Get OpenAPI spec
print("\n=== OpenAPI Spec ===")
cmd2 = "curl -s --max-time 5 http://192.168.1.160:8000/openapi.json"
stdin, stdout, stderr = ssh.exec_command(cmd2)
stdout.channel.settimeout(8)
raw = stdout.read().decode()
if raw.strip():
    try:
        spec = json.loads(raw)
        paths = list(spec.get('paths', {}).keys())
        print("NIS API has %d paths:" % len(paths))
        for p in sorted(paths):
            methods = list(spec['paths'][p].keys())
            summary = ""
            for m in methods:
                s = spec['paths'][p][m].get('summary', '')
                if s:
                    summary = s
                    break
            print("  %s [%s] %s" % (p, ','.join(methods), summary))
    except Exception as e:
        print("OpenAPI parse failed: %s" % e)
        print("Raw[:300]:", raw[:300])
else:
    print("No OpenAPI spec available")

# Check /health details
print("\n=== NIS Health ===")
cmd3 = "curl -s --max-time 5 http://192.168.1.160:8000/health"
stdin, stdout, stderr = ssh.exec_command(cmd3)
stdout.channel.settimeout(8)
raw = stdout.read().decode()
if raw.strip():
    try:
        d = json.loads(raw)
        print(json.dumps(d, indent=2)[:500])
    except:
        print(raw[:300])

ssh.close()
print("\nDone")
