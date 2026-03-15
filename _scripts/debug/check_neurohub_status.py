#!/usr/bin/env python3
"""Check neurohub-ui status and logs after chunk patch."""
import paramiko, time

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=20,
          allow_agent=False, look_for_keys=False)

def run(cmd, timeout=30):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return (o.read() + e.read()).decode(errors="replace").strip()

def sudo(cmd, timeout=30):
    si, so, se = c.exec_command(f"sudo -S bash -c {repr(cmd)}", timeout=timeout)
    si.write(PASS + "\n"); si.flush()
    out = so.read().decode(errors="replace").strip()
    err = se.read().decode(errors="replace").strip()
    return (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()

print("[1] neurohub-ui status:")
print(run("systemctl status neurohub-ui --no-pager 2>/dev/null | head -20"))

print("\n[2] neurohub-ui logs (last 30):")
print(run("journalctl -u neurohub-ui -n 30 --no-pager --output=short 2>/dev/null"))

print("\n[3] Port 3000:")
print(run("ss -tlnp 2>/dev/null | grep ':3000' || echo 'NOT UP'"))

print("\n[4] Chunk that was patched (check for syntax):")
print(run("head -c 500 /opt/neurolinux/neurohub-ui/.next/server/chunks/ssr/_4b56d903._.js 2>/dev/null | cat"))

# Try restarting
print("\n[5] Restarting neurohub-ui...")
sudo("systemctl restart neurohub-ui")
for i in range(15):
    time.sleep(2)
    st   = run("systemctl is-active neurohub-ui")
    port = run("ss -tlnp 2>/dev/null | grep ':3000'")
    print(f"  [{(i+1)*2}s] {st} | port={'UP' if port else '...'}")
    if st == "active" and port:
        break

print("\n[6] Logs after restart:")
print(run("journalctl -u neurohub-ui -n 20 --no-pager --output=short 2>/dev/null"))

PY = "/opt/neurolinux/venv/bin/python3"
resp = run(PY + ' -c "import urllib.request; r=urllib.request.urlopen(\'http://localhost:3000\',timeout=5); print(\'HTTP\',r.status)" 2>&1')
print(f"\n[7] Dashboard HTTP: {resp}")

c.close()
