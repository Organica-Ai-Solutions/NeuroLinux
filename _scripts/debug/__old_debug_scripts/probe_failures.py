import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def sh(cmd, t=15):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

# Test record endpoints directly
print("=== Record endpoints ===")
r = sh("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:8085/xarm/record/start")
print("record/start:", r[:150])

time.sleep(0.5)
r = sh("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"speed\":800}' http://127.0.0.1:8085/xarm/record/keyframe")
print("record/keyframe:", r[:150])

time.sleep(0.5)
r = sh("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"name\":\"test\"}' http://127.0.0.1:8085/xarm/record/stop")
print("record/stop:", r[:150])

# Test offline chat with longer timeout
print("\n=== Offline chat ===")
r = sh("curl -s --max-time 70 -X POST -H 'Content-Type: application/json' -d '{\"message\":\"hi\"}' http://127.0.0.1:8085/offline/chat", t=75)
print("offline/chat:", r[:200])

# Check recent agent logs for errors
print("\n=== Agent logs ===")
r = sh("sudo journalctl -u neurolinux-agent --no-pager -n 15 2>/dev/null")
for l in r.split('\n')[-10:]:
    print(" ", l[-130:])

ssh.close()
