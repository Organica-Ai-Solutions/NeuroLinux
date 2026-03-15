"""Debug the exact match logic on Pi."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

SCRIPT = '''
# Simulate the exact matching logic from cookoff.py
ACTION_MAP = {
    "pick_and_place": "/arm/pick_and_place",
    "full_demo":      "/arm/pick_and_place",
    "home":           "/arm/home",
    "wave":           "/arm/wave",
    "pick":           "/arm/named/pick_table",
    "inspect":        "/arm/named/inspect",
    "reach":          "/arm/named/reach_forward",
    "stop":           "/arm/stop",
}

test_actions = ["wave", "inspect", "pick_and_place", "home"]
for action in test_actions:
    action_lower = action.lower().strip()
    endpoint = None
    if action_lower in ACTION_MAP:
        endpoint = ACTION_MAP[action_lower]
        src = "EXACT"
    else:
        for keyword, ep in ACTION_MAP.items():
            if keyword in action_lower:
                endpoint = ep
                src = "SUBSTR"
                break
    print(f"  {action!r:20} -> {endpoint}  ({src})")

# Also test via actual NIS endpoint
import urllib.request, json
def post(path, body, timeout=5):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:8000"+path, data=data,
          headers={"Content-Type":"application/json"})
    r = urllib.request.urlopen(req, timeout=timeout)
    return json.loads(r.read())

print()
print("=== Simulation test (no arm movement) ===")
d = post("/cookoff/execute", {"action_plan": ["wave","inspect","pick_and_place","home"], "execute_arm": True, "simulation": True})
for r in d.get("results", []):
    print(f"  {r['step']}: {r['action']!r:20} endpoint={r.get('endpoint','N/A')}")
'''

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=20, allow_agent=False, look_for_keys=False)

sftp = c.open_sftp()
with sftp.open("/tmp/debug_match.py", "w") as f:
    f.write(SCRIPT)
sftp.close()

_, o, _ = c.exec_command("/opt/neurolinux/venv/bin/python3 /tmp/debug_match.py", timeout=15)
print(o.read().decode())
c.close()
