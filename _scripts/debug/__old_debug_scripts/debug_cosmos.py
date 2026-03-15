"""Debug the raw Cosmos response from NIS Protocol."""
import paramiko, time, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def run(cmd, timeout=40):
    ch = ssh.get_transport().open_session()
    ch.exec_command(cmd)
    ch.settimeout(timeout)
    out = b""
    try:
        while not ch.exit_status_ready():
            if ch.recv_ready(): out += ch.recv(4096)
            time.sleep(0.05)
        out += ch.recv(65536)
        while ch.recv_stderr_ready(): out += ch.recv_stderr(4096)
    except: pass
    ch.close()
    return out.decode('utf-8', errors='replace').strip()

# Check cosmos_analyze function
sftp = ssh.open_sftp()
with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')
sftp.close()

idx = agent.find('async def cosmos_analyze')
print("cosmos_analyze function:")
print(agent[idx:idx+1500])

print("\n\n=== Direct test of /camera/cosmos endpoint ===")
r = run("""
curl -s -X POST http://127.0.0.1:8085/camera/cosmos \
  -H 'Content-Type: application/json' \
  -d '{"query":"Describe what you see in detail"}' 2>&1 | python3 -c "import sys,json; d=json.load(sys.stdin); print(json.dumps({k:v for k,v in d.items() if k!='image_base64'}, indent=2))" 2>/dev/null
""", timeout=35)
print(r[:2000])

print("\n=== Check NIS Protocol /cookoff/robot-plan directly ===")
r = run("""
curl -s -X POST http://192.168.1.160:8000/cookoff/robot-plan \
  -H 'Content-Type: application/json' \
  -d '{"image_data":"","query":"What do you see?","environment_context":"Pi camera view"}' 2>&1 | head -c 500
""", timeout=15)
print(r)

ssh.close()
