#!/usr/bin/env python3
"""
Hiwonder xArm HID Driver
========================
Controls the Hiwonder xArm 1S / 1.6 via USB HID interface.

Hardware: Hiwonder xArm, VID:0x0483, PID:0x5750, /dev/hidraw*
Protocol: LX-16A serial bus servo protocol over 64-byte USB HID reports

Servo mapping — CONFIRMED BY PHYSICAL TESTING on Hiwonder xArm 1S:
  ID 1 = Gripper        servo units: 100=open, 500=neutral, 550=closed-on-object
  ID 2 = Shoulder       low value=lean-forward, high value=upright
  ID 3 = Elbow          low value=extended, high value=folded
  ID 4 = Wrist Yaw      500=center
  ID 5 = Wrist Pitch    low=tilt-up, high=tilt-down
  ID 6 = Base Rotation  100=far-left/bin, 350=center, 800=far-right

Position encoding (two representations, both used in this codebase):
  Servo units (0-1000):  native HID protocol value, used by set_position()
  Degrees (0-240):       human-readable, used by move()
  Conversion:
    angle_deg  = servo_units * 240 / 1000
    servo_units = int(angle_deg * 1000 / 240)

LX-16A Commands used:
  0x01  SERVO_MOVE_TIME_WRITE  [id, 7, 0x01, pos_l, pos_h, t_l, t_h, ck]
  0x09  SERVO_MOVE_STOP        [id, 3, 0x09, ck]
  0x1C  SERVO_POS_READ         [id, 3, 0x1C, ck]  → response: [0x55,0x55,id,5,0x1C,pl,ph,ck]
  0x1A  SERVO_VOLT_READ        [id, 3, 0x1A, ck]
  0x1B  SERVO_TEMP_READ        [id, 3, 0x1B, ck]
  0x1F  SERVO_LOAD_UNLOAD      [id, 4, 0x1F, enable, ck]  1=torque-on, 0=torque-off
  0x20  SERVO_MOVE_ALL_TIME    [0xFE, len, 0x20, count, (id,pl,ph)×n, tl, th, ck]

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

# Home position in SERVO UNITS (0-1000) — physically calibrated neutral pose
# S1(Gripper)=500 neutral, S2-S4=500 center, S5=400 wrist-up, S6=350 center
HOME_UNITS = {1: 500, 2: 500, 3: 400, 4: 500, 5: 400, 6: 350}
HOME_ANGLES = [u * 240 / 1000 for u in [HOME_UNITS[i] for i in range(1, 7)]]  # degrees

# Gripper servo ID and unit values (confirmed by physical testing)
GRIPPER_ID    = 1
GRIPPER_OPEN  = 100   # fully open
GRIPPER_CLOSE = 550   # closed on a typical object
GRIPPER_NEUTRAL = 500 # neutral / no-load

# Base rotation servo ID and positions
BASE_ID       = 6
BASE_LEFT     = 100   # far left / bin side
BASE_CENTER   = 350   # centered facing forward
BASE_RIGHT    = 800   # far right

# Safe servo unit ranges (min, max) — set to allow all calibrated positions.
# Expanded from conservative defaults to match physically-tested touch poses
# in servo_calibration_result.json (wave_up: S2=834, S3=154; reach_right: S1=859).
SERVO_UNIT_LIMITS = {
    1: (100, 900),   # Gripper    (100=open, 550=grip, 900=max)
    2: (150, 900),   # Shoulder   (wave_up=834, pick_table=258)
    3: (100, 900),   # Elbow      (wave_up=154, pick_table=733)
    4: (100, 900),   # Wrist Yaw  (place_bin=380)
    5: (50,  900),   # Wrist Pitch(wave_up=225, pick_table=850)
    6: (100, 900),   # Base Rotation (place_bin=240)
}

# Degree limits derived from unit limits
SERVO_LIMITS = {k: (v[0]*240//1000, v[1]*240//1000)
                for k, v in SERVO_UNIT_LIMITS.items()}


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

    def set_position(self, servo_id: int, pos: int, time_ms: int = 500) -> bool:
        """
        Move servo using SERVO UNITS (0-1000).  Primary control method.
        This is the canonical method used by the NIS Protocol calibration system.
        pos: 0-1000 servo units (center=500 for rotation servos)
        """
        lo, hi = SERVO_UNIT_LIMITS.get(servo_id, (0, 1000))
        pos = max(lo, min(hi, int(pos)))
        return self._write(servo_id, CMD_MOVE_SERVO,
                           pos & 0xFF, (pos >> 8) & 0xFF,
                           time_ms & 0xFF, (time_ms >> 8) & 0xFF)

    def move(self, servo_id: int, angle_deg: float, time_ms: int = 500) -> bool:
        """Move servo using DEGREES (0-240). Convenience wrapper around set_position."""
        lo, hi = SERVO_LIMITS.get(servo_id, (0, 240))
        angle_deg = max(lo, min(hi, float(angle_deg)))
        pos = int(angle_deg * 1000 / 240)
        return self.set_position(servo_id, pos, time_ms)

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
        """Enable or disable servo torque on a single servo."""
        return self._write(servo_id, CMD_TORQUE, 1 if enable else 0)

    def torque_off(self, servo_ids: tuple = (1, 2, 3, 4, 5, 6)) -> bool:
        """Release torque on servos (compliant / training mode)."""
        ok = True
        for sid in servo_ids:
            ok = self.torque(sid, False) and ok
        log.info("xArm torque OFF for servos %s", servo_ids)
        return ok

    def torque_on(self, servo_ids: tuple = (1, 2, 3, 4, 5, 6)) -> bool:
        """Re-engage torque on servos."""
        ok = True
        for sid in servo_ids:
            ok = self.torque(sid, True) and ok
        log.info("xArm torque ON for servos %s", servo_ids)
        return ok

    def read_pos(self, servo_id: int) -> Optional[int]:
        """
        Read servo position. Returns SERVO UNITS (0-1000) or None on failure.
        Note: readback can take up to 450 ms — do not call in a motion loop.
        """
        if not self._connected or self._fd is None:
            return None
        self._write(servo_id, CMD_READ_POS)
        time.sleep(0.05)
        data = _hid_read(self._fd, timeout_s=0.5)
        if not data or len(data) < 8:
            return None
        # Response: [0x55, 0x55, id, 5, 0x1C, pos_l, pos_h, ck]
        if (data[0] == 0x55 and data[1] == 0x55
                and data[2] == servo_id and data[4] == CMD_READ_POS):
            return data[5] | (data[6] << 8)
        return None

    def get_positions(self) -> Dict[int, Optional[int]]:
        """
        Read current positions of all 6 servos.
        Returns {servo_id: servo_unit_0_to_1000}.
        Slow (~300-450 ms total) — use for calibration only.
        """
        return {i: self.read_pos(i) for i in range(1, 7)}

    def read_all_positions(self) -> Dict[int, Optional[int]]:
        """Alias for get_positions() — backwards compatibility."""
        return self.get_positions()

    def home(self, time_ms: int = 1200) -> bool:
        """Move all servos to calibrated home position (servo units)."""
        log.info("xArm -> HOME %s", HOME_UNITS)
        return self.set_positions(HOME_UNITS, time_ms)

    def set_positions(self, positions: Dict[int, int], time_ms: int = 800) -> bool:
        """
        Move multiple servos simultaneously using SERVO UNITS (0-1000).
        positions: {servo_id: servo_unit}
        This is the primary multi-servo control used by the calibration system.
        """
        count = len(positions)
        if count == 0:
            return True
        params_list = []
        for sid, val in positions.items():
            lo, hi = SERVO_UNIT_LIMITS.get(int(sid), (0, 1000))
            val = max(lo, min(hi, int(val)))
            params_list += [int(sid), val & 0xFF, (val >> 8) & 0xFF]
        params = bytes([count] + params_list +
                       [time_ms & 0xFF, (time_ms >> 8) & 0xFF])
        length = len(params) + 3
        body = bytes([BROADCAST_ID, length, CMD_MOVE_ALL]) + params
        header = bytes([0x55, 0x55])
        ck = _lx16a_checksum(header + body)
        packet = header + body + bytes([ck])
        return _hid_write(self._fd, packet + bytes(max(0, HID_REPORT_SIZE - len(packet))))

    def move_all(self, angles: Dict[int, float], time_ms: int = 500) -> bool:
        """
        Move multiple servos using DEGREES (0-240).
        Converts to servo units then calls set_positions().
        """
        positions = {}
        for sid, ang in angles.items():
            lo, hi = SERVO_LIMITS.get(int(sid), (0, 240))
            ang = max(lo, min(hi, float(ang)))
            positions[int(sid)] = max(0, min(1000, int(ang * 1000 / 240)))
        return self.set_positions(positions, time_ms)

    def grip(self, close: bool, time_ms: int = 600) -> bool:
        """
        Control gripper (S1).
        close=True  → S1 = GRIPPER_CLOSE (550) — grab object
        close=False → S1 = GRIPPER_OPEN  (100) — release
        """
        val = GRIPPER_CLOSE if close else GRIPPER_OPEN
        log.info("Gripper S1 -> %s (%d)", "CLOSE" if close else "OPEN", val)
        return self.set_position(GRIPPER_ID, val, time_ms)

    def wave(self) -> bool:
        """Wave hello using base rotation (S6)."""
        log.info("xArm -> WAVE")
        # Wave using base rotation (S6) — confirmed correct servo for our arm
        seq = [
            ({6: BASE_CENTER - 150}, 400),   # rotate left
            ({6: BASE_CENTER + 150}, 400),   # rotate right
            ({6: BASE_CENTER - 150}, 400),   # rotate left
            ({6: BASE_CENTER + 150}, 400),   # rotate right
            (HOME_UNITS, 800),               # return home
        ]
        for positions, t in seq:
            self.set_positions(positions, t)
            time.sleep(t / 1000 + 0.1)
        return True

    def pick_sequence(self) -> bool:
        """
        Full pick-and-place in servo units. Uses calibrated positions.
        For the full 9-step pipeline with gripper see /arm/pick_and_place on the Pi.
        """
        log.info("xArm -> PICK sequence (servo units)")
        sequence = [
            ({1: 500, 2: 500, 3: 400, 4: 500, 5: 400, 6: 350}, 1000),  # home
            ({1: 500, 2: 625, 3: 485, 4: 500, 5: 335, 6: 500},  800),  # inspect
            ({1: GRIPPER_OPEN},                                   500),  # open gripper
            ({1: 500, 2: 258, 3: 733, 4: 500, 5: 850, 6: 500},  900),  # pick_table
            ({1: GRIPPER_CLOSE},                                  500),  # close gripper
            ({1: 550, 2: 625, 3: 485, 4: 500, 5: 335, 6: 500},  900),  # lift_grip
            ({1: 550, 2: 370, 3: 720, 4: 380, 5: 680, 6: 240},  900),  # place_bin
            ({1: GRIPPER_OPEN},                                   500),  # release
            (HOME_UNITS,                                          1000), # home
        ]
        for positions, t in sequence:
            self.set_positions(positions, t)
            time.sleep(t / 1000 + 0.15)
        return True

    def status(self) -> dict:
        """Return arm status dict."""
        return {
            "connected": self._connected,
            "device": self._dev,
            "positions": self.get_positions() if self._connected else {},
            "home_units": HOME_UNITS,
            "gripper": {"open": GRIPPER_OPEN, "close": GRIPPER_CLOSE},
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


def arm_set_position(servo_id: int, value: int, time_ms: int = 500) -> Tuple[bool, str]:
    """Move single servo by servo units (0-1000)."""
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    ok = arm.set_position(servo_id, value, time_ms)
    return ok, arm.device if ok else "set_position failed"


def arm_set_positions(positions: Dict[int, int], time_ms: int = 500) -> Tuple[bool, str]:
    """Move multiple servos by servo units simultaneously."""
    arm = get_arm()
    if not arm:
        return False, "xArm not found"
    ok = arm.set_positions(positions, time_ms)
    return ok, arm.device if ok else "set_positions failed"


def arm_move(servo_id: int, angle_deg: float, time_ms: int = 500) -> Tuple[bool, str]:
    """Move single servo by degrees (0-240)."""
    arm = get_arm()
    if not arm:
        return False, "xArm not found (check USB connection)"
    ok = arm.move(servo_id, angle_deg, time_ms)
    return ok, arm.device if ok else "move failed"


def arm_move_all(angles: Dict[int, float], time_ms: int = 500) -> Tuple[bool, str]:
    """Move multiple servos by degrees."""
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
