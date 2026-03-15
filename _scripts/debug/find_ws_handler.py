import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, allow_agent=False, look_for_keys=False)
def run(cmd, t=10):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode().strip()

# Find ws/agentic definition
print(run("grep -rn 'ws.agentic\\|websocket.*agentic\\|_tool_cosmos' /opt/nis-protocol/main_pi.py 2>/dev/null | head -20"))
print()
print(run("grep -rn '_tool_cosmos\\|ws.agentic' /opt/nis-protocol/ 2>/dev/null | grep -v '.pyc' | head -20"))
c.close()
