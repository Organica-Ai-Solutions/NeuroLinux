import paramiko
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, allow_agent=False, look_for_keys=False)
def run(cmd, t=10):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read()+e.read()).decode()
# Read camera endpoint + all arm endpoints + startup
print(run("sed -n '550,855p' /opt/neurolinux/neurolinux_agent.py"))
c.close()
