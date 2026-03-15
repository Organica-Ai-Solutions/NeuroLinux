"""Probe Predict2 to find what image format it actually accepts."""
import urllib.request, json, base64, io

P2 = "http://192.168.1.160:8102"

def post(url, body, t=60):
    req = urllib.request.Request(url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=t)
        return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode()[:400]}
    except Exception as e:
        return 0, {"error": str(e)[:200]}

# Create a tiny 48x27 black test image
try:
    from PIL import Image
    img = Image.new("RGB", (848, 480), color=(30, 30, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode()
    print(f"Test image: 848x480 JPEG, b64 len={len(b64)}")
except ImportError:
    # Fallback: tiny 1x1 JPEG (hardcoded)
    b64 = "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAARC AABAAEDASIA"
    print(f"Using fallback 1x1 JPEG b64")

print("\n[1] Test with prompt only (no image):")
st, d = post(f"{P2}/video2world", {
    "prompt": "robotic arm picking up an object",
    "num_frames": 2,
    "num_inference_steps": 2,
    "height": 480, "width": 848,
})
print(f"  status={st} keys={list(d.keys()) if isinstance(d,dict) else type(d)}")
if "error" not in d:
    frames = d.get("frames_b64", [])
    video  = d.get("video_b64")
    print(f"  frames={len(frames)} video={'yes' if video else 'no'}")
    print(f"  all keys: {list(d.keys())}")

print("\n[2] Test with image_b64 (base64 JPEG):")
st, d = post(f"{P2}/video2world", {
    "prompt": "robotic arm picking up an object",
    "image_b64": b64,
    "num_frames": 2,
    "num_inference_steps": 2,
    "height": 480, "width": 848,
})
print(f"  status={st}")
if "error" in d:
    print(f"  error: {d['error'][:300]}")
else:
    frames = d.get("frames_b64", [])
    print(f"  frames={len(frames)} keys={list(d.keys())}")
