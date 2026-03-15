import paramiko, time, urllib.request, json

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=20, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=20):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

c = connect()

print("=== NIS SERVICE LOGS ===")
print(run(c, "journalctl -u nis-protocol --no-pager -n 30 2>/dev/null | tail -30"))

print("\n=== PORT 8000 ===")
print(run(c, "ss -tlnp | grep 8000 || echo 'nothing on 8000'"))
print(run(c, "ps aux | grep main_pi | grep -v grep"))

print("\n=== START NIS MANUALLY ===")
c.exec_command(f"echo {PI_PASS} | sudo -S systemctl start nis-protocol 2>&1")
time.sleep(5)
print(run(c, "systemctl is-active nis-protocol"))
print(run(c, "ss -tlnp | grep 8000 || echo 'still nothing'"))

c.close()

time.sleep(5)
try:
    r = json.loads(urllib.request.urlopen("http://192.168.1.163:8000/health", timeout=8).read())
    print("NIS :8000:", r.get("status"), "routes:", r.get("routes_loaded"))
except Exception as e:
    print("NIS still down:", e)
