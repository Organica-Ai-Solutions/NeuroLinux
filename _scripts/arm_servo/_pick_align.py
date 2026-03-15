"""
Sweep s1 to align gripper with lighter at pixel ~586, 630.
Current: gripper=390,755  lighter=586,630  need +196x -125y
"""
import urllib.request, json, base64, time

PI = "http://192.168.1.163:8085"
R2 = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\pick_fix"

def move(pos, dur=1400):
    body = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": dur}).encode()
    urllib.request.urlopen(
        urllib.request.Request(PI + "/arm/group_move", data=body,
                               headers={"Content-Type": "application/json"}), timeout=8)

def snap(name=""):
    for _ in range(8):
        r = json.loads(urllib.request.urlopen(PI + "/camera/snapshot", timeout=6).read())
        img = r.get("image_base64", "")
        if len(base64.b64decode(img)) > 50000:
            if name:
                with open(OUT + "/" + name + ".jpg", "wb") as f:
                    f.write(base64.b64decode(img))
            return img
        time.sleep(0.5)
    return ""

def r2q(img, q):
    body = json.dumps({"query": q, "image_base64": img, "max_tokens": 40, "use_think": False}).encode()
    req = urllib.request.Request(R2 + "/reason", data=body, headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read()).get("response", "")
    except Exception as e:
        return "err: " + str(e)

HOME = {1: 500, 2: 790, 3: 150, 4: 500, 5: 180, 6: 350}

# Sweep s1 to find alignment with green lighter at ~586, 630
# Current s1=400 puts gripper at x=390. Need x=586 (+196px)
# s1 range: higher = rotates arm clockwise (right in top-down view)
best_s1 = 400
best_dist = 9999

for s1 in [450, 500, 520, 540, 560]:
    move(HOME, 600)
    time.sleep(1.2)
    pos = {1: s1, 2: 300, 3: 750, 4: 500, 5: 700, 6: 100}
    move(pos, 1400)
    time.sleep(4.0)
    img = snap(f"align_s1_{s1}")
    ans = r2q(img, "What is pixel x,y of robot gripper tip? What is pixel x,y of nearest lighter? Reply: gripper=x,y lighter=x,y")
    print(f"s1={s1}: {ans}")

move(HOME, 1000)
print("Done — pick the s1 with gripper closest to lighter")
