#!/usr/bin/env python3
"""
patch_dashboard_chunks.py
Find the compiled api.ts chunk in .next/server/chunks/ and patch it
to call /system correctly, OR rebuild Next.js with npm install first.
"""
import os, sys, time, paramiko

HOST = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"
UI_PI = "/opt/neurolinux/neurohub-ui"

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
print("  Patch Dashboard — Find & Fix compiled chunks")
print("=" * 60)

# ── 1. Find the chunk containing getDashboard / /system ───────────────────────
print("\n[1] Finding compiled chunk with getDashboard...")
chunk_file = run(
    "grep -rl 'getDashboard\\|disk_usage.*46\\|Agent API unavailable' "
    + UI_PI + "/.next/ 2>/dev/null | head -5"
)
print(f"  Chunks with getDashboard: {chunk_file}")

chunk_file2 = run(
    "grep -rl '/system\\|cpu_pct\\|mem_pct' "
    + UI_PI + "/.next/ 2>/dev/null | head -5"
)
print(f"  Chunks with /system: {chunk_file2}")

# ── 2. Check node_modules situation ───────────────────────────────────────────
print("\n[2] node_modules check...")
nm_size = run("du -sh " + UI_PI + "/node_modules 2>/dev/null || echo NOT_FOUND")
print(f"  node_modules size: {nm_size}")

next_bin = run("find " + UI_PI + " -name 'next' -path '*/bin/*' 2>/dev/null | head -3")
print(f"  next binary: {next_bin}")

# Check if npx is available
npx_v = run("npx --version 2>/dev/null || echo NOT_FOUND")
print(f"  npx: {npx_v}")

# ── 3. Try npm install then build ─────────────────────────────────────────────
print("\n[3] Running npm install to restore node_modules/.bin/next...")
sudo("systemctl stop neurohub-ui 2>/dev/null || true")
time.sleep(1)

npm_install = run(
    "cd " + UI_PI + " && sudo -u neurolinux npm install --prefer-offline 2>&1 | tail -10",
    timeout=120
)
print(npm_install)

# Check if next is now available
next_bin2 = run("ls " + UI_PI + "/node_modules/.bin/next 2>/dev/null || echo NOT_FOUND")
print(f"  next binary after install: {next_bin2}")

# ── 4. Build ──────────────────────────────────────────────────────────────────
if "NOT_FOUND" not in next_bin2:
    print("\n[4] Building Next.js...")
    print("  (streaming output, ~2-4 min)...")

    import select as _sel
    build_cmd = "cd " + UI_PI + " && sudo -u neurolinux ./node_modules/.bin/next build 2>&1"
    _, o, e = c.exec_command(build_cmd, timeout=360)
    while True:
        rl, _, _ = _sel.select([o.channel], [], [], 1.0)
        if rl:
            chunk = o.channel.recv(4096).decode(errors="replace")
            if chunk:
                sys.stdout.write(chunk)
                sys.stdout.flush()
        if o.channel.exit_status_ready():
            remaining = o.read().decode(errors="replace")
            if remaining:
                print(remaining[-500:])
            break
    rc = o.channel.recv_exit_status()
    print(f"\n  Build exit code: {rc}")

    if rc == 0:
        # Check for standalone output
        standalone = run("ls " + UI_PI + "/.next/standalone/server.js 2>/dev/null || echo NOT_FOUND")
        if "NOT_FOUND" not in standalone:
            print("  Standalone build — copying server.js...")
            sudo("cp " + UI_PI + "/.next/standalone/server.js " + UI_PI + "/server.js")
            sudo("cp -r " + UI_PI + "/.next/standalone/.next/static " + UI_PI + "/.next/static 2>/dev/null || true")
            sudo("chown -R neurolinux:neurolinux " + UI_PI)
else:
    print("\n[4] SKIP build — next binary not available after npm install")
    print("  Will patch the compiled chunk directly instead...")

    # ── Direct chunk patch ────────────────────────────────────────────────────
    # Find chunk with disk_usage hardcoded to 46
    chunk_46 = run("grep -rl 'disk_usage.*46\\|disk_usage:46' " + UI_PI + "/.next/ 2>/dev/null | head -3")
    print(f"  Chunk with hardcoded 46: {chunk_46}")

    if chunk_46:
        for chunk_path in chunk_46.strip().split("\n"):
            chunk_path = chunk_path.strip()
            if not chunk_path:
                continue
            print(f"  Patching {chunk_path}...")
            # Replace disk_usage:46 with disk_usage:sys.disk_pct??0
            # The compiled JS will have something like: disk_usage:46
            patch_result = run(
                "sed -i 's/disk_usage:46/disk_usage:e.disk_pct??0/g; "
                "s/disk_usage: 46/disk_usage: e.disk_pct??0/g' "
                + chunk_path + " 2>&1 || echo PATCH_FAILED"
            )
            print(f"  Result: {patch_result or 'OK'}")

# ── 5. Restart ────────────────────────────────────────────────────────────────
print("\n[5] Restarting neurohub-ui...")
sudo("systemctl start neurohub-ui")
for i in range(10):
    time.sleep(2)
    st   = run("systemctl is-active neurohub-ui")
    port = run("ss -tlnp 2>/dev/null | grep ':3000'")
    print(f"  [{(i+1)*2}s] {st} | port={'UP' if port else '...'}")
    if st == "active" and port:
        break

# ── 6. Final verify ───────────────────────────────────────────────────────────
print("\n[6] Final verify...")
PY = "/opt/neurolinux/venv/bin/python3"
resp = run(PY + ' -c "import urllib.request; r=urllib.request.urlopen(\'http://localhost:3000\',timeout=5); print(\'HTTP\',r.status)" 2>&1')
print(f"  Dashboard: {resp}")

sys_r = run(PY + ' -c "import urllib.request,json; d=json.loads(urllib.request.urlopen(\'http://localhost:8085/system\',timeout=5).read().decode()); print(\'cpu:\',d.get(\'cpu_pct\'),\'mem:\',d.get(\'mem_pct\'),\'disk:\',d.get(\'disk_pct\'),\'temp:\',d.get(\'temp\'))" 2>&1')
print(f"  /system: {sys_r}")

c.close()
print("\n" + "=" * 60)
print("  DONE — Open http://192.168.1.163:3000")
print("=" * 60)
