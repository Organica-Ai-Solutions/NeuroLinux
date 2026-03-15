import json, urllib.request

NIS = "http://192.168.1.163:8000"

def shell(cmd, timeout=15):
    req = urllib.request.Request(NIS + "/system/shell",
        data=json.dumps({"cmd": cmd}).encode(),
        headers={"Content-Type": "application/json"})
    r = json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    return (r.get("stdout") or r.get("output") or "") + (r.get("stderr") or "")

# Check the actual service working directory
print("=== systemd service WorkingDirectory ===")
print(shell("systemctl show nis-protocol -p WorkingDirectory"))

print("\n=== what process runs NIS? ===")
print(shell("ps aux | grep main_pi | grep -v grep | head -5"))

print("\n=== which dir has our files? ===")
print(shell("ls /opt/nis-protocol/routes/ 2>/dev/null | head -5"))
print(shell("ls /opt/neurolinux/NIS_Protocol/routes/ 2>/dev/null | head -5"))
print(shell("find /opt -name 'v4_features.py' 2>/dev/null"))
print(shell("find /home -name 'v4_features.py' 2>/dev/null"))

print("\n=== grep can/status in NIS dirs ===")
print(shell("grep -r 'can/status' /opt/nis-protocol/routes/ 2>/dev/null | head -5"))
print(shell("grep -r 'can/status' /opt/neurolinux/ 2>/dev/null | head -5"))
