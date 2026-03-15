"""
Live-probe every Reason2 + Predict2 + Transfer25 endpoint.
Resolves $ref schemas, tests each route with real image input,
prints exact response shapes.
"""
import urllib.request, json, time

LOCAL = "http://localhost"
SEP   = "=" * 64

def get(url, t=8):
    try:
        r = urllib.request.urlopen(url, timeout=t)
        return r.status, json.loads(r.read())
    except Exception as e:
        return 0, {"error": str(e)[:120]}

def post(url, body, t=90):
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=t)
        return r.status, json.loads(r.read())
    except Exception as e:
        return 0, {"error": str(e)[:120]}

def resolve_schema(spec, schema):
    """Recursively resolve $ref in schema."""
    if "$ref" in schema:
        ref_path = schema["$ref"].lstrip("#/").split("/")
        node = spec
        for p in ref_path:
            node = node.get(p, {})
        return resolve_schema(spec, node)
    if "allOf" in schema:
        merged = {}
        for s in schema["allOf"]:
            merged.update(resolve_schema(spec, s).get("properties", {}))
        return {"properties": merged}
    return schema

# Grab live camera frame
_, sd = get("http://192.168.1.163:8085/camera/snapshot", t=6)
img = sd.get("image_base64", "")
print(f"Camera frame: {len(img)} chars")
print()

# ── REASON2 ───────────────────────────────────────────────────────────────────
print(SEP)
print("REASON2 :8100  — Testing all endpoints")
print(SEP)

_, spec = get(f"{LOCAL}:8100/openapi.json")
components = spec.get("components", {}).get("schemas", {})

TASK = "pick up the red cube and place it in the bin to the right"

# /reason
print("\n--- /reason ---")
st, d = post(f"{LOCAL}:8100/reason", {
    "query": TASK, "image_base64": img, "max_tokens": 200, "use_think": True
})
print(f"  status={st}  keys={list(d.keys())}")
print(f"  reasoning: {str(d.get('reasoning',''))[:200]}")
print(f"  answer:    {str(d.get('answer',''))[:150]}")
print(f"  confidence={d.get('confidence')}  latency_ms={d.get('latency_ms')}")

# /robot-plan
print("\n--- /robot-plan ---")
st, d = post(f"{LOCAL}:8100/robot-plan", {
    "command": TASK, "robot_type": "xarm", "image_base64": img
})
print(f"  status={st}  keys={list(d.keys())}")
print(f"  action:     {str(d.get('action',''))[:120]}")
print(f"  action_plan:{d.get('action_plan')}")
print(f"  trajectory: {str(d.get('trajectory',''))[:80]}")
print(f"  safe:       {d.get('safe_to_execute')}  confidence={d.get('confidence')}")

# /trajectory
print("\n--- /trajectory ---")
st, d = post(f"{LOCAL}:8100/trajectory", {
    "task": TASK, "robot_type": "xarm", "image_base64": img
})
print(f"  status={st}  keys={list(d.keys())}")
print(f"  trajectory: {json.dumps(d.get('trajectory',{}))[:300]}")

# /goal-verify
print("\n--- /goal-verify ---")
st, d = post(f"{LOCAL}:8100/goal-verify", {
    "goal": "The red cube is in the bin", "image_base64": img,
    "last_action": "pick_and_place"
})
print(f"  status={st}  keys={list(d.keys())}")
print(f"  result: {json.dumps(d.get('result',{}))[:200]}")

# /plausibility
print("\n--- /plausibility ---")
st, d = post(f"{LOCAL}:8100/plausibility", {
    "description": "The robot arm moves from home to pick position in 1.5 seconds",
    "image_base64": img, "context": "xarm 6DOF robot, table workspace"
})
print(f"  status={st}  keys={list(d.keys())}")
print(f"  result: {json.dumps(d.get('result', d))[:300]}")


# ── PREDICT2 ──────────────────────────────────────────────────────────────────
print()
print(SEP)
print("PREDICT2 :8200  — Testing all endpoints")
print(SEP)

# /text2image
print("\n--- /text2image ---")
st, d = post(f"{LOCAL}:8200/text2image", {
    "prompt": "robot arm workspace, red cube on wooden table, top-down view",
    "width": 848, "height": 480
})
print(f"  status={st}  keys={list(d.keys())}")
img2 = d.get("image_b64", d.get("image", ""))
print(f"  image: {len(img2)} chars")
print(f"  extra: { {k:v for k,v in d.items() if k not in ('image_b64','image')} }")

# /video2world (9 frames)
print("\n--- /video2world (9 frames) ---")
t0 = time.time()
st, d = post(f"{LOCAL}:8200/video2world", {
    "image_b64": img, "prompt": TASK, "num_frames": 9
})
print(f"  status={st}  {round(time.time()-t0,1)}s  keys={list(d.keys())}")
print(f"  frames={d.get('num_frames')}  fps={d.get('fps')}  res={d.get('resolution')}")
vid = d.get("video_b64",""); frame1 = d.get("first_frame_b64","")
print(f"  video_b64:       {len(vid)} chars")
print(f"  first_frame_b64: {len(frame1)} chars")
print(f"  extra: { {k:v for k,v in d.items() if k not in ('video_b64','first_frame_b64','image_b64')} }")


# ── TRANSFER25 ────────────────────────────────────────────────────────────────
print()
print(SEP)
print("TRANSFER25 :8300  — Testing all endpoints")
print(SEP)

# /demos
print("\n--- /demos ---")
st, d = get(f"{LOCAL}:8300/demos")
print(f"  status={st}  {json.dumps(d)[:300]}")

# /transfer (synchronous)
print("\n--- /transfer (edge, sync) ---")
t0 = time.time()
st, d = post(f"{LOCAL}:8300/transfer", {
    "type": "edge", "strength": 0.7,
    "source_image": img
})
print(f"  status={st}  {round(time.time()-t0,1)}s  keys={list(d.keys())}")
out_img = d.get("result_image", d.get("image", d.get("output_image", "")))
print(f"  result_image: {len(out_img)} chars")
print(f"  extra: { {k:v for k,v in d.items() if k not in ('result_image','image','output_image')} }")

# /transfer/submit (async)
print("\n--- /transfer/submit (depth, async) ---")
st, d = post(f"{LOCAL}:8300/transfer/submit", {
    "type": "depth", "strength": 0.8,
    "source_image": img
})
print(f"  status={st}  keys={list(d.keys())}  -> {d}")
job_id = d.get("job_id","")

if job_id:
    print(f"\n--- /transfer/status/{job_id} ---")
    for _ in range(10):
        time.sleep(3)
        st2, d2 = get(f"{LOCAL}:8300/transfer/status/{job_id}")
        status = d2.get("status","?")
        print(f"  [{_*3}s] status={st2}  job={status}  keys={list(d2.keys())}")
        if status in ("complete","done","finished","failed"):
            out = d2.get("result_image", d2.get("image",""))
            print(f"  result: {len(out)} chars")
            break

print()
print(SEP)
print("PROBE COMPLETE")
print(SEP)
