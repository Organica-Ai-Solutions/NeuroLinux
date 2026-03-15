import requests, json

r = requests.get("http://localhost:8200/openapi.json", timeout=5)
schema = r.json()
comp = schema.get("components", {}).get("schemas", {})
v2wreq = comp.get("V2WReq", {})
print("=== V2WReq fields ===")
print(json.dumps(v2wreq, indent=2))

# Also try a working call with a synthetic 1x1 image
import base64
from PIL import Image
import io
img = Image.new("RGB", (848, 480), color=(100, 120, 140))
buf = io.BytesIO()
img.save(buf, format="JPEG")
img_b64 = base64.b64encode(buf.getvalue()).decode()

print("\n=== Testing with synthetic image ===")
r2 = requests.post("http://localhost:8200/video2world",
    json={"prompt": "robot arm workspace", "image_b64": img_b64,
          "num_frames": 2, "num_inference_steps": 5, "fps": 10},
    timeout=60)
print("status:", r2.status_code)
d = r2.json()
print("ok:", d.get("ok"))
print("error:", d.get("error", "none"))
print("keys:", list(d.keys()))
print("video_b64 len:", len(d.get("video_b64", d.get("video_base64", ""))))
