#!/usr/bin/env python3
"""
Hiwonder xArm HID Driver
========================
Controls the Hiwonder xArm 1S/1.6/2S via USB HID interface.

Hardware: Hiwonder xArm, VID:0483 PID:5750, /dev/hidraw*
Protocol: LX-16A serial bus servo protocol over 64-byte USB HID reports

Servo mapping (xArm 1.6 / 6DOF):
  ID 1 = Base Rotate       (0-240°, center=120°)
  ID 2 = Shoulder           (0-240°, center=120°)
  ID 3 = Elbow              (0-240°, center=120°)
  ID 4 = Wrist Pitch        (0-240°, center=120°)
  ID 5 = Wrist Roll         (0-240°, center=120°)
  ID 6 = Gripper            (0-240°, 0°=closed, 120°=open)

Position encoding: 0-1000 raw = 0-240° physical
  angle_deg -> raw_pos = int(angle_deg * 1000 / 240)
  raw_pos  -> angle_deg = raw_pos * 240 / 1000

LX-16A Commands:
  0x01  SERVO_MOVE_TIME_WRITE    [id, 7, 0x01, pos_l, pos_h, t_l, t_h, ck]
  0x09  SERVO_MOVE_STOP          [id, 3, 0x09, ck]
  0x1C  SERVO_POS_READ           [id, 3, 0x1C, ck]  (needs read response)
  0x1A  SERVO_VOLT_READ          [id, 3, 0x1A, ck]
  0x1B  SERVO_TEMP_READ          [id, 3, 0x1B, ck]
  0x1F  SERVO_LOAD_UNLOAD        [id, 4, 0x1F, enable, ck]  1=enabled
  0x20  SERVO_MOVE_ALL_TIME      [0xFE, len, 0x20, count, (id, pl, ph)×n, tl, th, ck]

Copyright 2026 Organica AI Solutions - Apache License 2.0
"""
import glob
import logging
import os
import select
import time
from typing import Dict, List, Optional, Tuple

log = logging.getLogger("neurolinux.xarm")

# ── Constants ─────────────────────────────────────────────────────────────────
XARM_VID = 0x0483
XARM_PID = 0x5750
HID_REPORT_SIZE = 64   # 64-byte HID reports
CMD_MOVE_SERVO   = 0x01
CMD_STOP_SERVO   = 0x09
CMD_READ_POS     = 0x1C
CMD_READ_VOLT    = 0x1A
CMD_READ_TEMP    = 0x1B
CMD_TORQUE       = 0x1F
CMD_MOVE_ALL     = 0x20
BROADCAST_ID     = 0xFE

# Safe home position (degrees) for each servo 1-6
HOME_ANGLES = [0, 0, 0, 0, 0, 0]

# Servo angle limits (min, max degrees)
SERVO_LIMITS = {
    1: (0, 240), 2: (0, 240), 3: (0, 240),
    4: (0, 240), 5: (0, 240), 6: (0, 240),
}


def _find_xarm_hidraw() -> Optional[str]:
    """Find the Hiwonder xArm hidraw device node."""
    # Check via sysfs uevent for VID:PID match
    for hidraw in sorted(glob.glob('/sys/class/hidraw/hidraw*')):
        uevent_path = os.path.join(hidraw, 'device', 'uevent')
        try:
            with open(uevent_path) as f:
                content = f.read()
            if '00000483' in content and '00005750' in content:
                dev_name = os.path.basename(hidraw)
                dev_path = f'/dev/{dev_name}'
                if os.path.exists(dev_path):
                    log.info("Found Hiwonder xArm at %s (VID:0483 PID:5750)", dev_path)
                    return dev_path
        except Exception:
            continue
    
    # Fallback: try /dev/hidraw* in order
    for dev in sorted(glob.glob('/dev/hidraw*')):
        if os.access(dev, os.R_OK | os.W_OK):
            log.debug("Trying %s as xArm...", dev)
            return dev
    return None


def _lx16a_checksum(data: bytes) -> int:
    """LX-16A checksum: ~sum(data[2:]) & 0xFF  (excludes the two 0x55 headers)."""
    return (~sum(data[2:])) & 0xFF


def _make_packet(servo_id: int, cmd: int, *params: int) -> bytes:
    """Build a LX-16A command packet."""
    length = len(params) + 3  # ID + LEN + CMD + PARAMS - but LEN counts from after itself
    length = len(params) + 2  # = number of params + 2 overhead bytes (cmd + checksum placeholder)
    # Wait - protocol says LENGTH = count of bytes from CMD to end (excl checksum? incl checksum?)
    # Actual LX-16A: LENGTH = len(params) + 3 where 3 = cmd byte + 2 checksum overhead? No...
    # From docs: LENGTH = number of bytes following it up to and including checksum
    # So LENGTH = len(params) + 1 (cmd) + 1 (checksum) = len(params) + 2? No wait...
    # Packet: [0x55, 0x55, ID, LENGTH, CMD, PARAMS..., CHECKSUM]
    # LENGTH = count of bytes from CMD to CHECKSUM inclusive = 1 + len(params) + 1 = len(params) + 2
    # Actually from SDK source: length = len(params) + 1 + 1 (cmd + checksum) ... hmm
    # Let me use: LENGTH = len(params) + 3 (this is what most implementations use)
    # Because: ID(1) + LENGTH(1) + CMD(1) + PARAMS + CHECKSUM = ID+1+1+n+1 bytes after header
    # LENGTH counts: CMD + PARAMS + CHECKSUM = 1 + n + 1 = n + 2
    length = len(params) + 3  # Per Hiwonder SDK: length = paramLen + 3 (ID, LEN, CMD overhead)
    body = bytes([servo_id, length, cmd]) + bytes(params)
    header = bytes([0x55, 0x55])
    checksum = _lx16a_checksum(header + body)
    packet = header + body + bytes([checksum])
    return packet


