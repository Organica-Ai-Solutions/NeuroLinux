"""
Quick s1 sweep - take photo at each s1, save them.
Look at the photos to see which s1 puts arm over the yellow lighter (bottom-center).
"""
import urllib.request, json, base64, time, os

PI  = "http://192.168.1.163:8085"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\s1_sweep"
os.makedirs(OUT, exist_ok=True)

HOME = {1:500, 2:790, 3:150, 4:500, 5:180, 6:350}

def mv(pos, d=1000):
    b = json.dumps({"positions":{str(k):v for k,v in pos.items()},"duration_ms":d}).encode()
    urllib.request.urlopen(urllib.request.Request(
        PI+"/arm/group_move",data=b,headers={"Content-Type":"application/json"}),timeout=8)

def snap(name):
    for _ in range(8):
        r = json.loads(urllib.request.urlopen(PI+"/camera/snapshot",timeout=6).read())
        img = r.get("image_base64","")
        if len(base64.b64decode(img)) > 50000:
            with open(f"{OUT}/{name}.jpg","wb") as f:
                f.write(base64.b64decode(img))
            return
        time.sleep(0.5)

# Snap from home first (lighter reference)
mv(HOME, 800); time.sleep(2)
snap("00_HOME_ref")
print("HOME snapped - lighter reference saved")

# Sweep s1 at pick height
for s1 in [300, 350, 400, 450, 500, 550, 600, 650, 700]:
    mv(HOME, 600); time.sleep(1.2)
    mv({1:s1, 2:300, 3:750, 4:500, 5:680, 6:100}, 1000)
    time.sleep(3.0)
    snap(f"s1_{s1:03d}")
    print(f"s1={s1} snapped")

mv(HOME, 800)
print(f"\nAll photos in: {OUT}")
print("Open them - find which s1 the arm shadow/tip is over the yellow lighter")
