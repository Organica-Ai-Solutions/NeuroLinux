#!/usr/bin/env python3
"""
Install xarm package on Pi, then read servo positions.
Standard real-team approach: xarm.getPosition() via USB serial.
"""
import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

def ssh(cmd, timeout=30):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip(), e.read().decode().strip()

print("[1] Installing xarm package...")
out, err = ssh(
    "cd /opt/neurolinux && source venv/bin/activate && pip install xarm -q 2>&1 | tail -3",
    timeout=60
)
print("   ", out or err)

print("[2] Reading current servo positions...")

# Write script to file on Pi to avoid quoting issues
getpos_script = """import xarm, time
try:
    arm = xarm.Controller('USB')
    time.sleep(0.3)
    pos = [arm.getPosition(i, False) for i in range(1, 7)]
    print('POSITIONS:', pos)
    for i, p in enumerate(pos, 1):
        print(f's{i}: {p}')
except Exception as e:
    print('ERROR:', e)
    import traceback; traceback.print_exc()
"""
sftp = c.open_sftp()
with sftp.open('/tmp/getpos.py', 'w') as f:
    f.write(getpos_script)
sftp.close()

out, err = ssh(
    "cd /opt/neurolinux && source venv/bin/activate && python3 /tmp/getpos.py",
    timeout=15
)
print("   ", out)
if err: print("   ERR:", err[:200])

c.close()