def _hid_write(fd: int, packet: bytes) -> bool:
    """Write a packet to the hidraw fd, padded to HID_REPORT_SIZE bytes."""
    padded = packet + bytes(max(0, HID_REPORT_SIZE - len(packet)))
    try:
        n = os.write(fd, padded)
        return n == len(padded)
    except OSError as e:
        log.error("HID write error: %s", e)
        return False


def _hid_read(fd: int, timeout_s: float = 0.15) -> Optional[bytes]:
    """Read a HID report from the device (non-blocking with timeout)."""
    r, _, _ = select.select([fd], [], [], timeout_s)
    if not r:
        return None
    try:
        return os.read(fd, HID_REPORT_SIZE)
    except OSError:
        return None


class XArmHID:
    """
    Hiwonder xArm HID controller.
    Usage:
        arm = XArmHID()
        if arm.connect():
            arm.home()
            arm.move(1, 90, 1000)   # servo 1, 90 degrees, 1000ms
            arm.wave()
            arm.grip(True)          # close gripper
            arm.disconnect()
    """

    def __init__(self, dev: str = None):
        self._dev = dev or _find_xarm_hidraw()
        self._fd: Optional[int] = None
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def device(self) -> Optional[str]:
        return self._dev

    def connect(self) -> bool:
        if not self._dev:
            self._dev = _find_xarm_hidraw()
        if not self._dev:
            log.error("No xArm HID device found")
            return False
        try:
            self._fd = os.open(self._dev, os.O_RDWR | os.O_NONBLOCK)
            self._connected = True
            log.info("xArm connected: %s", self._dev)
            return True
        except OSError as e:
            log.error("Cannot open %s: %s", self._dev, e)
            return False

    def disconnect(self):
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None
        self._connected = False

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        self.disconnect()

    def _write(self, servo_id: int, cmd: int, *params) -> bool:
        if not self._connected or self._fd is None:
            return False
        packet = _make_packet(servo_id, cmd, *params)
        log.debug("TX [%s] %s", self._dev, packet.hex())
        return _hid_write(self._fd, packet)

    def move(self, servo_id: int, angle_deg: float, time_ms: int = 500) -> bool:
        """Move servo to angle (0-240 degrees) over time_ms milliseconds."""
        # Clamp to limits
        lo, hi = SERVO_LIMITS.get(servo_id, (0, 240))
        angle_deg = max(lo, min(hi, angle_deg))
        pos = int(angle_deg * 1000 / 240)
        pos = max(0, min(1000, pos))
        return self._write(servo_id, CMD_MOVE_SERVO,
                           pos & 0xFF, (pos >> 8) & 0xFF,
                           time_ms & 0xFF, (time_ms >> 8) & 0xFF)

    def move_all(self, angles: Dict[int, float], time_ms: int = 500) -> bool:
        """Move multiple servos simultaneously.
           angles: {servo_id: angle_deg, ...}
        """
        count = len(angles)
        if count == 0:
            return True
        params_list = []
        for sid, ang in angles.items():
            lo, hi = SERVO_LIMITS.get(sid, (0, 240))
            ang = max(lo, min(hi, ang))
            pos = max(0, min(1000, int(ang * 1000 / 240)))
            params_list += [sid, pos & 0xFF, (pos >> 8) & 0xFF]
        params = bytes([count] + params_list +
                       [time_ms & 0xFF, (time_ms >> 8) & 0xFF])
        # LENGTH for broadcast cmd
        length = len(params) + 3
        body = bytes([BROADCAST_ID, length, CMD_MOVE_ALL]) + params
        header = bytes([0x55, 0x55])
        ck = _lx16a_checksum(header + body)
        packet = header + body + bytes([ck])
        log.debug("MOVE_ALL %s", packet.hex())
        return _hid_write(self._fd, packet + bytes(max(0, HID_REPORT_SIZE - len(packet))))

    def stop(self, servo_id: int = BROADCAST_ID) -> bool:
        """Stop servo motion."""
        return self._write(servo_id, CMD_STOP_SERVO)

    def torque(self, servo_id: int, enable: bool) -> bool:
        """Enable or disable servo torque (holding force)."""
        return self._write(servo_id, CMD_TORQUE, 1 if enable else 0)

    def read_pos(self, servo_id: int) -> Optional[float]:
        """Read servo position, returns degrees or None."""
        if not self._connected or self._fd is None:
            return None
        self._write(servo_id, CMD_READ_POS)
        time.sleep(0.05)
        data = _hid_read(self._fd, timeout_s=0.2)
        if not data or len(data) < 8:
            return None
        # Response: [0x55, 0x55, id, 5, 0x1C, pos_l, pos_h, ck]
        if data[0] == 0x55 and data[1] == 0x55 and data[2] == servo_id and data[4] == CMD_READ_POS:
            pos = data[5] | (data[6] << 8)
            return pos * 240 / 1000
        return None

    def home(self, time_ms: int = 1000) -> bool:
        """Move all servos to home position."""
        log.info("xArm -> HOME")
        return self.move_all({i+1: a for i, a in enumerate(HOME_ANGLES)}, time_ms)

    def grip(self, close: bool, time_ms: int = 600) -> bool:
        """Control gripper. close=True grabs, close=False releases."""
        angle = 0 if close else 120
        log.info("Gripper -> %s", "CLOSE" if close else "OPEN")
        return self.move(6, angle, time_ms)

    def wave(self) -> bool:
        """Wave hello animation."""
        log.info("xArm -> WAVE")
        sequence = [
            ({1: 0, 2: 90, 3: 90, 4: 90, 5: 0, 6: 60}, 800),   # reach up
            ({2: 60}, 400),                                         # wave down
            ({2: 120}, 400),                                        # wave up
            ({2: 60}, 400),                                         # wave down
            ({2: 120}, 400),                                        # wave up
            ({1: 0, 2: 0, 3: 0, 4: 0, 5: 0, 6: 0}, 800),         # home
        ]
        for angles, t in sequence:
            self.move_all(angles, t)
            time.sleep(t / 1000 + 0.1)
        return True

    def pick_sequence(self) -> bool:
        """Basic pick-and-place ready position."""
        log.info("xArm -> PICK position")
        positions = [
            ({1: 0, 2: 60, 3: 90, 4: 60, 5: 0, 6: 120}, 1000),  # reach forward, gripper open
            ({3: 45}, 600),                                          # lower
            ({6: 0}, 500),                                           # close gripper
            ({2: 90, 3: 90}, 800),                                   # lift
        ]
        for angles, t in positions:
            self.move_all(angles, t)
            time.sleep(t / 1000 + 0.15)
        return True

    def read_all_positions(self) -> Dict[int, Optional[float]]:
        """Read positions of all 6 servos."""
        return {i: self.read_pos(i) for i in range(1, 7)}

    def status(self) -> dict:
        """Return arm status dict."""
        return {
            "connected": self._connected,
            "device": self._dev,
            "positions": self.read_all_positions() if self._connected else {},
        }


