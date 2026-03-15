import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

# Test VideoCapStop with proper delay
print("=== Video Capture + Stop ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"fps\":2,\"max_frames\":10}' http://127.0.0.1:8085/cookoff/video/capture/start")
print("Start:", r[:100])
time.sleep(3)
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/cookoff/video/capture/stop")
print("Stop:", r[:100])

time.sleep(1)
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/cookoff/video/frames?start=0&count=3")
try:
    d = json.loads(r)
    print("Frames: total=%d" % d.get('total', 0))
except:
    print("Frames:", r[:80])

# Test Transfer with longer timeout
print("\n=== Transfer ===")
r = curl("curl -s --max-time 20 -X POST -H 'Content-Type: application/json' -d '{\"type\":\"scene\",\"strength\":0.5}' http://127.0.0.1:8085/cookoff/transfer", t=25)
print("Transfer:", r[:200])

# Final cookoff status
print("\n=== Final Status ===")
r = curl("curl -s --max-time 8 http://127.0.0.1:8085/cookoff/status")
try:
    d = json.loads(r)
    print("mode=%s frames=%d reasoning=%d actions=%d" % (d['mode'], d['total_frames_analyzed'], d['total_reasoning_calls'], d['total_actions_executed']))
except:
    print(r[:150])

# Check recent logs
print("\n=== Agent Logs ===")
r = curl("sudo journalctl -u neurolinux-agent --no-pager -n 8")
for l in r.strip().split('\n')[-6:]:
    print("  %s" % l[-130:])

ssh.close()
print("\nDone")
