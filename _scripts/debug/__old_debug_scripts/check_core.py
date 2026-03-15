import paramiko, time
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
    return out.decode(errors='replace').strip()

print("=== neurolinux-core status ===")
print(run('systemctl status neurolinux-core --no-pager -l 2>/dev/null | head -30'))

print("\n=== Last 30 lines of journal ===")
print(run('journalctl -u neurolinux-core --no-pager -n 30 2>/dev/null'))

print("\n=== neurolinux_core.py first 20 lines ===")
print(run('head -20 /opt/neurolinux/neurolinux_core.py'))

print("\n=== Port 8080 ===")
print(run('ss -tlnp | grep 8080'))

ssh.close()
