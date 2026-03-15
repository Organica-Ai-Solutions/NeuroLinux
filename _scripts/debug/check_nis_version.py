"""Check what cookoff.py code NIS is actually running vs what's on disk."""
import paramiko, time

PI_HOST = "192.168.1.163"
PI_USER = "neurolinux"
PI_PASS = "neurolinux"

SCRIPT = '''
# What is the running NIS process actually using?
import sys, importlib.util

# Force reload the module from disk
import importlib, routes.cookoff as ck
importlib.reload(ck)

# Check the execute function source
import inspect
src = inspect.getsource(ck.cookoff_execute)
# Find the action_lower matching block
for i, line in enumerate(src.split("\\n")):
    if "action_lower" in line or "exact" in line.lower() or "ACTION_MAP" in line:
        print(f"  {i:3d}: {line}")
'''

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect(PI_HOST, username=PI_USER, password=PI_PASS, timeout=20, allow_agent=False, look_for_keys=False)

sftp = c.open_sftp()
with sftp.open("/tmp/check_ver.py", "w") as f:
    f.write(SCRIPT)
sftp.close()

_, o, e = c.exec_command(
    "cd /opt/nis-protocol && /opt/neurolinux/venv/bin/python3 /tmp/check_ver.py",
    timeout=15)
print(o.read().decode())
err = e.read().decode()
if err.strip():
    print("ERR:", err[:300])

# Also just grep the actual .pyc disassembly to see if it has the new code
_, o2, _ = c.exec_command(
    "python3 -c \"import dis, marshal, struct; "
    "f=open('/opt/nis-protocol/routes/__pycache__/cookoff.cpython-312.pyc','rb'); "
    "f.read(16); code=marshal.loads(f.read()); "
    "src=dis.code_info(code); print(src[:200])\" 2>/dev/null || echo 'no pyc'",
    timeout=8)
print("pyc info:", o2.read().decode()[:100])

# Simplest check: what md5 is the file on disk?
_, o3, _ = c.exec_command("md5sum /opt/nis-protocol/routes/cookoff.py", timeout=5)
print("md5 on Pi:", o3.read().decode().strip())

c.close()
