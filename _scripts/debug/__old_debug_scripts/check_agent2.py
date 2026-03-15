import paramiko

PI   = '192.168.1.163'
USER = 'pi'
PASS = 'neurolinux'

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI, username=USER, password=PASS, timeout=10)

def run(cmd, timeout=15):
    _, out, err = ssh.exec_command(cmd, timeout=timeout)
    out.channel.recv_exit_status()
    return (out.read().decode().strip() + '\n' + err.read().decode().strip()).strip()

print("=== AGENT JOURNAL (last 40 lines) ===")
print(run('journalctl -u neurolinux-agent -n 40 --no-pager 2>/dev/null'))

print("\n=== PORT CHECK ===")
print(run('ss -tlnp | grep 8085 || echo not listening'))

print("\n=== AGENT STATUS ===")
print(run('systemctl status neurolinux-agent --no-pager 2>/dev/null | tail -20'))

print("\n=== CAMERA JOURNAL ===")
print(run('journalctl -u neurolinux-camera -n 10 --no-pager 2>/dev/null'))

ssh.close()
