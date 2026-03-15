#!/usr/bin/env python3
"""Poll calibration status until complete, then print full results."""
import paramiko, json, time, urllib.request

def pi_ssh(cmd, timeout=20):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect("192.168.1.163", username="neurolinux", password="neurolinux",
              timeout=12, allow_agent=False, look_for_keys=False)
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode()
    c.close()
    return out

# Poll calibration status over HTTP
print("Waiting for calibration v2 to complete...")
for i in range(60):
    time.sleep(5)
    try:
        r = urllib.request.urlopen("http://192.168.1.163:8000/calibration/status", timeout=6)
        d = json.loads(r.read())
        status = d.get("status", "?")
        calibrated = d.get("calibrated", 0)
        total = d.get("total", 0)
        live = d.get("live", 0)
        print(f"  [{i*5:3}s] status={status}  calibrated={calibrated}/{total}  live={live}")
        if status == "complete":
            print()
            print("=" * 65)
            print("  CALIBRATION v2 RESULTS")
            print("=" * 65)
            for name, p in d.get("positions", {}).items():
                src  = p.get("source", "?")
                cx, cy = p.get("cx", 0), p.get("cy", 0)
                zone = p.get("zone", "?")
                r2   = p.get("r2")
                yolo = p.get("yolo")
                icon = {"live_hybrid": "🟢", "live_reason2": "🔵",
                        "live_yolo": "🟣", "fallback": "🟡"}.get(src, "⚪")
                detail = ""
                if src == "live_hybrid" and r2 and yolo:
                    detail = f"R2={r2}  YOLO={yolo[:2]}"
                elif src == "live_reason2" and r2:
                    detail = f"R2={r2}"
                elif src == "live_yolo" and yolo:
                    detail = f"YOLO={yolo}"
                print(f"  {icon} {name:15} [{cx:4},{cy:3}]  {zone:22}  {src:15}  {detail}")
            print()
            live_total = sum(1 for p in d["positions"].values() if p.get("source","").startswith("live"))
            print(f"  Live: {live_total}/9   Fallback: {9-live_total}/9")
            break
    except Exception as ex:
        print(f"  [{i*5:3}s] poll error: {ex}")

# Show Pi logs
print()
print("Pi NIS logs (calibration):")
try:
    logs = pi_ssh(
        "journalctl -u nis-protocol --no-pager -n 120 "
        "--since '15 minutes ago' 2>/dev/null | "
        "grep -iE 'Auto-cal|v2 start|v2 complete|YOLO|source=|live|hybrid|fallback|safety'",
        timeout=25
    )
    print(logs[:3000])
except Exception as ex:
    print(f"  log fetch error: {ex}")
