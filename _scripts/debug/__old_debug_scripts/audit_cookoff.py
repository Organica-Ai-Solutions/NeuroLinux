import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

NIS = "http://192.168.1.160:8000"

def curl(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

# 1. Cookoff status
print("=== /cookoff/status ===")
r = curl("curl -s --max-time 5 %s/cookoff/status" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 2. Cookoff robot-plan schema (send minimal request to see what it expects)
print("\n=== /cookoff/robot-plan (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' %s/cookoff/robot-plan" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 3. Vision analyze
print("\n=== /vision/analyze (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"query\":\"test\"}' %s/vision/analyze" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 4. Vision generate
print("\n=== /vision/generate (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"prompt\":\"test\"}' %s/vision/generate" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 5. Consciousness embodiment
print("\n=== /v4/consciousness/embodiment (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"action\":\"status\"}' %s/v4/consciousness/embodiment" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 6. Consciousness plan
print("\n=== /v4/consciousness/plan (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"goal\":\"pick up object\"}' %s/v4/consciousness/plan" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 7. GPU status
print("\n=== /system/gpu ===")
r = curl("curl -s --max-time 5 %s/system/gpu" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 8. Reasoning collaborative
print("\n=== /reasoning/collaborative (POST) ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"query\":\"what actions should a robot arm take to pick up a red ball\"}' %s/reasoning/collaborative" % NIS)
try: print(json.dumps(json.loads(r), indent=2)[:600])
except: print(r[:300])

# 9. Check existing cookoff paths from OpenAPI
print("\n=== Cookoff-related paths ===")
r = curl("curl -s --max-time 5 %s/openapi.json" % NIS)
try:
    spec = json.loads(r)
    for p in sorted(spec.get('paths', {}).keys()):
        if 'cookoff' in p.lower() or 'cosmos' in p.lower() or 'video' in p.lower():
            methods = list(spec['paths'][p].keys())
            summary = ""
            for m in methods:
                s = spec['paths'][p][m].get('summary', '')
                if s: summary = s; break
            print("  %s [%s] %s" % (p, ','.join(methods), summary))
except: print("parse error")

ssh.close()
print("\nDone")
