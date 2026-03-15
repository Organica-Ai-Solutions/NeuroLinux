import paramiko, time, sys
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
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Only ASCII-safe output
print("=== neurolinux-core journal (last 20 lines) ===")
r = run('journalctl -u neurolinux-core --no-pager -n 20 -o cat 2>/dev/null')
print(r[:1000])

print("\n=== Check for syntax errors ===")
r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_core.py 2>&1 && echo COMPILE_OK')
print(r[:500])

print("\n=== Head of neurolinux_core.py ===")
r = run('head -30 /opt/neurolinux/neurolinux_core.py 2>/dev/null')
print(r[:600])

print("\n=== Port 8080 listening ===")
r = run('ss -tlnp 2>/dev/null | grep 8080')
print(r[:200])

print("\n=== Test port 8080 local ===")
r = run('curl -s --max-time 5 http://127.0.0.1:8080/health 2>&1')
print(r[:300])

ssh.close()
