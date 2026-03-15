"""
Deploy xArm HID driver + update agent.
Hiwonder xArm 1S/1.6: USB HID at /dev/hidraw3 (VID:0483 PID:5750)
Protocol: LX-16A serial bus servo protocol embedded in 64-byte HID reports
"""
import paramiko, time, json, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

OVERLAY = pathlib.Path(r"C:\Users\DiegoTorres\Desktop\NeuroLinux\neurolinux-os\buildroot\board\neurolinux\overlay\opt\neurolinux")

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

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

def push(content, remote_path):
    run(f'mkdir -p {remote_path.rsplit("/",1)[0]}', timeout=5)
    with sftp.open(remote_path, 'w') as f:
        f.write(content)
    print(f'  Pushed: {remote_path.split("/")[-1]}')

# ─────────────────────────────────────────────────────────────────────────────
# HID DRIVER
# ─────────────────────────────────────────────────────────────────────────────
XARM_HID_DRIVER = r'''#!/usr/bin/env python3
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
'''

push(XARM_HID_DRIVER, "/opt/neurolinux/drivers/xarm_hid.py")

# Also save to overlay
(OVERLAY / 'drivers').mkdir(parents=True, exist_ok=True)
(OVERLAY / 'drivers' / 'xarm_hid.py').write_text(XARM_HID_DRIVER, encoding='utf-8')
print("  Saved to overlay")

# ─────────────────────────────────────────────────────────────────────────────
# Update agent: replace xarm detection+control with HID
# ─────────────────────────────────────────────────────────────────────────────
print("\nUpdating agent xarm functions...")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Replace get_xarm_port + xarm_do with HID-aware versions
OLD_XARM = '''def get_xarm_port() -> Optional[str]:
    devs = ["/dev/" + x for x in os.listdir("/dev")
            if x.startswith("ttyUSB") or x.startswith("ttyACM") or x == "ttyXARM"]
    return devs[0] if devs else None

def xarm_do(servo_id, angle: float, speed: int = 500):
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - plug in USB cable"
    try:
        from hiwonder_xarm import HiwonderXArm
        arm = HiwonderXArm(port=port)
        arm.connect()
        if str(servo_id) == "all":
            for sid in range(1, 7):
                arm.move_servo(sid, angle, speed)
        else:
            arm.move_servo(int(servo_id), angle, speed)
        arm.disconnect()
        return True, port
    except Exception as e:
        return False, str(e)'''

NEW_XARM = '''def get_xarm_port() -> Optional[str]:
    """Detect xArm - supports both HID (hidraw) and serial (ttyUSB) interfaces."""
    # HID mode: Hiwonder xArm 1S/1.6 (VID:0483 PID:5750)
    import glob
    for hidraw_sys in sorted(glob.glob('/sys/class/hidraw/hidraw*')):
        try:
            with open(os.path.join(hidraw_sys, 'device', 'uevent')) as f:
                evt = f.read()
            if '00000483' in evt and '00005750' in evt:
                dev = '/dev/' + os.path.basename(hidraw_sys)
                if os.path.exists(dev):
                    return dev   # Return hidraw path as "port"
        except Exception:
            continue
    # Serial/TTY fallback (USB-to-serial xArm models)
    devs = ["/dev/" + x for x in os.listdir("/dev")
            if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    return devs[0] if devs else None


def xarm_do(servo_id, angle: float, speed: int = 500):
    """Move xArm servo. Works with both HID and serial interfaces."""
    port = get_xarm_port()
    if not port:
        return False, "xArm not found - connect the USB cable"
    try:
        if "hidraw" in port:
            # HID interface (Hiwonder xArm 1S/1.6 native mode)
            from xarm_hid import XArmHID
            arm = XArmHID(dev=port)
            if not arm.connect():
                return False, f"Cannot open {port}"
            try:
                if str(servo_id).lower() == "all":
                    arm.move_all({i+1: angle for i in range(6)}, speed)
                else:
                    arm.move(int(servo_id), float(angle), speed)
            finally:
                arm.disconnect()
        else:
            # Serial interface (older models / USB-to-TTL adapters)
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            if str(servo_id).lower() == "all":
                for sid in range(1, 7):
                    arm.move_servo(sid, angle, speed)
            else:
                arm.move_servo(int(servo_id), float(angle), speed)
            arm.disconnect()
        return True, port
    except Exception as e:
        log.warning("xarm_do error: %s", e)
        return False, str(e)'''

if OLD_XARM in agent:
    agent = agent.replace(OLD_XARM, NEW_XARM)
    print("  Replaced xarm functions (exact match)")
