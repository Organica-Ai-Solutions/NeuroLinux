"""Check UI status and fix NIS crash-on-deploy."""
import paramiko, time, urllib.request

PI   = "192.168.1.163"
USER = "neurolinux"
PASS = "neurolinux"

def run(cmd, timeout=10):
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(PI, username=USER, password=PASS, timeout=8)
    _, stdout, stderr = c.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode(errors="replace") + stderr.read().decode(errors="replace")
    c.close()
    return out.strip()

# UI service status
print("=== neurohub-ui service ===")
print(run("systemctl status neurohub-ui --no-pager 2>&1 | head -10"))

# Check what port it's on
print("\n=== neurohub-ui port ===")
print(run("ss -tlnp | grep -E '3000|node' 2>&1"))

# Check NIS service file for restart policy
print("\n=== NIS service file ===")
print(run("cat /etc/systemd/system/nis-protocol.service"))

# Check if NIS is still up
try:
    urllib.request.urlopen("http://192.168.1.163:8000/health", timeout=4)
    print("\nNIS: UP")
except:
    print("\nNIS: DOWN")
