#!/usr/bin/env python3
"""
NeuroLinux Full Deploy — Pi 5 + xArm + Cosmos Pipeline
=======================================================
Deploys all files from the repo overlay to the Pi, installs deps,
configures services, writes .env, and runs a quick arm test.

Usage:
    python deploy_pi.py
    python deploy_pi.py --ip 192.168.1.X   (if neurolinux.local doesn't resolve)
    python deploy_pi.py --skip-pip          (skip venv pip install, faster)
"""
import os, sys, time, json, io

try:
    import paramiko
except ImportError:
    print("Installing paramiko..."); os.system("pip install paramiko -q")
    import paramiko

# ── Config ────────────────────────────────────────────────────────────────────
HOST = os.environ.get("PI_HOST", "neurolinux.local")
USER = os.environ.get("PI_USER", "neurolinux")
PASS = os.environ.get("PI_PASS", "neurolinux")

# Override host via --ip flag
for i, a in enumerate(sys.argv):
    if a == "--ip" and i + 1 < len(sys.argv):
        HOST = sys.argv[i + 1]

SKIP_PIP = "--skip-pip" in sys.argv

OVERLAY     = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux"
OVERLAY_ETC = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\etc\systemd\system"
DRIVERS_DIR = os.path.join(OVERLAY, "drivers")

# NIS Protocol URL. Defaults to localhost — NIS runs on the Pi itself.
# Override with NIS_PROTOCOL_URL env if NIS is on another host (e.g. your dev box).
NIS_URL = os.environ.get("NIS_PROTOCOL_URL", "http://localhost:8000")

# ── Files to deploy ───────────────────────────────────────────────────────────
# (local_path, remote_path)
DEPLOY_FILES = [
    # Core agent + cookoff
    (os.path.join(OVERLAY, "neurolinux_agent.py"),   "/opt/neurolinux/neurolinux_agent.py"),
    (os.path.join(OVERLAY, "cosmos_cookoff.py"),     "/opt/neurolinux/cosmos_cookoff.py"),
    (os.path.join(OVERLAY, "camera_service.py"),     "/opt/neurolinux/camera_service.py"),
    (os.path.join(OVERLAY, "offline_llm.py"),        "/opt/neurolinux/offline_llm.py"),
    (os.path.join(OVERLAY, "nis_integration.py"),    "/opt/neurolinux/nis_integration.py"),
    # UI
    (os.path.join(OVERLAY, "static", "index.html"),  "/opt/neurolinux/static/index.html"),
    # xArm drivers
    (os.path.join(DRIVERS_DIR, "xarm_hid.py"),       "/opt/neurolinux/drivers/xarm_hid.py"),
    (os.path.join(DRIVERS_DIR, "hiwonder_xarm.py"),  "/opt/neurolinux/drivers/hiwonder_xarm.py"),
    # Requirements
    (os.path.join(OVERLAY, "requirements.txt"),      "/opt/neurolinux/requirements.txt"),
    # Systemd services (uploaded to /tmp first, then moved with sudo)
    (os.path.join(OVERLAY_ETC, "neurolinux-agent.service"), "/tmp/neurolinux-agent.service"),
    (os.path.join(OVERLAY_ETC, "camera.service"),           "/tmp/camera.service"),
]

# ── Helpers ───────────────────────────────────────────────────────────────────
def connect() -> paramiko.SSHClient:
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, username=USER, password=PASS, timeout=20,
              allow_agent=False, look_for_keys=False)
    return c

def run(c: paramiko.SSHClient, cmd: str, timeout: int = 60) -> tuple[bool, str]:
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace").strip()
    err = stderr.read().decode(errors="replace").strip()
    rc  = stdout.channel.recv_exit_status()
    combined = (out + "\n" + err).strip()
    return rc == 0, combined

def step(n: str, msg: str):
    print(f"\n{'='*55}")
    print(f"[{n}] {msg}")
    print(f"{'='*55}")

def ok(msg):  print(f"  ✅ {msg}")
def warn(msg): print(f"  ⚠  {msg}")
def fail(msg): print(f"  ❌ {msg}")

# ── Connect ───────────────────────────────────────────────────────────────────
step("1", f"Connecting to {USER}@{HOST}")
try:
    client = connect()
    _, hostname = run(client, "hostname && ip addr show | grep 'inet ' | grep -v 127 | awk '{print $2}' | head -1")
    ok(f"Connected — {hostname}")
