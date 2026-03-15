import paramiko, sys, json
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)
cmd = """curl -s --max-time 25 -X POST -H 'Content-Type: application/json' -d '{"message":"offline: what is a servo"}' http://127.0.0.1:8085/agent/chat"""
stdin, stdout, stderr = ssh.exec_command(cmd, timeout=30)
stdout.channel.settimeout(30)
raw = stdout.read().decode()
if raw.strip():
    d = json.loads(raw)
    print("Response:", d.get("response","")[:200])
    print("Action:", d.get("action"))
    print("PASS" if d.get("response") else "FAIL")
else:
    print("Empty - timed out")
ssh.close()
