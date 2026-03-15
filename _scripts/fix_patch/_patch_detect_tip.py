#!/usr/bin/env python3
"""
Patch neurolinux_agent_read.py:
Replace /vision/detect_tip with frame-differencing version.
"""
import re

AGENT = r"C:\Users\DiegoTorres\Desktop\neurolinux_agent_read.py"

NEW_ENDPOINT = r'''

class DetectTipRequest(BaseModel):
    image_before: str = ""   # background frame (arm absent or at home)
    image_after:  str = ""   # frame with arm at target pose

@app.post("/vision/detect_tip")
async def vision_detect_tip(req: DetectTipRequest):
    """
    Gripper-tip detector for hand-eye calibration.

    If both image_before and image_after are provided: uses frame differencing
    to find exactly what changed (= the arm).  Returns lowest point of diff blob
    as the gripper tip.

    If only image_after is provided: falls back to HSV blob detection on
    the arm body colour.
    """
    if not CV2_AVAILABLE:
        return {"cx": 0, "cy": 0, "method": "cv2_unavailable"}
    try:
        import cv2
        import numpy as np
        import base64 as _b64

        def decode(b64: str):
            if not b64:
                return None
            raw = _b64.b64decode(b64)
            arr = np.frombuffer(raw, np.uint8)
            return cv2.imdecode(arr, cv2.IMREAD_COLOR)

        after = decode(req.image_after)
        if after is None:
            return {"cx": 0, "cy": 0, "method": "decode_failed"}

        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))

        # ── Method 1: frame differencing ────────────────────────────────────
        before = decode(req.image_before) if req.image_before else None
        if before is not None and before.shape == after.shape:
            gray_b = cv2.cvtColor(before, cv2.COLOR_BGR2GRAY)
            gray_a = cv2.cvtColor(after,  cv2.COLOR_BGR2GRAY)
            diff   = cv2.absdiff(gray_b, gray_a)
            _, mask = cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)
            mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  k)
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
            cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                       cv2.CHAIN_APPROX_SIMPLE)
            if cnts:
                # Use largest changed region
                c = max(cnts, key=cv2.contourArea)
                if cv2.contourArea(c) > 100:
                    pts = c.reshape(-1, 2)
                    # Gripper tip = lowest point (max y) of changed region
                    tip = pts[pts[:, 1].argmax()]
                    return {"cx": int(tip[0]), "cy": int(tip[1]),
                            "method": "frame_diff",
                            "area": int(cv2.contourArea(c))}

        # ── Method 2: blue chassis hue ───────────────────────────────────────
        hsv = cv2.cvtColor(after, cv2.COLOR_BGR2HSV)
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
                tip = pts[pts[:, 1].argmax()]
                return {"cx": int(tip[0]), "cy": int(tip[1]),
                        "method": "blue_hsv",
                        "area": int(cv2.contourArea(c))}

        # ── Method 3: grey arm body ──────────────────────────────────────────
        grey_lo = np.array([  0,  0,  30], np.uint8)
        grey_hi = np.array([180, 55, 160], np.uint8)
        mask2 = cv2.inRange(hsv, grey_lo, grey_hi)
        mask2 = cv2.morphologyEx(mask2, cv2.MORPH_OPEN,  k)
        mask2 = cv2.morphologyEx(mask2, cv2.MORPH_CLOSE, k)
        cnts2, _ = cv2.findContours(mask2, cv2.RETR_EXTERNAL,
                                    cv2.CHAIN_APPROX_SIMPLE)
        if cnts2:
            c2 = max(cnts2, key=cv2.contourArea)
            if cv2.contourArea(c2) > 200:
                pts = c2.reshape(-1, 2)
                tip = pts[pts[:, 1].argmax()]
                return {"cx": int(tip[0]), "cy": int(tip[1]),
                        "method": "grey_hsv",
                        "area": int(cv2.contourArea(c2))}

        return {"cx": 0, "cy": 0, "method": "not_found"}
    except Exception as e:
        return {"cx": 0, "cy": 0, "method": "error", "error": str(e)[:80]}

'''

src = open(AGENT, encoding="utf-8", errors="replace").read()

# Remove old detect_tip endpoint (everything from old class def to new @app route)
cleaned = re.sub(
    r'\nclass DetectTipRequest.*?@app\.post\("/vision/detect_tip"\).*?\n\n',
    "\n",
    src,
    flags=re.DOTALL,
)

# Insert before @app.post("/agent/chat")
m = re.search(r'@app\.post\("/agent/chat"\)', cleaned)
if not m:
    print("ERROR: anchor @app.post('/agent/chat') not found")
    exit(1)

pos = m.start()
patched = cleaned[:pos] + NEW_ENDPOINT + cleaned[pos:]
open(AGENT, "w", encoding="utf-8").write(patched)
print("Patched /vision/detect_tip with frame-differencing version")
