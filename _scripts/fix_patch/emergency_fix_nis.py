"""Emergency fix: push fixed cosmos_dance.py and restart NIS."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=15, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=20):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

print("[1] Connecting...")
c = connect()
print("  Connected")

# Push fixed cosmos_dance.py
print("[2] Pushing fixed cosmos_dance.py...")
sftp = c.open_sftp()
sftp.put(
    r"C:\Users\DiegoTorres\Desktop\NIS_Protocol\routes\cosmos_dance.py",
    "/opt/nis-protocol/routes/cosmos_dance.py"
)
sz = sftp.stat("/opt/nis-protocol/routes/cosmos_dance.py").st_size
sftp.close()
print(f"  pushed {sz}b")

# Syntax check
out = run(c, "/opt/neurolinux/venv/bin/python3 -m py_compile "
             "/opt/nis-protocol/routes/cosmos_dance.py 2>&1 && echo SYNTAX_OK")
print(f"  syntax: {out}")
if "SYNTAX_OK" not in out:
    print("SYNTAX ERROR — fix before continuing")
    c.close(); exit(1)

# Clear pycache
run(c, "find /opt/nis-protocol -name '*.pyc' -delete 2>/dev/null; true")

# Restart NIS
print("[3] Restarting NIS...")
run(c, f"echo {PI_PASS} | sudo -S systemctl restart nis-protocol 2>/dev/null", t=10)
time.sleep(18)

# Verify
print("[4] Checking NIS status...")
for i in range(8):
    out = run(c, "curl -s http://localhost:8000/health 2>/dev/null", t=8)
    if '"healthy"' in out or '"status"' in out:
        import json
        try:
            d = json.loads(out)
            routes = d.get("routes_loaded", "?")
            print(f"  NIS UP: routes={routes}")
        except:
            print(f"  NIS UP: {out[:80]}")
        break
    else:
        print(f"  [{(i+1)*3}s] NIS still starting...")
        time.sleep(3)

# Check cosmos-dance registered
out = run(c, "curl -s http://localhost:8000/openapi.json 2>/dev/null | "
             "python3 -c \"import json,sys; d=json.load(sys.stdin); "
             "paths=[p for p in d.get('paths',{}) if 'cosmos-dance' in p]; "
             "print('cosmos-dance:', paths[:5])\"", t=10)
print(f"  {out}")

# Check NIS logs for any errors
out = run(c, "journalctl -u nis-protocol -n 20 --no-pager 2>/dev/null | grep -i 'error\\|crash\\|cosmos\\|route' | tail -10")
if out:
    print(f"  logs:\n{out}")

c.close()
print("Done.")
