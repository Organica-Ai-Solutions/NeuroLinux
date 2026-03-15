"""Move to each pose slowly and snap AFTER full settle. 3.5s settle time."""
import urllib.request, json, base64, time, os

PI  = "http://192.168.1.163:8085"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos"

def named(name):
    req = urllib.request.Request(f"{PI}/arm/named/{name}",
          data=b"{}", headers={"Content-Type":"application/json"})
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=8).read())
        print(f"  -> {name}  ok={r.get('ok')}")
        return r.get("ok", False)
    except Exception as e:
        print(f"  ERROR {name}: {e}"); return False

def snap(label):
    r   = json.loads(urllib.request.urlopen(f"{PI}/camera/snapshot", timeout=8).read())
    img = r.get("image_base64","")
    sz  = len(base64.b64decode(img)) if img else 0
    if img and sz > 50000:
        path = os.path.join(OUT, f"slow_{label}.jpg")
        with open(path,"wb") as f: f.write(base64.b64decode(img))
        print(f"  snap: slow_{label}.jpg  {sz//1024}KB")
    else:
        print(f"  snap FAILED  {sz}b")

poses = ["wave_up", "wave_side", "inspect", "pick_table", "place_bin"]

for p in poses:
    named("home"); time.sleep(2.0)
    named(p);      time.sleep(3.5)   # long settle
    snap(p)

named("home")
print("\nDone.")
