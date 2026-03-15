#!/usr/bin/env python3
"""Check serial ports on Pi and try reading servo positions via TTL serial."""
import paramiko

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux', timeout=15)

def ssh(cmd, timeout=12):
    _, o, e = c.exec_command(cmd, timeout=timeout)
    return o.read().decode().strip()

print("[serial ports]")
print(ssh("ls -la /dev/ttyUSB* /dev/ttyAMA* /dev/ttyS* /dev/serial* 2>/dev/null"))

print("\n[USB devices]")
print(ssh("lsusb 2>/dev/null"))

print("\n[HID devices]")
print(ssh("ls /dev/hidraw* 2>/dev/null"))

print("\n[xarm package info]")
print(ssh("cd /opt/neurolinux && source venv/bin/activate && python3 -c \"import xarm; print(xarm.__file__)\" 2>/dev/null"))

# Check what serial interface the controller board exposes
print("\n[dmesg USB]")
print(ssh("dmesg | grep -i 'usb\\|serial\\|tty\\|hid' | tail -20"))

c.close()
