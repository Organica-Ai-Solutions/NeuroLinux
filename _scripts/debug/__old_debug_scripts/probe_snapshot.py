import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

# Check snapshot endpoints
for ep in ['/camera/snapshot', '/camera/snapshot.json', '/camera/snapshot/base64']:
    r = curl("curl -s -o /dev/null -w '%%{http_code}' --max-time 5 http://127.0.0.1:8085%s" % ep)
    print("  %s -> %s" % (ep, r.strip()))

# Check what snapshot returns
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot.json")
print("\nsnapshot.json raw:", r[:200])

r = curl("curl -s --max-time 8 http://127.0.0.1:8085/camera/snapshot")
print("snapshot raw:", r[:200])

# Check video capture stop with fresh connection
import time
r = curl("curl -s --max-time 5 -X POST -H 'Content-Type: application/json' -d '{\"fps\":1,\"max_frames\":2}' http://127.0.0.1:8085/cookoff/video/capture/start")
print("\ncapture start:", r[:100])
time.sleep(3)
r = curl("curl -s --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/video/capture/stop")
print("capture stop:", r[:100])

# Check agent logs for any errors
r = curl("sudo journalctl -u neurolinux-agent --no-pager -n 5 2>/dev/null")
for l in r.strip().split('\n')[-5:]:
    print("  LOG:", l[-120:])

ssh.close()
