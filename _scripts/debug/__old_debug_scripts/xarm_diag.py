"""Diagnose xArm detection and driver on the Pi."""
import paramiko, time, json, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=15):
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

print("=== USB devices ===")
print(run("ls -la /dev/ttyUSB* /dev/ttyACM* /dev/serial* 2>/dev/null || echo 'No serial USB devices found'"))

print("\n=== USB device info ===")
print(run("lsusb 2>/dev/null"))

print("\n=== dmesg USB (recent) ===")
print(run("dmesg | grep -i 'usb\\|tty\\|serial\\|hiwonder\\|ch34\\|cp210\\|ftdi' 2>/dev/null | tail -20"))

print("\n=== hiwonder_xarm driver ===")
print(run("ls /opt/neurolinux/drivers/ 2>/dev/null"))
print(run("cat /opt/neurolinux/drivers/hiwonder_xarm.py 2>/dev/null | head -60"))

print("\n=== XARM_PORT env var ===")
print(run("grep -r XARM /opt/neurolinux/.env 2>/dev/null"))
print(run("systemctl show neurolinux-agent -p Environment 2>/dev/null | grep -i xarm"))

print("\n=== Python serial lib ===")
print(run("/opt/neurolinux/venv/bin/pip show pyserial 2>/dev/null | head -3"))

print("\n=== Agent xarm detection code ===")
print(run("grep -A5 'get_xarm_port\\|ttyUSB\\|ttyACM' /opt/neurolinux/neurolinux_agent.py 2>/dev/null | head -20"))

ssh.close()
