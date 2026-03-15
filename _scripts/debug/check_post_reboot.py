"""Check camera + NIS routes after reboot."""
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

c = connect()

# NIS health
print("[1] NIS health:")
nis = run(c, "curl -s http://localhost:8000/health 2>/dev/null")
try:
    nd = json.loads(nis)
    print(f"  routes={nd.get('routes_loaded')} providers={nd.get('provider')} status={nd.get('status')}")
except Exception:
    print(f"  raw: {nis[:200]}")

# Agent health
print("\n[2] Agent health:")
ah = run(c, "curl -s http://localhost:8085/health 2>/dev/null")
try:
    ad = json.loads(ah)
    print(f"  status={ad.get('status')} sim={ad.get('xarm_simulation')} port={ad.get('xarm_port')}")
except Exception:
    print(f"  raw: {ah[:200]}")

# Camera snapshot — check what's actually happening
print("\n[3] Camera snapshot detail:")
snap = run(c, "curl -s http://localhost:8085/camera/snapshot 2>/dev/null")
try:
    sd = json.loads(snap)
    has_b64 = bool(sd.get("image_b64"))
    has_img = bool(sd.get("image"))
    print(f"  ok={sd.get('ok')} image_b64={has_b64} image={has_img}")
    print(f"  source={sd.get('source')} camera_type={sd.get('camera_type')}")
    print(f"  keys: {list(sd.keys())}")
    # Print full response to see what's there
    print(f"  full (no image): { {k:v for k,v in sd.items() if k not in ('image_b64','image')} }")
except Exception:
    print(f"  raw: {snap[:400]}")

# What video devices exist and what process has them open
print("\n[4] Video devices + owners:")
print(run(c, "ls -la /dev/video16 /dev/video0 2>/dev/null"))
print(run(c, "fuser /dev/video16 /dev/video0 2>/dev/null || echo no_holder"))

# Check agent log for camera init messages
print("\n[5] Agent log (camera init lines):")
print(run(c, "journalctl -u neurolinux-agent --no-pager -n 20 2>/dev/null | grep -iE 'camera|webcam|video|cv2|picam|lazy|init'"))

# Run a direct snapshot via agent log
print("\n[6] Direct agent log (all recent):")
print(run(c, "journalctl -u neurolinux-agent --no-pager -n 15 2>/dev/null"))

c.close()
