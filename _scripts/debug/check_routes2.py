import paramiko, json
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, allow_agent=False, look_for_keys=False)
sftp = c.open_sftp()
with sftp.open("/tmp/check_routes.py","w") as f:
    f.write("""
import urllib.request, json
r = urllib.request.urlopen("http://localhost:8000/openapi.json", timeout=10)
d = json.loads(r.read())
paths = sorted(d['paths'].keys())
health_paths = [p for p in paths if 'health' in p]
print("health paths:", health_paths)

# Also check which handler serves /health
r2 = urllib.request.urlopen("http://localhost:8000/health", timeout=5)
h = json.loads(r2.read())
print("provider:", h.get("provider"))
print("real_ai:", h.get("real_ai"))
print("llm:", h.get("llm"))
print("routes_loaded:", h.get("routes_loaded"))
print("service:", h.get("service"))
""")
sftp.close()
_, o, _ = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/check_routes.py", timeout=15)
print(o.read().decode())
c.close()
