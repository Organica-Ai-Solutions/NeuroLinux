"""
Final calibration - sweep s5 only (height), s1=500 s2=300 s3=750 fixed.
Takes a photo after each step. Stops when R2 says gripper is at table level.
Also runs a full grab test at the end.
"""
import urllib.request, json, base64, time, os

PI  = "http://192.168.1.163:8085"
R2  = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\final_cal"
os.makedirs(OUT, exist_ok=True)

HOME = {1:500, 2:790, 3:150, 4:500, 5:180, 6:350}

def mv(pos, d=1200):
    b = json.dumps({"positions":{str(k):v for k,v in pos.items()},"duration_ms":d}).encode()
    urllib.request.urlopen(urllib.request.Request(
        PI+"/arm/group_move",data=b,headers={"Content-Type":"application/json"}),timeout=8)

def snap(name):
    for _ in range(10):
        try:
            r = json.loads(urllib.request.urlopen(PI+"/camera/snapshot",timeout=6).read())
            img = r.get("image_base64","")
            if len(base64.b64decode(img)) > 50000:
                path = f"{OUT}/{name}.jpg"
                with open(path,"wb") as f: f.write(base64.b64decode(img))
                return img
        except: pass
        time.sleep(0.5)
    return ""

def r2q(img, q):
    b = json.dumps({"query":q,"image_base64":img,"max_tokens":40,"use_think":False}).encode()
    req = urllib.request.Request(R2+"/reason",data=b,headers={"Content-Type":"application/json"})
    try: return json.loads(urllib.request.urlopen(req,timeout=15).read()).get("response","")
    except: return ""

def go_home():
    mv(HOME,800); time.sleep(2.0)

# ── Sweep s5 to find floor height ──────────────────────────────────
# s1=500 center, s2=300 shoulder forward, s3=750 elbow extended
# Sweep s5 from 680 up to 820 in steps of 20
print("Sweeping s5 for floor height...")
best_s5 = 700
floor_s5 = None

for s5 in range(680, 830, 15):
    go_home()
    pos = {1:500, 2:300, 3:750, 4:500, 5:s5, 6:100}
    mv(pos, 1200); time.sleep(3.5)
    img = snap(f"s5_{s5}")
    ans = r2q(img, "Is robot gripper A) touching table B) 1-3cm above C) more than 4cm above? Reply A B or C only.")
    print(f"  s5={s5}: {ans}")
    if "A" in ans.upper():
        floor_s5 = s5
        print(f"  Floor touch at s5={s5}")
        break

if floor_s5 is None:
    floor_s5 = 760
    print(f"  No floor detected, using s5={floor_s5}")

# Back off 15 units from floor (safe pick height)
pick_s5 = max(680, floor_s5 - 15)
print(f"\nPick height: s5={pick_s5} (floor={floor_s5})")

# ── Full grab test ──────────────────────────────────────────────────
print("\nRunning grab test - place lighter under gripper NOW")
go_home()
pick = {1:500, 2:300, 3:750, 4:500, 5:pick_s5, 6:100}
mv({**pick, 6:100}, 1400); time.sleep(4)
print("Closing gripper...")
mv({**pick, 6:550}, 800); time.sleep(1.5)
print("Lifting...")
mv({1:500, 2:550, 3:400, 4:500, 5:350, 6:550}, 1200); time.sleep(2.5)
img_up = snap("grab_lifted")
ans2 = r2q(img_up, "Is the robot arm holding a lighter or object in its gripper? Is the table clear where the lighter was? Reply yes or no and why.")
print(f"Grab result: {ans2}")
go_home(); mv({**HOME, 6:100}, 400)

# ── Write result ────────────────────────────────────────────────────
agent = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
with open(agent,"r") as f: src = f.read()
import re
new_line = f'    "pick_table": {{1: 500, 2: 300, 3: 750, 4: 500, 5: {pick_s5}, 6: 100}},'
src2 = re.sub(r'    "pick_table": \{[^}]+\},', new_line, src)
with open(agent,"w") as f: f.write(src2)
print(f"\nWritten: {new_line.strip()}")
print(f"pick_table s5={pick_s5} — done")