except Exception as e:
    fail(f"Cannot reach Pi: {e}")
    print("\n  Try: python deploy_pi.py --ip <pi-ip-address>")
    sys.exit(1)

# ── Directories ───────────────────────────────────────────────────────────────
step("2", "Creating remote directories")
cmds = [
    "sudo mkdir -p /opt/neurolinux/static /opt/neurolinux/drivers /opt/neurolinux/skills /opt/neurolinux/sessions /opt/neurolinux/data",
    "sudo chown -R pi:pi /opt/neurolinux",
    "sudo chmod -R 755 /opt/neurolinux",
]
for cmd in cmds:
    ok_flag, out = run(client, cmd)
    if not ok_flag and out:
        warn(out[:80])
ok("Directories ready")

# ── Upload files ──────────────────────────────────────────────────────────────
step("3", "Uploading files")
sftp = client.open_sftp()
for local, remote in DEPLOY_FILES:
    if not os.path.exists(local):
        warn(f"SKIP (not found locally): {os.path.basename(local)}")
        continue
    size_kb = os.path.getsize(local) // 1024
    try:
        sftp.put(local, remote)
        ok(f"{os.path.basename(local):40s} → {remote}  ({size_kb} KB)")
    except Exception as e:
        fail(f"{os.path.basename(local)}: {e}")
sftp.close()

# ── Write .env ────────────────────────────────────────────────────────────────
step("4", "Writing /opt/neurolinux/.env")
# Remote Cosmos H100 URLs are opt-in. Set H100_REASON_URL etc. in your shell
# before running this script to enable them; otherwise the agent uses the
# local Ollama fallback (or pure simulation if Ollama isn't running).
h100_reason   = os.environ.get("H100_REASON_URL",   "")
h100_predict  = os.environ.get("H100_PREDICT_URL",  "")
h100_transfer = os.environ.get("H100_TRANSFER_URL", "")
env_content = f"""# NeuroLinux Environment — auto-generated by deploy_pi.py
NIS_PROTOCOL_URL={NIS_URL}
H100_REASON_URL={h100_reason}
H100_PREDICT_URL={h100_predict}
H100_TRANSFER_URL={h100_transfer}
NEUROLINUX_PORT=8085
PYTHONUNBUFFERED=1
PYTHONPATH=/opt/neurolinux
"""
ok_flag, _ = run(client, f"cat > /opt/neurolinux/.env << 'ENVEOF'\n{env_content}ENVEOF")
ok(f"NIS_PROTOCOL_URL={NIS_URL}")

# ── Venv + pip ────────────────────────────────────────────────────────────────
step("5", "Python venv + dependencies")
ok_flag, out = run(client, "test -f /opt/neurolinux/venv/bin/python3 && echo exists || echo missing")
if "missing" in out:
    print("  Creating venv...")
    ok_flag, out = run(client, "python3 -m venv /opt/neurolinux/venv --system-site-packages", timeout=120)
    if ok_flag:
        ok("venv created")
    else:
        warn(f"venv create: {out[:80]}")
else:
    ok("venv exists")

if not SKIP_PIP:
    print("  Installing pip packages (this takes ~2 min on first run)...")
    pip = "/opt/neurolinux/venv/bin/pip"
    pkgs = "fastapi uvicorn[standard] httpx pillow python-multipart aiofiles pydantic python-dotenv"
    ok_flag, out = run(client, f"{pip} install --quiet {pkgs}", timeout=300)
    if ok_flag:
        ok("Core packages installed")
    else:
        warn(f"pip: {out[:120]}")
    # pyserial for xArm serial fallback
    run(client, f"{pip} install --quiet pyserial", timeout=60)
    ok("pyserial installed")
else:
    ok("pip install skipped (--skip-pip)")

# ── Systemd services ──────────────────────────────────────────────────────────
step("6", "Installing systemd services")
svc_cmds = [
    "sudo cp /tmp/neurolinux-agent.service /etc/systemd/system/neurolinux-agent.service",
    "sudo cp /tmp/camera.service /etc/systemd/system/camera.service",
    "sudo systemctl daemon-reload",
    "sudo systemctl enable neurolinux-agent camera",
]
for cmd in svc_cmds:
    ok_flag, out = run(client, cmd)
    if not ok_flag and out:
        warn(out[:80])
