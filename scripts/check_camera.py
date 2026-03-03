#!/usr/bin/env python3
"""Diagnose camera on Pi and fix camera_cosmos_pipeline.py if needed."""
import paramiko, sys

HOST = "neurolinux.local"
USER = "pi"
PASS = "neurolinux"

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(HOST, username=USER, password=PASS, timeout=10)

def run(cmd):
    _, o, e = c.exec_command(cmd)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out, err

print("=== v4l2 devices ===")
out, _ = run("v4l2-ctl --list-devices 2>/dev/null")
print(out)

print("\n=== video node types ===")
for n in range(0, 8):
    out, _ = run(f"v4l2-ctl -d /dev/video{n} --info 2>/dev/null | grep -E 'Driver|Card|Bus|Capture'")
    if out:
        print(f"/dev/video{n}:", out[:120])

print("\n=== libcamera capture test ===")
out, err = run("libcamera-jpeg -o /tmp/test.jpg --timeout 2000 2>&1 | tail -5")
print(out or err)

print("\n=== test.jpg size ===")
out, _ = run("ls -lh /tmp/test.jpg 2>/dev/null || echo 'no file'")
print(out)

print("\n=== camera_cosmos_pipeline backend ===")
out, _ = run("curl -s http://localhost:8009/health")
print(out)

c.close()
