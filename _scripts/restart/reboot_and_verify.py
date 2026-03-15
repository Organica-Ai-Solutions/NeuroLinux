"""Reboot Pi, wait for it to come back, then verify all services."""
import paramiko, time, json, urllib.request

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

def connect():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI_HOST, username=PI_USER, password=PI_PASS,
              timeout=15, allow_agent=False, look_for_keys=False)
    return c

def run(c, cmd, t=12):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

def get(url, t=4):
    try:
        return json.loads(urllib.request.urlopen(url, timeout=t).read())
    except Exception as e:
        return {"_err": str(e)[:60]}

# ── Reboot ───────────────────────────────────────────────────────────────────
print("[1] Sending reboot command...")
c = connect()
c.exec_command(f"echo {PI_PASS} | sudo -S reboot now")
c.close()
print("  Reboot fired. Waiting 45s for Pi to go down and come back...")
time.sleep(45)

# ── Poll SSH until back ──────────────────────────────────────────────────────
print("[2] Waiting for SSH to come back...")
for i in range(24):
    time.sleep(5)
    try:
        c = connect()
        print(f"  [{45+(i+1)*5}s] SSH UP!")
        c.close()
        break
    except Exception:
        print(f"  [{45+(i+1)*5}s] still booting...")

time.sleep(8)  # let services settle after SSH is up

# ── Check services ───────────────────────────────────────────────────────────
print("\n[3] Service status...")
c = connect()
svcs = run(c, "systemctl is-active neurolinux-agent nis-protocol neurohub-ui neurostore")
print(f"  {svcs}")

# ── Poll ports ───────────────────────────────────────────────────────────────
print("\n[4] Waiting for ports 8085 + 8000...")
for i in range(20):
    time.sleep(5)
    a = get("http://192.168.1.163:8085/health")
    n = get("http://192.168.1.163:8000/health")
    a_up = "status" in a
    n_up = "status" in n
    print(f"  [{(i+1)*5}s] agent={'UP' if a_up else 'DOWN'} NIS={'UP' if n_up else 'DOWN'}")
    if a_up and n_up:
        break

# ── Final health ─────────────────────────────────────────────────────────────
print("\n[5] Health check...")
a = get("http://192.168.1.163:8085/health")
n = get("http://192.168.1.163:8000/health")

if "_err" not in a:
    sim = a.get("xarm_simulation", True)
    print(f"  Agent: status={a.get('status')} sim={sim} port={a.get('xarm_port')}")
    print(f"  {'✅ PHYSICAL' if not sim else '⚠ SIM — need reconnect'}")
    if sim:
        r = get.__module__  # placeholder — do reconnect below
        import urllib.request
        req = urllib.request.Request(
            "http://192.168.1.163:8085/arm/reconnect",
            data=b"{}",
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            rd = json.loads(urllib.request.urlopen(req, timeout=5).read())
            print(f"  reconnect: ok={rd.get('ok')} sim={rd.get('simulation')}")
        except Exception as e:
            print(f"  reconnect error: {e}")
else:
    print(f"  Agent DOWN: {a['_err']}")

if "_err" not in n:
    print(f"  NIS:   status={n.get('status')} routes={n.get('routes_loaded')} providers={n.get('provider')}")
else:
    print(f"  NIS DOWN: {n['_err']}")

# ── Camera snapshot ──────────────────────────────────────────────────────────
print("\n[6] Camera snapshot test...")
c = connect()
snap = run(c, "curl -s http://localhost:8085/camera/snapshot 2>/dev/null")
try:
    sd = json.loads(snap)
    has_img = bool(sd.get("image_b64") or sd.get("image"))
    print(f"  ok={sd.get('ok')} has_image={has_img} source={sd.get('source', sd.get('camera_type','?'))}")
except Exception:
    print(f"  raw: {snap[:150]}")

# ── Verify zombies are gone ──────────────────────────────────────────────────
print("\n[7] Zombie check...")
pids = run(c, "pgrep -f neurolinux_agent 2>/dev/null")
print(f"  agent PIDs: {pids}")
ds = run(c, "ps aux | grep neurolinux_agent | grep -v grep | awk '{print $8}' | sort | uniq -c")
print(f"  process states: {ds}")

c.close()
print("\n=== Done ✅ ===")
