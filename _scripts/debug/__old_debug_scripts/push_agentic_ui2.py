"""Deploy agentic dashboard with mkdir fix"""
import paramiko, time

PI_IP = "192.168.1.163"

# Same HTML as before but embedded here
DASHBOARD_HTML = open(r'C:\Users\DiegoTorres\Desktop\push_agentic_ui.py', encoding='utf-8').read()
# Extract just the HTML string
start = DASHBOARD_HTML.index('DASHBOARD_HTML = r"""') + len('DASHBOARD_HTML = r"""')
end = DASHBOARD_HTML.index('"""', start)
HTML = DASHBOARD_HTML[start:end]

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(PI_IP, username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

def run(cmd, timeout=30):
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

# Create static dir
run('mkdir -p /opt/neurolinux/static')

print("Writing dashboard HTML...")
with sftp.open('/opt/neurolinux/static/index.html', 'w') as f:
    f.write(HTML)
print(f"  Written: {len(HTML)} bytes")

# Update agent script with dashboard route
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode()

PATCH = '''
# ── Dashboard UI ─────────────────────────────────────────────────────────
from fastapi.responses import HTMLResponse
import pathlib

_STATIC = pathlib.Path("/opt/neurolinux/static")

@app.get("/", response_class=HTMLResponse)
async def dashboard_ui():
    idx = _STATIC / "index.html"
    if idx.exists():
        return HTMLResponse(content=idx.read_text())
    return HTMLResponse("<h1>NeuroLinux Agent</h1><p>Place index.html in /opt/neurolinux/static/</p>")

'''

if '"/", response_class' not in agent:
    agent = agent.replace('if __name__ == "__main__":', PATCH + 'if __name__ == "__main__":')
    with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'w') as f:
        f.write(agent)
    print("Agent patched with dashboard route")
else:
    print("Dashboard route already present (HTML updated only)")

sftp.close()

r = run('/opt/neurolinux/venv/bin/python3 -m py_compile /opt/neurolinux/neurolinux_agent.py && echo OK')
print("Compile:", r)

if 'OK' in r:
    run('sudo systemctl restart neurolinux-agent')
    time.sleep(5)
    print("Status:", run('systemctl is-active neurolinux-agent'))
    test = run('curl -s --max-time 6 http://127.0.0.1:8085/ | head -c 80')
    print("Test:", test)

ssh.close()
print("\nDashboard ready at http://192.168.1.163:8085/")