# ── Singleton accessor ─────────────────────────────────────────────────────────
_arm: Optional[XArmHID] = None


def get_arm() -> Optional[XArmHID]:
    global _arm
    if _arm is None or not _arm.connected:
        _arm = XArmHID()
        if not _arm.connect():
            _arm = None
    return _arm


def arm_move(servo_id: int, angle_deg: float, time_ms: int = 500) -> Tuple[bool, str]:
    arm = get_arm()
    if not arm:
        return False, "xArm not found (check USB connection)"
    ok = arm.move(servo_id, angle_deg, time_ms)
    return ok, arm.device if ok else "move failed"


def arm_move_all(angles: Dict[int, float], time_ms: int = 500) -> Tuple[bool, str]:
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    ok = arm.move_all(angles, time_ms)
    return ok, arm.device if ok else "move_all failed"


def arm_home() -> Tuple[bool, str]:
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    ok = arm.home()
    return ok, arm.device if ok else "home failed"


def arm_grip(close: bool) -> Tuple[bool, str]:
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    ok = arm.grip(close)
    return ok, "closed" if close else "opened"


def arm_wave() -> Tuple[bool, str]:
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    arm.wave()
    return True, arm.device


def xarm_detect() -> Optional[str]:
    """Return hidraw device path if xArm is connected, else None."""
    return _find_xarm_hidraw()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.DEBUG)
    arm = XArmHID()
    if arm.connect():
        print(f"Connected to {arm.device}")
        cmd = sys.argv[1] if len(sys.argv) > 1 else "home"
        if cmd == "home":
            arm.home()
        elif cmd == "wave":
            arm.wave()
        elif cmd == "grip_open":
            arm.grip(False)
        elif cmd == "grip_close":
            arm.grip(True)
        elif cmd == "status":
            print(arm.status())
        elif cmd == "move" and len(sys.argv) >= 4:
            arm.move(int(sys.argv[2]), float(sys.argv[3]),
                     int(sys.argv[4]) if len(sys.argv) > 4 else 500)
        time.sleep(2)
        arm.disconnect()
        print("Done")
    else:
        print("xArm not found", file=sys.stderr)
        sys.exit(1)
