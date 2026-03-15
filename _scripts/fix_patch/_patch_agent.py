#!/usr/bin/env python3
"""Patch neurolinux_agent_read.py: add /vision/detect_tip endpoint."""
import re, sys

AGENT = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"

NEW_ENDPOINT = r'''

class DetectTipRequest(BaseModel):
    image_base64: str

@app.post("/vision/detect_tip")
async def vision_detect_tip(req: DetectTipRequest):
    """
    OpenCV gripper-tip detector for hand-eye calibration.
    Finds the lowest point of the arm body in the image (gripper tip).
    Returns {cx, cy, method} or {cx:0, cy:0} if not found.
    """
    if not CV2_AVAILABLE:
        return {"cx": 0, "cy": 0, "method": "cv2_unavailable"}
    try:
        import cv2
        import numpy as np
        import base64 as _b64
        raw   = _b64.b64decode(req.image_base64)
        arr   = np.frombuffer(raw, np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return {"cx": 0, "cy": 0, "method": "decode_failed"}
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        k   = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))

        # Pass 1: bright blue (xArm LED/chassis hue 100-140)
        blue_lo = np.array([ 95,  60,  80], np.uint8)
        blue_hi = np.array([140, 255, 255], np.uint8)
        mask = cv2.inRange(hsv, blue_lo, blue_hi)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  k)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            c = max(cnts, key=cv2.contourArea)
            if cv2.contourArea(c) > 30:
                pts = c.reshape(-1, 2)
                tip = pts[pts[:, 1].argmax()]   # lowest point = gripper tip
                return {"cx": int(tip[0]), "cy": int(tip[1]), "method": "blue_contour",
                        "area": int(cv2.contourArea(c))}

        # Pass 2: grey arm body (low saturation, mid value)
        grey_lo = np.array([  0,  0,  30], np.uint8)
        grey_hi = np.array([180, 60, 160], np.uint8)
        mask2 = cv2.inRange(hsv, grey_lo, grey_hi)
        mask2 = cv2.morphologyEx(mask2, cv2.MORPH_OPEN,  k)
        mask2 = cv2.morphologyEx(mask2, cv2.MORPH_CLOSE, k)
        cnts2, _ = cv2.findContours(mask2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if cnts2:
            c2 = max(cnts2, key=cv2.contourArea)
            if cv2.contourArea(c2) > 200:
                pts = c2.reshape(-1, 2)
                tip = pts[pts[:, 1].argmax()]
                return {"cx": int(tip[0]), "cy": int(tip[1]), "method": "grey_contour",
                        "area": int(cv2.contourArea(c2))}

        return {"cx": 0, "cy": 0, "method": "not_found"}
    except Exception as e:
        return {"cx": 0, "cy": 0, "method": "error", "error": str(e)[:80]}

'''

src = open(AGENT, encoding="utf-8", errors="replace").read()

# Insert before @app.post("/agent/chat")
m = re.search(r'@app\.post\("/agent/chat"\)', src)
if not m:
    print("ERROR: could not find @app.post('/agent/chat') anchor")
    sys.exit(1)

# Check if already patched
if "/vision/detect_tip" in src:
    print("Already patched — skipping")
    sys.exit(0)

pos = m.start()
patched = src[:pos] + NEW_ENDPOINT + src[pos:]
open(AGENT, "w", encoding="utf-8").write(patched)
print(f"Patched: inserted /vision/detect_tip before @app.post('/agent/chat') at offset {pos}")
