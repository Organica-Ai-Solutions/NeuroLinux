#!/usr/bin/env python3
"""
SSH into Pi and read current servo positions via HID.
The Hiwonder xArm HID supports a READ command (0x15) that returns
current servo positions. We send it and parse the response.
"""
import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

# Python script to run on Pi — reads servo positions via HID
script = '''
import hid, time, struct

XARM_VID = 0x0483
XARM_PID = 0x5750

try:
    dev = hid.Device(XARM_VID, XARM_PID)
except Exception as e:
    print(f"HID open failed: {e}")
    exit(1)

def read_positions():
    # Hiwonder read-position command: 0x55 0x55 len 0x15 n id1 id2 ... idN
    # Request positions for servos 1-6
    n = 6
    ids = [1, 2, 3, 4, 5, 6]
    data = [0x55, 0x55, n + 3, 0x15, n] + ids
    report = bytes([0x00]) + bytes(data) + bytes(64 - len(data))
    dev.write(report)
    time.sleep(0.08)
    resp = dev.read(64, timeout_ms=300)
    return resp

positions = {}
for attempt in range(3):
    resp = read_positions()
    if resp and len(resp) > 4 and resp[3] == 0x15:
        n = resp[4]
        offset = 5
        for i in range(n):
            if offset + 2 < len(resp):
                sid = resp[offset]
                pos = resp[offset+1] | (resp[offset+2] << 8)
                positions[sid] = pos
                offset += 3
        if positions:
            break
    time.sleep(0.1)

dev.close()

if positions:
    print("SERVO POSITIONS:")
    for k,v in sorted(positions.items()):
        print(f"  s{k}: {v}")
    # Also print as dict for easy copy
    d = "{" + ", ".join(f"{k}: {v}" for k,v in sorted(positions.items())) + "}"
    print(f"DICT: {d}")
else:
    print("No positions read (HID may be write-only on this firmware)")
    print("Raw response:", list(resp) if resp else "empty")
'''

_, o, e = c.exec_command(f'cd /opt/neurolinux && source venv/bin/activate && python3 -c \'{script}\'', timeout=15)
out = o.read().decode()
err = e.read().decode()
print(out)
if err: print("ERR:", err[:200])
c.close()
