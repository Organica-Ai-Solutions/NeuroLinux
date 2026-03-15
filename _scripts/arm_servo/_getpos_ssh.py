#!/usr/bin/env python3
"""
Real-world approach (from DuaneOne/Hiwonder-LewanSoul-xArm-1S-Python-for-RPi-examples):
  - Physically move arm to desired position by hand (Program button = torque off)
  - Run this script to read all 6 servo positions via xarm serial library
  - Copy output into NAMED_POSITIONS

This is how every real team does it. The xarm PyPI package reads via USB serial,
not HID — so position feedback is available.
"""
import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

def ssh(cmd, timeout=12):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    out = o.read().decode().strip()
    err = e.read().decode().strip()
    return out, err

# Check if xarm package available
out, err = ssh("cd /opt/neurolinux && source venv/bin/activate && pip show xarm 2>&1 | head -3")
print("[xarm pkg]", out or err)

# Try reading positions — arm must be limp (torque off) or at a known position
script = """
import sys
sys.path.insert(0, '/opt/neurolinux/venv/lib/python3.11/site-packages')
try:
    import xarm
    arm = xarm.Controller('USB')
    positions = []
    for i in range(1, 7):
        p = arm.getPosition(i, False)
        positions.append(p)
        print(f's{i}: {p}')
    print('LIST:', positions)
    # Don't call servoOff — agent needs the arm
except Exception as ex:
    print('ERROR:', ex)
    import traceback
    traceback.print_exc()
"""

out, err = ssh(f"cd /opt/neurolinux && source venv/bin/activate && python3 -c '{script}'", timeout=15)
print("[positions]", out)
if err: print("[err]", err[:300])

c.close()
