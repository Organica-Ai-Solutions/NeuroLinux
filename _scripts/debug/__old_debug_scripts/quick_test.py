import urllib.request, json, time, base64

PI  = "http://192.168.1.163"
NIS = "http://192.168.1.160:8000"

def get(url, timeout=8):
    r = urllib.request.urlopen(url, timeout=timeout)
    return json.loads(r.read())

def post(url, body, timeout=20):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data,
          headers={"Content-Type":"application/json"}, method="POST")
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

print("\n=== NeuroLinux First Embodiment Test ===\n")

# 1. NIS Protocol
try:
    d = get(f"{NIS}/health")
    print(f"[OK] NIS Protocol v{d['version']} - {d['status']}")
except Exception as e:
    print(f"[FAIL] NIS Protocol: {e}")

# 2. Pi Core API
try:
    d = get(f"{PI}:8080/health")
    cam = "camera detected" if d.get("camera_detected") else "no camera"
    print(f"[OK] Pi Core API - {d['status']}, {cam}")
except Exception as e:
    print(f"[FAIL] Pi Core API: {e}")

# 3. NeuroHub UI
try:
    r = urllib.request.urlopen(f"{PI}:3000", timeout=5)
    print(f"[OK] NeuroHub Dashboard - HTTP {r.status}")
except Exception as e:
    print(f"[FAIL] NeuroHub UI: {e}")

# 4. Camera pipeline
try:
    d = get(f"{PI}:8009/health")
    backend = d.get("camera_backend", "?")
    res = d.get("resolution","?")
    print(f"[OK] Camera Pipeline - backend:{backend} {res}")
except Exception as e:
    print(f"[WARN] Camera pipeline (port 8009): {e}")

# 5. Pi xArm status
try:
    d = get(f"{PI}:8080/v4/xarm/status")
    print(f"[OK] xArm status: {d}")
except Exception as e:
    print(f"[INFO] xArm: {e}")

# 6. Snap frame from Pi camera and send to Cosmos
print("\n--- Camera -> Cosmos Pipeline ---")
try:
    # Try to grab snapshot from Pi camera
    r = urllib.request.urlopen(f"{PI}:8080/v4/camera/snapshot", timeout=10)
    jpg_bytes = r.read()
    b64 = base64.b64encode(jpg_bytes).decode()
    print(f"[OK] Camera snapshot captured: {len(jpg_bytes)//1024} KB")

    # Send to NIS Protocol Cosmos
    t0 = time.time()
    result = post(f"{NIS}/cookoff/robot-plan", {
        "image_base64": b64,
        "query": "What objects do you see? What action should the robot arm take?",
        "robot_state": {"joints": [0,0,0,0,0,0], "gripper": "open"}
    })
    elapsed = time.time() - t0
    print(f"[OK] Cosmos responded in {elapsed:.1f}s")
    recs = result.get("action_recommendations", [])
    if recs:
        print(f"[OK] Action recommendation: {recs[0]}")
    conf = result.get("combined_confidence", 0)
    print(f"[OK] Confidence: {conf:.0%}")

except Exception as e:
    print(f"[WARN] Camera->Cosmos: {e}")
    # Fallback: test with dummy image
    print("     Testing with synthetic frame...")
    TEST_B64 = "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/wAARCAABAAEDASIAAhEBAxEB/8QAFAABAAAAAAAAAAAAAAAAAAAACf/EABQQAQAAAAAAAAAAAAAAAAAAAAD/xAAUAQEAAAAAAAAAAAAAAAAAAAAA/8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAwDAQACEQMRAD8AJQAB/9k="
    try:
        t0 = time.time()
        result = post(f"{NIS}/cookoff/robot-plan", {
            "image_base64": TEST_B64,
            "query": "Test: what action should the robot arm take?",
        })
        elapsed = time.time() - t0
        recs = result.get("action_recommendations", [])
        print(f"[OK] Cosmos test: {elapsed:.1f}s, {len(recs)} recommendations")
        if recs:
            print(f"     Action: {recs[0]}")
    except Exception as e2:
        print(f"[FAIL] Cosmos: {e2}")

print("\n=== Summary ===")
print(f"Pi IP:           {PI.replace('http://', '')}")
print(f"NIS Protocol:    {NIS}")
print(f"NeuroHub:        {PI}:3000")
print(f"Camera Stream:   {PI}:8009/stream")
print(f"Pi API:          {PI}:8080")
print("\nPlug in xArm USB to activate arm control.")
print("Then run: python test_xarm.py\n")
