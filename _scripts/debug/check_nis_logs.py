"""Check NIS protocol logs to see what the last demo run did."""
import paramiko

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=10)

# Last 60 lines of NIS journal
_, out, _ = ssh.exec_command(
    "journalctl -u nis-protocol -n 60 --no-pager 2>/dev/null", timeout=15)
print(out.read().decode())
ssh.close()
