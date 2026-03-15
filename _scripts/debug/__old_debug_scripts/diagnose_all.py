import paramiko, sys, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect('192.168.1.163', username='pi', password='neurolinux', timeout=15)

def curl(cmd, t=12):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+5)
    stdout.channel.settimeout(t+5)
    return stdout.read().decode()

def sh(cmd, t=8):
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=t+3)
    stdout.channel.settimeout(t+3)
    return stdout.read().decode().strip()

print("=== 1. Docker status ===")
print("docker installed:", sh("which docker"))
print("docker running:", sh("systemctl is-active docker 2>/dev/null || echo not-found"))
print("docker version:", sh("docker --version 2>/dev/null || echo not-installed"))

print("\n=== 2. NIS Protocol ===")
r = curl("curl -s --max-time 5 http://192.168.1.160:8000/health")
print("NIS health:", r[:200])
r = curl("curl -s -o /dev/null -w '%{http_code}' --max-time 3 http://192.168.1.160:8000/health")
print("NIS HTTP code:", r)

print("\n=== 3. Camera proxy ===")
print("Port 8009:", sh("ss -tlnp | grep 8009"))
print("camera_service pid:", sh("pgrep -a python3 | grep camera"))
r = curl("curl -s --max-time 5 http://127.0.0.1:8009/snapshot.jpg -o /dev/null -w '%{http_code}'")
print("camera proxy /snapshot.jpg:", r)
r = curl("curl -s --max-time 5 http://127.0.0.1:8009/stream -o /dev/null -w '%{http_code}'")
print("camera proxy /stream:", r)
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/info")
print("agent /camera/info:", r[:200])
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/camera/stream -o /dev/null -w '%{http_code}'")
print("agent /camera/stream:", r)

print("\n=== 4. System info ===")
r = curl("curl -s --max-time 5 http://127.0.0.1:8085/system")
try:
    d = json.loads(r)
    print("services:", d.get('services'))
    print("docker:", d.get('docker'))
    print("nis_url:", d.get('nis_url'))
    print("nis_reachable:", d.get('nis_reachable'))
except:
    print("raw:", r[:300])

print("\n=== 5. NIS cosmos/reason schema ===")
r = curl("curl -s --max-time 8 -X POST -H 'Content-Type: application/json' -d '{\"image_base64\":\"test\",\"query\":\"test\"}' http://192.168.1.160:8000/cosmos/reason")
print("cosmos/reason:", r[:300])

print("\n=== 6. Agent logs ===")
r = sh("sudo journalctl -u neurolinux-agent --no-pager -n 20 2>/dev/null", t=10)
for l in r.split('\n')[-12:]:
    print(" ", l[-130:])

ssh.close()
print("\nDone")
