"""
Targeted left sweep — lighter is at x=154, gripper at x=460.
Need to rotate arm left (lower s1 values: 200-400 range).
Also try lighter directly in front (s1=500) by checking if lighter moved.
"""
import urllib.request, json, base64, time, os, re

PI  = "http://192.168.1.163:8085"
R2  = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\auto_cal"
os.makedirs(OUT, exist_ok=True)

HOME = {1:500, 2:790, 3:150, 4:500, 5:180, 6:350}

def move(pos, dur=1400):
    body = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": dur}).encode()
    urllib.request.urlopen(
        urllib.request.Request(PI+"/arm/group_move", data=body,
                               headers={"Content-Type":"application/json"}), timeout=8)

def snap(name=""):
    for _ in range(12):
        try:
            r = json.loads(urllib.request.urlopen(PI+"/camera/snapshot", timeout=6).read())
            img = r.get("image_base64","")
            if len(base64.b64decode(img)) > 50000:
                if name:
                    with open(f"{OUT}/{name}.jpg","wb") as f:
                        f.write(base64.b64decode(img))
                return img
        except: pass
        time.sleep(0.6)
    return ""

def r2q(img, q, tokens=40):
    body = json.dumps({"query":q,"image_base64":img,"max_tokens":tokens,"use_think":False}).encode()
    req = urllib.request.Request(R2+"/reason", data=body, headers={"Content-Type":"application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read()).get("response","")
    except: return ""

def parse_xy(s):
    nums = re.findall(r"\d+", s)
    if len(nums) >= 2:
        return int(nums[0]), int(nums[1])
    return None, None

def dist(x1,y1,x2,y2):
    if None in (x1,y1,x2,y2): return 9999
    return ((x1-x2)**2+(y1-y2)**2)**0.5

def go_home(d=800):
    move(HOME, d)
    time.sleep(2.0)

print("="*60)
print("LEFT SWEEP — finding pick_table for lighter at x~154")
print("="*60)

# Re-locate lighter first
go_home()
img_h = snap("left_home")
lans = r2q(img_h, "Single lighter on the table — pixel x,y? Reply ONLY: x y")
lx, ly = parse_xy(lans)
print(f"Lighter: {lx},{ly}")

# Sweep s1 from 200 to 500 in steps of 30
# Also vary s2/s3/s5 based on what's been working
sweep = []
for s1 in [200, 250, 300, 350, 380, 400, 420]:
    for s2, s3, s5 in [(300,750,700), (280,750,710), (260,780,720)]:
        sweep.append((s1, s2, s3, s5))

best_dist  = 9999
best_pos   = None

for s1,s2,s3,s5 in sweep:
    pos = {1:s1, 2:s2, 3:s3, 4:500, 5:s5, 6:100}
    go_home(600)
    move(pos, 1300)
    time.sleep(4.0)
    label = f"L_s1{s1}_s2{s2}_s3{s3}_s5{s5}"
    img = snap(label)

    gans = r2q(img, "Robot gripper/claw tip pixel? Reply ONLY: x y")
    gx, gy = parse_xy(gans)
    d = dist(gx, gy, lx, ly)
    print(f"  s1={s1} s2={s2} s3={s3} s5={s5} | gripper={gx},{gy} dist={d:.0f}")

    if d < best_dist:
        best_dist = d
        best_pos  = dict(pos)

    # Early exit if close enough
    if d < 60:
        print(f"  Close enough! dist={d:.0f}")
        break

print(f"\nBEST: dist={best_dist:.0f}  pos={best_pos}")

# Fine-tune the best
if best_pos and best_dist > 30:
    print("\nFine-tuning best...")
    s1b=best_pos[1]; s2b=best_pos[2]; s3b=best_pos[3]; s5b=best_pos[5]
    for ds1,ds2,ds3,ds5 in [(-15,0,0,0),(+15,0,0,0),(0,-15,0,+10),(0,+15,0,-10),(0,0,+20,+10),(-10,-10,+10,+5)]:
        s1=max(0,min(1000,s1b+ds1)); s2=max(0,min(1000,s2b+ds2))
        s3=max(0,min(1000,s3b+ds3)); s5=max(0,min(1000,s5b+ds5))
        pos = {1:s1,2:s2,3:s3,4:500,5:s5,6:100}
        go_home(600)
        move(pos, 1200)
        time.sleep(3.5)
        img = snap(f"fine_s1{s1}_s5{s5}")
        gans = r2q(img, "Robot gripper tip pixel? Reply ONLY: x y")
        gx,gy = parse_xy(gans)
        d = dist(gx,gy,lx,ly)
        print(f"    s1={s1} s2={s2} s3={s3} s5={s5} | gripper={gx},{gy} dist={d:.0f}")
        if d < best_dist:
            best_dist = d
            best_pos  = dict(pos)

print(f"\nFINAL: dist={best_dist:.0f}  pos={best_pos}")

# Write to agent file
agent_file = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"
with open(agent_file, "r") as f:
    src = f.read()
new_line = f'    "pick_table": {{1: {best_pos[1]}, 2: {best_pos[2]}, 3: {best_pos[3]}, 4: 500, 5: {best_pos[5]}, 6: 100}},'
import re as _re
src2 = _re.sub(r'    "pick_table": \{[^}]+\},', new_line, src)
with open(agent_file,"w") as f:
    f.write(src2)
print(f"Written: {new_line.strip()}")

# Push
import subprocess
print("\nPushing...")
r = subprocess.run(["python", r"C:\Users\DiegoTorres\Desktop\push_both.py"],
                   capture_output=True, text=True, timeout=150)
# Show last part of output
out = r.stdout or ""
lines = out.strip().split("\n")
for l in lines[-15:]:
    print(l)

go_home()
print("\nDONE — calibration complete, ready for you to return.")
