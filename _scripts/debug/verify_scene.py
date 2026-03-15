import paramiko, time

c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect('192.168.1.163', username='neurolinux', password='neurolinux',
          timeout=20, allow_agent=False, look_for_keys=False)

def run(cmd, t=15):
    _, o, e = c.exec_command(cmd, timeout=t)
    return (o.read() + e.read()).decode().strip()

# Wait for agent
for i in range(15):
    st = run("systemctl is-active neurolinux-agent")
    if st == "active":
        break
    print(f"  [{i*2}s] {st}...")
    time.sleep(2)

print(f"Agent: {st}")
if st != "active":
    print(run("journalctl -u neurolinux-agent -n 20 --no-pager --output=short 2>/dev/null"))
else:
    # Test snapshot
    result = run("/opt/neurolinux/venv/bin/python3 -c \""
                 "import urllib.request, json; "
                 "r = urllib.request.urlopen('http://localhost:8085/camera/snapshot', timeout=5); "
                 "d = json.loads(r.read()); "
                 "print('source:', d.get('source')); "
                 "print('size:', len(d.get('image_base64','')), 'chars'); "
                 "print('ok:', d.get('ok'))"
                 "\" 2>&1")
    print(result)
    
    # Check for syntax errors
    err = run("journalctl -u neurolinux-agent -n 5 --no-pager 2>/dev/null | grep -i 'error\\|syntax\\|traceback'")
    if err:
        print("ERRORS:", err)

c.close()