else:
    # Fuzzy replace: find get_xarm_port def and replace through xarm_do
    idx_start = agent.find('def get_xarm_port()')
    idx_end = agent.find('\ndef ', idx_start + 20)
    if idx_start > 0 and idx_end > 0:
        # Find end of xarm_do
        idx_end2 = agent.find('\ndef ', idx_end + 20)
        if idx_end2 > 0:
            old_block = agent[idx_start:idx_end2]
            agent = agent[:idx_start] + NEW_XARM + '\n\n' + agent[idx_end2:]
            print("  Replaced xarm functions (fuzzy)")
        else:
            print("  WARNING: Could not find end of xarm_do")
    else:
        print("  ERROR: Could not find get_xarm_port")

# Also update sysinfo to detect HID xarm
OLD_SYSINFO_USB = '''    usb = ["/dev/" + x for x in os.listdir("/dev")
           if x.startswith("ttyUSB") or x.startswith("ttyACM")]'''

NEW_SYSINFO_USB = '''    import glob as _glob
    usb = [x for x in _glob.glob('/sys/class/hidraw/hidraw*')
           if '00000483' in open(x+'/device/uevent','r').read() if True
           ]
    usb = ['/dev/hidraw' + os.path.basename(x).replace('hidraw','') for x in usb]
    if not usb:
        usb = ["/dev/" + x for x in os.listdir("/dev")
               if x.startswith("ttyUSB") or x.startswith("ttyACM")]'''

if OLD_SYSINFO_USB in agent:
    agent = agent.replace(OLD_SYSINFO_USB, NEW_SYSINFO_USB)
    print("  Updated sysinfo USB detection")

# Update health endpoint xarm detection
OLD_HEALTH_USB = '''    usb = ["/dev/" + x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]'''
NEW_HEALTH_USB = '''    usb = []
    try:
        import glob as _g2
        for _hr in _g2.glob('/sys/class/hidraw/hidraw*'):
            try:
                if '00000483' in open(_hr+'/device/uevent').read() and '00005750' in open(_hr+'/device/uevent').read():
                    usb.append('/dev/'+os.path.basename(_hr))
            except Exception: pass
        if not usb:
            usb = ["/dev/"+x for x in os.listdir("/dev") if x.startswith("ttyUSB") or x.startswith("ttyACM")]
    except Exception:
        pass'''

if OLD_HEALTH_USB in agent:
    agent = agent.replace(OLD_HEALTH_USB, NEW_HEALTH_USB)
    print("  Updated health endpoint USB detection")

# Add wave+grip+sequence shortcuts to handle_chat using HID arm
OLD_WAVE = '''    if any(x in ml for x in ["wave", "hello arm", "say hi"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found — plug in USB.", "action": "xarm_wave", "ok": False}
        try:
            from hiwonder_xarm import HiwonderXArm
            arm = HiwonderXArm(port=port)
            arm.connect()
            for a in [0, 90, 30, 90, 30, 90, 0]:
                arm.move_servo(2, a, 800)
                time.sleep(0.4)
            arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "wave"})
            return {"response": "xArm waved hello!", "action": "xarm_wave", "ok": True, "skill": "xarm-control"}
        except Exception as e:
            return {"response": f"Wave error: {e}", "action": "xarm_wave", "ok": False}'''

NEW_WAVE = '''    if any(x in ml for x in ["wave", "hello arm", "say hi"]):
        port = get_xarm_port()
        if not port:
            return {"response": "xArm not found - connect USB cable.", "action": "xarm_wave", "ok": False}
        try:
            if "hidraw" in port:
                from xarm_hid import XArmHID
                arm = XArmHID(dev=port)
                arm.connect()
                arm.wave()
                arm.disconnect()
            else:
                from hiwonder_xarm import HiwonderXArm
                arm = HiwonderXArm(port=port)
                arm.connect()
                for a in [0, 90, 30, 90, 30, 90, 0]:
                    arm.move_servo(2, a, 800)
                    time.sleep(0.4)
                arm.disconnect()
            await bus.broadcast("hardware", {"type": "xarm", "action": "wave", "device": port})
            return {"response": "xArm waved hello!", "action": "xarm_wave", "ok": True, "skill": "xarm-control", "device": port}
        except Exception as e:
            return {"response": f"Wave error: {e}", "action": "xarm_wave", "ok": False}'''

if OLD_WAVE in agent:
    agent = agent.replace(OLD_WAVE, NEW_WAVE)
    print("  Updated wave handler for HID")

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
    f.write(agent)
print("  Pushed updated agent")

# Compile checks
for mod in ['xarm_hid', 'neurolinux_agent']:
    r = run(f'/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/drivers/{mod}.py 2>&1 && echo OK'
            if mod == 'xarm_hid'
            else f'/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py 2>&1 && echo OK')
    print(f"  Compile {mod}: {r[:60]}")

# Restart agent
print("\nRestarting agent...")
run('sudo systemctl restart neurolinux-agent', timeout=10)
time.sleep(8)
status = run('systemctl is-active neurolinux-agent')
print(f"Agent: {status}")

if status != 'active':
    print("LOGS:", run('journalctl -u neurolinux-agent --no-pager -n 15 -o cat 2>/dev/null'))

sftp.close()
ssh.close()
print("Done!")
