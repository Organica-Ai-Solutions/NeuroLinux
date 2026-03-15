import paramiko, time, urllib.request, json, base64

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
print("Who holds video0:")
print(run(c, "fuser /dev/video0 2>/dev/null; lsof /dev/video0 2>/dev/null | head -5 || echo none"))

print("\nRestarting neurolinux-agent...")
c.exec_command(f"echo {PI_PASS} | sudo -S systemctl restart neurolinux-agent")
c.close()

print("Waiting 18s...")
time.sleep(18)

PI = "http://192.168.1.163:8085"
cam = json.loads(urllib.request.urlopen(f"{PI}/camera/status", timeout=8).read())
print("camera status:", cam)

snap = json.loads(urllib.request.urlopen(f"{PI}/camera/snapshot", timeout=8).read())
img = snap.get("image_base64", "")
kb = len(base64.b64decode(img)) // 1024
print(f"snapshot: {kb}KB  source={snap.get('source')}")

if kb > 50:
    print("Camera OK")
    with open(r"C:\Users\DiegoTorres\Desktop\calib_photos\cam_check.jpg", "wb") as f:
        f.write(base64.b64decode(img))
    print("Saved to calib_photos/cam_check.jpg")
else:
    print("Camera still not working - black frame")
