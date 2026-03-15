"""
Final pick test — ONE lighter placed at bottom-center of table.
Runs full pick: open -> descend -> close -> lift -> report.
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
    body = json.dumps({"query": q, "image_base64": img, "max_tokens": 50, "use_think": False}).encode()
    req = urllib.request.Request(R2 + "/reason", data=body, headers={"Content-Type": "application/json"})
    try:
        return json.loads(urllib.request.urlopen(req, timeout=15).read()).get("response", "")
    except Exception as e:
        return "err: " + str(e)

HOME = {1: 500, 2: 790, 3: 150, 4: 500, 5: 180, 6: 350}
# Current best pick position from R2 analysis
PICK = {1: 500, 2: 300, 3: 750, 4: 500, 5: 700, 6: 100}

print("=== FINAL PICK TEST ===")
print("Place ONE lighter directly in front of arm, close to base")
print("Starting in 3s...")
time.sleep(3)

# Snap table before pick
move(HOME, 1000)
time.sleep(2.5)
img_before = snap("final_before")
lighter_loc = r2q(img_before, "Where is the lighter? Give pixel x,y. Reply: x y")
print("Lighter location:", lighter_loc)

# Execute full pick sequence
print("\nGRIP OPEN -> DESCEND TO PICK...")
move({**HOME, 6: 100}, 500)
time.sleep(0.8)
move(PICK, 1500)
time.sleep(4.0)
img_at_pick = snap("final_at_pick")
over = r2q(img_at_pick, "Is the robot gripper directly over or touching the lighter? Reply yes or no.")
print("Gripper over lighter:", over)

print("CLOSING GRIPPER...")
move({**PICK, 6: 550}, 800)
time.sleep(1.5)

print("LIFTING...")
move({1: 500, 2: 600, 3: 350, 4: 500, 5: 350, 6: 550}, 1200)
time.sleep(2.5)
img_lifted = snap("final_lifted")
grabbed = r2q(img_lifted, "Count how many lighters are on the table now vs before. Is the arm holding a lighter? Reply in one sentence.")
print("Result:", grabbed)

# Return home and open gripper
move(HOME, 1000)
time.sleep(1.5)
move({**HOME, 6: 100}, 500)

print("\n=== DONE ===")
print("If pick worked: update pick_table s1 to 500")
print("If pick missed: tell me which direction gripper was off")
