"""Check actual /agent/chat path and existing camera/info endpoint."""
import paramiko, sys, urllib.request, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
sftp = ssh.open_sftp()

with sftp.open('/opt/neurolinux/neurolinux_agent.py', 'r') as f:
    agent = f.read().decode('utf-8', errors='replace')

# Find all POST endpoints
import re
endpoints = re.findall(r'@app\.(get|post|websocket)\("([^"]+)"', agent)
print("All endpoints:")
for method, path in sorted(endpoints, key=lambda x: x[1]):
    print(f"  {method.upper():7} {path}")

# Find chat endpoint specifically
for kw in ['/agent/chat', '/chat', 'handle_chat']:
    idx = agent.find(f'"{kw}"')
    if idx > 0:
        ctx = agent[max(0,idx-100):idx+200]
        print(f"\nFound '{kw}':\n{ctx}")

# Check camera endpoints
for kw in ['/camera/info', '/camera/snapshot']:
    idx = agent.find(f'"{kw}"')
    if idx > 0:
        print(f"\nFound '{kw}' in agent")
    else:
        print(f"\n'{kw}' NOT in agent")

# Test the actual chat path
def post(p, body):
    try:
        data = json.dumps(body).encode()
        req = urllib.request.Request(f'http://192.168.1.163:8085{p}', data=data,
                                     headers={'Content-Type':'application/json'}, method='POST')
        return json.loads(urllib.request.urlopen(req, timeout=10).read())
    except urllib.error.HTTPError as e:
        return {'http_error': e.code, 'msg': str(e)}
    except Exception as e:
        return {'error': str(e)}

print("\n=== Chat path tests ===")
for path in ['/agent/chat', '/chat', '/chat/simple']:
    r = post(path, {'message': 'status'})
    print(f"  POST {path}: {str(r)[:80]}")

# Check if there's a camera module issue
cam_idx = agent.find('"/camera/info"')
if cam_idx < 0:
    print("\n/camera/info is MISSING from agent - need to add it")
else:
    print(f"\n/camera/info found at line {agent[:cam_idx].count(chr(10))+1}")
    end = agent.find('\n\n@app', cam_idx+10)
    print(agent[agent.rfind('\n@app',0,cam_idx)+1:end])

sftp.close()
ssh.close()
