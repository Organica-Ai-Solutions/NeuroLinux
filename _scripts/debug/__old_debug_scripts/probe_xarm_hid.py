"""
Probe the Hiwonder xArm HID interface to understand the protocol.
VID:0483 PID:5750 -> /dev/hidraw3
"""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=20):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Check HID devices
print("=== HID devices ===")
print(run("ls -la /dev/hidraw* /dev/hiddev* 2>/dev/null"))
print(run("cat /sys/class/hidraw/hidraw3/device/uevent 2>/dev/null"))

# Check HID descriptor
print("\n=== HID descriptor ===")
print(run("python3 -c \"f=open('/sys/bus/hid/devices/0003:0483:5750.0004/report_descriptor','rb');d=f.read();print('len:',len(d),'hex:',d.hex()[:100])\" 2>/dev/null"))

# Check permissions
print("\n=== hidraw3 permissions ===")
print(run("ls -la /dev/hidraw3"))
print(run("groups pi"))

# Add pi to hidraw group if needed
print("\n=== Ensuring pi can read hidraw3 ===")
print(run("sudo chmod 666 /dev/hidraw3 2>/dev/null && echo OK"))

# Try to read from hidraw3 (non-blocking, 0.5 sec)
print("\n=== Read test from hidraw3 ===")
r = run("""python3 -c "
import os, select
fd = os.open('/dev/hidraw3', os.O_RDWR | os.O_NONBLOCK)
# First try just reading what's there
r, _, _ = select.select([fd], [], [], 0.3)
if r:
    data = os.read(fd, 64)
    print('Read:', data.hex())
else:
    print('No data pending on hidraw3')
os.close(fd)
" 2>/dev/null""")
print(r)

# Write the LX-16A SERVO_MOVE command for servo 1 to 90 degrees (500ms)
# angle 90 -> pos = int(90/240*1000) = 375 = 0x0177
# packet: [0x55, 0x55, servo_id=1, len=7, cmd=0x01, pos_low, pos_high, time_low, time_high, checksum]
# checksum = (~(1 + 7 + 1 + 0x77 + 0x01 + 0xF4 + 0x01)) & 0xFF
print("\n=== Test write: servo 1 to 90 degrees ===")
r = run("""python3 << 'PYEOF'
import os, time

servo_id = 1
angle_deg = 90
time_ms = 1000

# LX-16A protocol: position range 0-1000 maps to 0-240 degrees
pos = int(angle_deg * 1000 / 240)
print(f'Servo {servo_id} -> {angle_deg} deg = pos {pos} (0x{pos:04X})')

# Build LX-16A SERVO_MOVE_TIME_WRITE packet
# [0x55, 0x55, ID, LEN, CMD, POS_L, POS_H, TIME_L, TIME_H, CHECKSUM]
data = bytes([
    0x55, 0x55,           # header
    servo_id,             # servo ID
    7,                    # length = 5 params + 2
    0x01,                 # SERVO_MOVE_TIME_WRITE
    pos & 0xFF,           # position low
    (pos >> 8) & 0xFF,    # position high
    time_ms & 0xFF,       # time low  
    (time_ms >> 8) & 0xFF,# time high
])
checksum = (~sum(data[2:]) & 0xFF)
packet = data + bytes([checksum])
print(f'Packet ({len(packet)} bytes): {packet.hex()}')

# Pad to 64 bytes for HID
hid_pkt = packet + bytes(64 - len(packet))

try:
    fd = os.open('/dev/hidraw3', os.O_RDWR | os.O_NONBLOCK)
    n = os.write(fd, hid_pkt)
    print(f'Wrote {n} bytes to /dev/hidraw3')
    time.sleep(0.2)
    os.close(fd)
    print('Command sent! If arm moved -> HID protocol confirmed')
except Exception as e:
    print(f'Error: {e}')
PYEOF""", timeout=15)
print(r)

print("\n=== Also try raw 10-byte write (no padding) ===")
r = run("""python3 << 'PYEOF'
import os, time

servo_id = 1
pos = 375  # 90 degrees
time_ms = 1000

data = bytes([0x55, 0x55, servo_id, 7, 0x01,
              pos & 0xFF, (pos >> 8) & 0xFF,
              time_ms & 0xFF, (time_ms >> 8) & 0xFF])
checksum = (~sum(data[2:]) & 0xFF)
packet = data + bytes([checksum])
print(f'10-byte packet: {packet.hex()}')

try:
    fd = os.open('/dev/hidraw3', os.O_RDWR)  # blocking mode
    n = os.write(fd, packet)
    print(f'Wrote {n} bytes')
    time.sleep(0.3)
    os.close(fd)
except Exception as e:
    print(f'Error: {e}')
PYEOF""", timeout=15)
print(r)

print("\n=== Check hidapi package ===")
print(run("/opt/neurolinux/venv/bin/pip show hid hidapi 2>/dev/null | head -10"))
print(run("find / -name 'hid.cpython*' 2>/dev/null | head -3"))

# Check if there's a existing driver on Pi
print("\n=== Existing xarm code on Pi ===")
print(run("find /opt/neurolinux -name '*xarm*' -o -name '*arm*' 2>/dev/null | grep -v __pycache__"))
print(run("find / -path '*/hiwonder*' -name '*.py' 2>/dev/null | head -5"))

ssh.close()
