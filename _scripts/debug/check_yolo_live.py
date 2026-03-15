"""
Check YOLO live detections — saves annotated frame so you can see what the camera sees.
Run this with lights ON and red cube in front of the camera.
"""
import urllib.request, json, base64, urllib.parse, time

AGENT = "http://192.168.1.163:8085"
OUT   = r"C:\Users\DiegoTorres\Desktop\calibration_viz\yolo_live_check.jpg"
OUT_RAW = r"C:\Users\DiegoTorres\Desktop\calibration_viz\yolo_raw_check.jpg"

def get(url, t=12):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)[:120]}

SEP = "=" * 55
print(SEP)
print("YOLO LIVE CHECK — make sure lights are ON and cube is visible")
print(SEP)

# 1. Raw camera snapshot
d = get(f"{AGENT}/camera/snapshot", t=8)
raw_b64 = d.get("image_base64")
if raw_b64:
    with open(OUT_RAW, "wb") as f:
        f.write(base64.b64decode(raw_b64))
    print(f"\n✅ Raw frame saved → calibration_viz/yolo_raw_check.jpg  ({len(raw_b64)} bytes b64)")
else:
    print(f"\n❌ Camera snapshot failed: {d.get('error','?')}")

# 2. YOLO detect — cube + common demo objects
targets = "cube,red,bottle,mug,box,ball,object"
url = AGENT + "/vision/detect?targets=" + urllib.parse.quote(targets)
print(f"\nCalling /vision/detect?targets={targets} ...")
t0 = time.time()
d = get(url, t=15)
elapsed = round(time.time()-t0, 2)

if d.get("error"):
    print(f"❌ Error: {d['error']}")
else:
    print(f"\n  ok={d.get('ok')}  time={elapsed}s")
    print(f"  n_yolo={d.get('n_yolo')}  n_color={d.get('n_color')}  yolo_available={d.get('yolo_available')}")
    print(f"  scene_context: {d.get('scene_context','')[:120]}")
    print(f"\n  Detections:")
    dets = d.get("detections", [])
    if dets:
        for det in dets:
            print(f"    {det['label']:15} cx={det['cx']:4} cy={det['cy']:4} conf={det['conf']:.2f} src={det['source']}")
    else:
        print("    (none) — check that lights are ON and objects are in frame")

    # Save annotated image
    ann = d.get("annotated_b64")
    if ann:
        with open(OUT, "wb") as f:
            f.write(base64.b64decode(ann))
        print(f"\n  ✅ Annotated frame saved → calibration_viz/yolo_live_check.jpg")
        print(f"     Open this file to see what YOLO is detecting!")

print(SEP)
