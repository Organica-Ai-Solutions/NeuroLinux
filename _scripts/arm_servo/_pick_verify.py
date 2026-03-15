import urllib.request, json, base64, time

PI = "http://192.168.1.163:8085"
R2 = "http://192.168.1.160:8101"
OUT = r"C:\Users\DiegoTorres\Desktop\calib_photos\pick_fix"

def move(pos, dur=1400):
    body = json.dumps({"positions": {str(k): v for k, v in pos.items()}, "duration_ms": dur}).encode()
    urllib.request.urlopen(
        urllib.request.Request(PI + "/arm/group_move", data=body, headers={"Content-Type": "application/json"}),
        timeout=8)

def snap(name=""):
    # Warm up camera first (takes a few frames)
    for _ in range(6):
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
        return "R2 err: " + str(e)

HOME = {1: 500, 2: 790, 3: 150, 4: 500, 5: 180, 6: 350}
PICK = {1: 400, 2: 300, 3: 750, 4: 500, 5: 700, 6: 100}

# Step 1: snap from home to locate lighter
print("Snapping from home to locate lighter...")
move(HOME, 1000)
time.sleep(2.0)
img_home = snap("topdown_home")
lighter_pos = r2q(img_home, "What pixel x,y is the lighter closest to the arm base? Reply: x y")
print("Lighter at:", lighter_pos)

# Step 2: move to pick, snap, check gripper vs lighter
print("\nMoving to pick_table...")
move(PICK, 1500)
time.sleep(4.0)
img_pick = snap("topdown_pick")

gripper_pos = r2q(img_pick, "What pixel x,y is the robot gripper tip or claw center? Reply: x y")
overlap = r2q(img_pick, "Is the robot gripper directly over a lighter/object? Reply yes or no and distance estimate.")
print("Gripper at:", gripper_pos)
print("Overlap:", overlap)

# Step 3: close gripper and lift to see if we grabbed
print("\nClosing gripper...")
move({**PICK, 6: 550}, 800)
time.sleep(1.5)
move({1: 500, 2: 600, 3: 300, 4: 500, 5: 300, 6: 550}, 1200)
time.sleep(2.0)
img_lifted = snap("topdown_lifted")
grabbed = r2q(img_lifted, "Is the robot arm holding/carrying a lighter? Is the table clear where the lighter was? Reply yes or no.")
print("Grabbed:", grabbed)

move(HOME, 1000)
time.sleep(1.0)
move({**HOME, 6: 100}, 500)
print("\nDone.")
