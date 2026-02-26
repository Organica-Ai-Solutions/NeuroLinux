#!/usr/bin/env python3
"""Deploy camera_cosmos_pipeline.py fix to Pi and restart neurolinux-camera."""
import paramiko, os, sys

HOST = "neurolinux.local"
USER = "pi"
PASS = "neurolinux"

OVERLAY = r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=15)

def run(cmd):
    _, o, e = c.exec_command(cmd)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    if out: print("  ", out)
    if err: print("  ERR:", err)
    return out

print("[1/3] Uploading camera_cosmos_pipeline.py...")
sftp = c.open_sftp()
local = os.path.join(OVERLAY, "camera_cosmos_pipeline.py")
sftp.put(local, "/opt/neurolinux/camera_cosmos_pipeline.py")
sftp.close()
print(f"      {os.path.getsize(local)//1024}KB uploaded")

print("[2/3] Restarting neurolinux-camera service...")
run("sudo systemctl restart neurolinux-camera 2>&1 || true")
run("sleep 5")

print("[3/3] Checking status...")
run("sudo systemctl is-active neurolinux-camera")
run("curl -s http://localhost:8009/health")
run("sleep 3 && curl -s -o /dev/null -w '%{http_code} %{size_download}b' http://localhost:8009/snapshot")

print("\n=== Agent camera snapshot test ===")
run("curl -s http://localhost:8085/camera/snapshot.json | python3 -c \"import sys,json; d=json.load(sys.stdin); print('ok:', d.get('ok'), 'b64_len:', len(d.get('image_base64','x')))\"")

c.close()
print("\nDone.")
