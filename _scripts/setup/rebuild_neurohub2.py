#!/usr/bin/env python3
"""
rebuild_neurohub2.py
Properly rebuild Next.js on Pi using node_modules/.bin/next
"""
import os, sys, time, paramiko

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
UI_PI = "/opt/neurolinux/neurohub-ui"
UI_LOCAL = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\phase4-distributed\neurohub-ui"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=20,
          allow_agent=False, look_for_keys=False)

def run(cmd, timeout=60):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode(errors="replace").strip()
    err = e.read().decode(errors="replace").strip()
    return (out + "\n" + err).strip() if err else out

def sudo(cmd, timeout=60):
    si, so, se = c.exec_command(f"sudo -S bash -c {repr(cmd)}", timeout=timeout)
    si.write(PASS + "\n"); si.flush()
    out = so.read().decode(errors="replace").strip()
    err = se.read().decode(errors="replace").strip()
    return (out + " " + err).replace("[sudo] password for neurolinux:", "").strip()

print("=" * 60)
print("  Rebuild NeuroHub UI")
print("=" * 60)

# ── 1. Inspect server.js and package.json ─────────────────────────────────────
print("\n[1] Inspecting server.js...")
print(run(f"head -30 {UI_PI}/server.js 2>/dev/null"))

print("\n  package.json scripts:")
pkg_cmd = "cat " + UI_PI + "/package.json 2>/dev/null | python3 -c 'import sys,json; d=json.load(sys.stdin); [print(k,\":\",v) for k,v in d.get(\"scripts\",{}).items()]'"
print(run(pkg_cmd))

print("\n  next binary:")
print(run(f"ls -la {UI_PI}/node_modules/.bin/next 2>/dev/null || echo NOT_FOUND"))

print("\n  .next directory:")
print(run(f"ls {UI_PI}/.next/ 2>/dev/null | head -10 || echo NOT_FOUND"))

# ── 2. Stop service ───────────────────────────────────────────────────────────
print("\n[2] Stopping neurohub-ui...")
sudo("systemctl stop neurohub-ui")
time.sleep(2)

# ── 3. Build with local next binary ───────────────────────────────────────────
print("\n[3] Building with node_modules/.bin/next build...")
build_cmd = f"cd {UI_PI} && sudo -u neurolinux node_modules/.bin/next build 2>&1"
print("  (this takes 2-4 min on Pi 5, please wait...)")

# Run build — long timeout
_, o, e = c.exec_command(build_cmd, timeout=360)
# Stream output
import select, sys as _sys
while True:
    rl, _, _ = select.select([o.channel], [], [], 1.0)
    if rl:
        chunk = o.channel.recv(4096).decode(errors="replace")
        if chunk:
            _sys.stdout.write(chunk)
            _sys.stdout.flush()
    if o.channel.exit_status_ready():
        # drain remaining
        remaining = o.read().decode(errors="replace")
        if remaining:
            print(remaining)
        break

rc = o.channel.recv_exit_status()
print(f"\n  Build exit code: {rc}")

# ── 4. Check build output ─────────────────────────────────────────────────────
print("\n[4] Build output check...")
print(run(f"ls {UI_PI}/.next/ 2>/dev/null"))
print(run(f"ls {UI_PI}/.next/standalone/ 2>/dev/null | head -5 || echo 'no standalone'"))

# If standalone output exists, update server.js
standalone_server = run(f"ls {UI_PI}/.next/standalone/server.js 2>/dev/null || echo NOT_FOUND")
if "NOT_FOUND" not in standalone_server:
    print("  Standalone build found — updating server.js...")
    sudo(f"cp {UI_PI}/.next/standalone/server.js {UI_PI}/server.js")
    sudo(f"cp -r {UI_PI}/.next/standalone/.next/static {UI_PI}/.next/static 2>/dev/null || true")
    sudo(f"chown -R neurolinux:neurolinux {UI_PI}/.next {UI_PI}/server.js")
    print("  OK  server.js updated from standalone build")
else:
    print("  No standalone — using standard .next build")

# ── 5. Restart service ────────────────────────────────────────────────────────
print("\n[5] Restarting neurohub-ui...")
sudo("systemctl start neurohub-ui")
for i in range(12):
    time.sleep(2)
    st   = run("systemctl is-active neurohub-ui")
    port = run("ss -tlnp 2>/dev/null | grep ':3000'")
    print(f"  [{(i+1)*2}s] {st} | port={'UP' if port else '...'}")
    if st == "active" and port:
        break
else:
    print("  TIMEOUT — logs:")
    print(run("journalctl -u neurohub-ui -n 20 --no-pager --output=short 2>/dev/null"))

# ── 6. Verify ─────────────────────────────────────────────────────────────────
print("\n[6] Verify dashboard loads...")
PY = "/opt/neurolinux/venv/bin/python3"
resp = run(f'{PY} -c "import urllib.request; r=urllib.request.urlopen(\'http://localhost:3000\',timeout=5); print(\'HTTP\',r.status,\'len:\',len(r.read()))" 2>&1')
print(f"  {resp}")

print("\n  /system endpoint:")
sys_r = run(f'{PY} -c "import urllib.request,json; d=json.loads(urllib.request.urlopen(\'http://localhost:8085/system\',timeout=5).read().decode()); print(\'cpu:\',d.get(\'cpu_pct\'),\'mem:\',d.get(\'mem_pct\'),\'disk:\',d.get(\'disk_pct\'),\'temp:\',d.get(\'temp\'))" 2>&1')
print(f"  {sys_r}")

c.close()
print("\n" + "=" * 60)
print("  DONE — Open http://192.168.1.163:3000")
print("=" * 60)
