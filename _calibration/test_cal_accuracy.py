"""
Test R2 gripper localization accuracy per arm position.
Moves arm to each position, captures image, asks R2 where gripper is.
"""
import urllib.request, json, time

AGENT = "http://192.168.1.163:8085"
R2    = "http://192.168.1.160:8101"

def post(url, body={}):
    req = urllib.request.Request(url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=15)
        return r.status, json.loads(r.read())
    except Exception as e:
        return 0, {"error": str(e)[:80]}

def get(url):
    try:
        r = urllib.request.urlopen(url, timeout=10)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)[:80]}

def snap():
    d = get(f"{AGENT}/camera/snapshot")
    return d.get("image_base64", "")

def ask_r2(img_b64, pos_name, hint):
    body = {
        "query": (
            f"Physical setup: xArm 6DOF robot on table. Camera faces arm from front. "
            f"Image size: 1280x720 pixels (x=0 left, x=1279 right, y=0 top, y=719 bottom). "
            f"{hint} "
            f"Find the GRIPPER TIP — the very tip of the mechanical claw at the end of the arm. "
            f"Ignore all table objects. Reply ONLY: gripper at [x, y]"
        ),
        "image_base64": img_b64,
        "max_tokens": 32,
        "use_think": False,
    }
    req = urllib.request.Request(f"{R2}/reason",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=15)
        d = json.loads(r.read())
        return d.get("response", ""), d.get("latency_ms", 0)
    except Exception as e:
        return f"ERR:{e}", 0

POSITIONS = [
    ("home",          "ARM IS AT HOME: standing fully upright. Gripper tip near TOP-CENTER, approx x=640 y=80-180."),
    ("inspect",       "ARM IS AT INSPECT: slightly bent, looking at table. Gripper center-frame, y=250-450."),
    ("pick_table",    "ARM IS AT PICK_TABLE: reaching DOWN to table. Gripper near table, y>400."),
    ("reach_forward", "ARM IS AT REACH_FORWARD: extending toward camera. Gripper center area."),
    ("reach_left",    "ARM IS AT REACH_LEFT: extending to LEFT side. Gripper on LEFT, x<500."),
    ("reach_right",   "ARM IS AT REACH_RIGHT: extending to RIGHT side. Gripper on RIGHT, x>700."),
    ("place_bin",     "ARM IS AT PLACE_BIN: reaching to LEFT BIN near table edge. Gripper lower-left, x<600 y>350."),
    ("wave_up",       "ARM IS AT WAVE_UP: arm raised UP. Gripper in upper frame, y<350."),
    ("wave_side",     "ARM IS AT WAVE_SIDE: arm raised up and to RIGHT. Gripper upper-right, x>400 y<400."),
]

print("=" * 60)
print("R2 GRIPPER LOCALIZATION ACCURACY TEST")
print("=" * 60)

results = []
for pos, hint in POSITIONS:
    # Move arm
    st, d = post(f"{AGENT}/arm/named/{pos}")
    if st not in (200, 201, 204):
        print(f"  {pos}: MOVE FAILED ({st}) {d}")
        continue
    time.sleep(2.5 if pos not in ("pick_table", "place_bin") else 3.0)

    # Capture
    img = snap()
    if not img:
        print(f"  {pos}: NO IMAGE")
        continue

    # Ask R2
    resp, lat = ask_r2(img, pos, hint)
    print(f"  {pos:16s}: {resp}  ({lat}ms)")
    results.append((pos, resp))

# Return home
post(f"{AGENT}/arm/home")

print("=" * 60)
print("SUMMARY — check zone consistency:")
for pos, resp in results:
    print(f"  {pos:16s}: {resp}")