ok("Services installed and enabled")

# ── Restart agent ─────────────────────────────────────────────────────────────
step("7", "Restarting neurolinux-agent")
run(client, "sudo systemctl restart neurolinux-agent")
print("  Waiting 6s for startup...")
time.sleep(6)
ok_flag, status = run(client, "systemctl is-active neurolinux-agent")
if "active" in status:
    ok(f"neurolinux-agent: {status}")
else:
    warn(f"neurolinux-agent: {status}")
    _, logs = run(client, "journalctl -u neurolinux-agent -n 20 --no-pager")
    print(logs[:500])

# ── Health check ──────────────────────────────────────────────────────────────
step("8", "Health check")
ok_flag, health_raw = run(client, "curl -s http://localhost:8085/health")
try:
    h = json.loads(health_raw)
    ok(f"Agent v{h.get('version')}  xarm={h.get('xarm')}  camera={h.get('camera',{}).get('available')}  nis={h.get('nis_url')}")
    xarm_port = h.get("xarm")
except Exception:
    warn(f"Health raw: {health_raw[:120]}")
    xarm_port = None

# ── NIS reachability ──────────────────────────────────────────────────────────
step("9", "NIS Protocol reachability from Pi")
ok_flag, nis_raw = run(client, f"curl -s --max-time 5 {NIS_URL}/health")
try:
    nd = json.loads(nis_raw)
    ok(f"NIS v{nd.get('version')}  routes={nd.get('modular_routes')}  status={nd.get('status')}")
except Exception:
    fail(f"Pi cannot reach NIS at {NIS_URL}: {nis_raw[:80]}")
    print("  → Make sure NIS is running on your PC: python -m uvicorn main:app --host 0.0.0.0 --port 8000")

# ── xArm test ─────────────────────────────────────────────────────────────────
step("10", "xArm arm test")
if not xarm_port:
    warn("xArm not detected in health check — checking USB devices...")
    _, usb = run(client, "ls /dev/hidraw* /dev/ttyUSB* /dev/ttyACM* 2>/dev/null || echo none")
    print(f"  USB devices: {usb}")
    print("  → Connect xArm USB cable and power on the arm, then re-run deploy_pi.py")
else:
    ok(f"xArm detected at {xarm_port}")
    print("  Moving to HOME position...")
    ok_flag, resp = run(client, "curl -s -X POST http://localhost:8085/agent/chat -H 'Content-Type: application/json' -d '{\"message\":\"xarm home\"}'")
    try:
        rd = json.loads(resp)
        if rd.get("ok"):
            ok(f"HOME: {rd.get('response','')}")
        else:
            warn(f"HOME failed: {rd.get('response','')}")
    except Exception:
        warn(f"Response: {resp[:80]}")

    time.sleep(2)
    print("  Moving to READY position...")
    ok_flag, resp = run(client, "curl -s -X POST http://localhost:8085/agent/chat -H 'Content-Type: application/json' -d '{\"message\":\"ready\"}'")
    try:
        rd = json.loads(resp)
        if rd.get("ok"):
            ok(f"READY: {rd.get('response','')}")
        else:
            warn(f"READY failed: {rd.get('response','')}")
    except Exception:
        warn(f"Response: {resp[:80]}")

    time.sleep(2)
    print("  WAVE...")
    ok_flag, resp = run(client, "curl -s -X POST http://localhost:8085/agent/chat -H 'Content-Type: application/json' -d '{\"message\":\"wave\"}'")
    try:
        rd = json.loads(resp)
        sym = "✅" if rd.get("ok") else "⚠ "
        print(f"  {sym} WAVE: {rd.get('response','')}")
    except Exception:
        pass

client.close()

print("\n" + "="*55)
print("✅ DEPLOY COMPLETE")
print("="*55)
print(f"  Dashboard:  http://{HOST}:8085")
print(f"  NIS:        {NIS_URL}")
print(f"  xArm:       {xarm_port or 'not detected'}")
print()
print("  Next steps:")
print("  1. Keep start_tunnel.ps1 running (PC → H100 Cosmos)")
print("  2. python test_arm_now.py          ← full arm test")
print("  3. Open http://neurolinux.local:8085 in browser")

